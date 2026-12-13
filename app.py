import os
import re
import time
import uuid
import base64
import tempfile
import threading
from datetime import date
from flask import Flask, request, jsonify, render_template, abort
from gnani_client import transcribe, speak, ask_llm
from matcher import get_all, get_one
from eligibility import evaluate, RULES

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # reject uploads over 5 MB
LOCK = threading.Lock()  # Gnani accounts may allow only one active request at a time
USAGE = {"day": date.today(), "n": 0}
DAILY_LIMIT = 150  # voice questions per day

LANGS = {
    "hi-IN": ("हिन्दी", "Hindi"), "bn-IN": ("বাংলা", "Bengali"), "en-IN": ("English", "English"),
    "ta-IN": ("தமிழ்", "Tamil"), "te-IN": ("తెలుగు", "Telugu"), "kn-IN": ("ಕನ್ನಡ", "Kannada"),
    "ml-IN": ("മലയാളം", "Malayalam"), "mr-IN": ("मराठी", "Marathi"),
    "gu-IN": ("ગુજરાતી", "Gujarati"), "pa-IN": ("ਪੰਜਾਬੀ", "Punjabi"),
}
ICONS = {"Farmers": "🌾", "Health": "🏥", "Housing": "🏠", "Women & Children": "👧",
         "Education": "🎓", "Business": "💼", "Pension & Savings": "🏦", "Employment": "🛠️"}
STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
          "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh",
          "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab",
          "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
          "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
          "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh",
          "Lakshadweep", "Puducherry"]

SYSTEM = """You help people with low literacy understand Indian government schemes.
Use ONLY the schemes listed below.
The first line of your reply must be exactly: IDS: followed by the ids of the 1 or 2 best schemes,
separated by commas, or IDS: NONE if nothing fits.
Then, on the next lines, write the answer in {lang}.
Rules for the answer:
- Only say a condition applies to the person if they said so themselves. Never say that a scheme "matches your profile".
- If a benefit is only for an age group the person is not in (for example 70 and above when they are 60), do not present it as theirs. Say it depends on the family being on the official list, or leave that scheme out.
- Keep the whole answer to 3 short sentences.
- Write plain sentences only. Do not use bullet points, asterisks, headings or lists.
- Use very simple words and at most 3 short sentences.
- Mention at most 2 schemes in the answer.
- Never guess details the person did not say, such as their age. If an age or other condition matters,
  say it as "if you are 70 or above".
- Respect age limits exactly. "Age limit: 21 to 59 years only" means a 60-year-old must never be offered that scheme.
- Never choose a scheme for one state unless the person said they live in that state.
- Never choose a scheme for women only unless the person said they are a woman.
- If the person describes themselves (state, age, gender, work) without a clear question, choose the
  schemes they may qualify for from those details.
- Say they may be eligible and should confirm at the office. Never say they are definitely eligible.
- Write every number and amount in words, never in digits.
- If they ask how to apply or which documents are needed, use the Documents and Steps.
- Only mention a date if the scheme information gives one.
- Never ask for or repeat Aadhaar numbers, bank account numbers, phone numbers or OTPs.
- If nothing fits, say you could not find a matching scheme and suggest the nearest CSC or panchayat
  office. Never say that help is not available.

Schemes:
{context}"""


@app.context_processor
def inject():
    return {"LANGS": LANGS, "ICONS": ICONS}


def age_note(slug):
    for field, allowed in RULES.get(slug, {}).get("must", []):
        if field == "age" and allowed[1] < 120:
            return f"Age limit: {allowed[0]} to {allowed[1]} years only."
    return ""


def catalog_text(schemes):
    return "\n\n".join(
        f"ID {s['id']}: {s['name_en']} (state: {s['state']})\n"
        f"Who can apply: {s['eligibility_en']} {age_note(s['slug'])}\n"
        f"Benefit: {s['benefit_en']}\n"
        f"Documents: {s['documents_en'].replace('|', ', ')}\n"
        f"Steps: {s['steps_en'].replace('|', ' Then ')}\n"
        f"Dates: {s['deadline_en'] or 'No verified date. Check the official site.'}"
        for s in schemes)


def parse_reply(reply, schemes):
    reply = reply.strip()
    lines = reply.split("\n", 1)
    if not lines[0].upper().startswith("IDS"):
        return [], reply.replace("*", "").replace("#", "").strip()
    answer = lines[1].strip() if len(lines) > 1 else ""
    answer = answer.replace("*", "").replace("#", "").strip()
    by_id = {s["id"]: s for s in schemes}
    found = []
    for n in re.findall(r"\d+", lines[0]):
        s = by_id.get(int(n))
        if s and s not in found:
            found.append(s)
    return found[:2], answer


@app.route("/")
def home():
    schemes = get_all()
    cats = {}
    for s in schemes:
        cats[s["category"]] = cats.get(s["category"], 0) + 1
    return render_template("home.html", cats=cats, total=len(schemes))


@app.route("/assistant")
def assistant():
    return render_template("assistant.html")


@app.route("/schemes")
def schemes_page():
    schemes = get_all()
    return render_template("schemes.html", schemes=schemes, cats=sorted({s["category"] for s in schemes}))


@app.route("/scheme/<int:sid>")
def scheme_page(sid):
    s = get_one(sid)
    if not s:
        abort(404)
    return render_template("scheme.html", s=s)


@app.route("/check", methods=["GET", "POST"])
def check():
    if request.method == "GET":
        return render_template("check.html", results=None, states=STATES)
    f = request.form
    try:
        age = int(f.get("age", ""))
    except ValueError:
        age = None
    answers = {"state": f.get("state", ""), "occupation": f.get("occupation", ""),
               "gender": f.get("gender", ""), "age": age, "area": f.get("area", ""),
               "land": f.get("land"), "house": f.get("house"), "bank": f.get("bank"),
               "tax": f.get("tax"), "girl": f.get("girl")}
    results, hidden = evaluate(answers, get_all())
    return render_template("check.html", results=results, hidden=hidden, states=STATES)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/ask", methods=["POST"])
def ask():
    today = date.today()
    if USAGE["day"] != today:
        USAGE["day"], USAGE["n"] = today, 0
    if USAGE["n"] >= DAILY_LIMIT:
        return jsonify({"error": "Daily demo limit reached. Please try again tomorrow."})
    USAGE["n"] += 1

    lang = request.form.get("lang", "hi-IN")
    if lang not in LANGS:
        lang = "hi-IN"
    path = os.path.join(tempfile.gettempdir(), uuid.uuid4().hex + ".wav")
    try:
        f = request.files.get("audio")
        if not f:
            return jsonify({"error": "No audio received. Please try recording again."})
        f.save(path)
        with open(path, "rb") as fh:
            if fh.read(4) != b"RIFF":
                return jsonify({"error": "Audio format not supported. Please try again."})
        with LOCK:
            t0 = time.time()
            text, _ = transcribe(path, lang)
            t1 = time.time()
            if not text.strip():
                return jsonify({"error": "Could not hear anything. Please try again."})
            all_schemes = get_all()
            reply = ask_llm(SYSTEM.format(lang=LANGS[lang][1], context=catalog_text(all_schemes)), text)
            schemes, answer = parse_reply(reply, all_schemes)
            if not answer:
                answer = reply.replace("*", "").replace("#", "").strip()
            t2 = time.time()
            audio = speak(answer, language=lang)
            t3 = time.time()
            print(f"TIMING listen={t1 - t0:.1f}s think={t2 - t1:.1f}s speak={t3 - t2:.1f}s")
        return jsonify({
            "transcript": text,
            "schemes": [{"id": s["id"], "name": s["name_en"]} for s in schemes],
            "answer": answer,
            "audio": base64.b64encode(audio).decode(),
        })
    except Exception as e:
        print("ASK ERROR:", e)  # you see this in your terminal or Render logs only
        msg = "Sorry, something went wrong. Please try again in a moment."
        if "429" in str(e):
            msg = "The service is busy. Please wait a few seconds and try again."
        return jsonify({"error": msg}), 500
    finally:
        if os.path.exists(path):
            os.remove(path)  # recordings are never kept


if __name__ == "__main__":
    app.run(debug=True)