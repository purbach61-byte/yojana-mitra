import os
import uuid
import base64
import tempfile
import threading
from datetime import date
from flask import Flask, request, jsonify, render_template, abort
from gnani_client import transcribe, speak, ask_llm
from matcher import find_schemes, get_all, get_one
from eligibility import evaluate

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # reject uploads over 5 MB
LOCK = threading.Lock()  # Gnani accounts may allow only one active request at a time
USAGE = {"day": date.today(), "n": 0}
DAILY_LIMIT = 300  # voice questions per day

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
Answer ONLY from the scheme information below.
Reply in {lang}. Use very simple words and at most 4 short sentences.
Write every number and amount in words, never in digits.
Never say the person is definitely eligible. Say they may be eligible and should confirm at the office.
If they ask how to apply or which documents are needed, use the Documents and Steps below.
Only mention a date if the information below gives one.
Never ask for or repeat Aadhaar numbers, bank account numbers, phone numbers or OTPs.
If the person says such a number, tell them not to share it.
If no scheme matches, never say that help is not available. Say you could not find a matching scheme
and suggest the nearest CSC or panchayat office.

Scheme information:
{context}"""


@app.context_processor
def inject():
    return {"LANGS": LANGS, "ICONS": ICONS}


def build_context(schemes):
    if not schemes:
        return "NO MATCHING SCHEME FOUND."
    parts = []
    for s in schemes:
        parts.append(
            f"Scheme: {s['name_en']}\nWho can apply: {s['eligibility_en']}\nBenefit: {s['benefit_en']}\n"
            f"Documents: {s['documents_en'].replace('|', ', ')}\n"
            f"Steps: {s['steps_en'].replace('|', ' Then ')}\n"
            f"Dates: {s['deadline_en'] or 'No verified date. Check the official site.'}")
    return "\n\n".join(parts)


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
            text, _ = transcribe(path, lang)
            if not text.strip():
                return jsonify({"error": "Could not hear anything. Please try again."})
            schemes = find_schemes(text)
            answer = ask_llm(SYSTEM.format(lang=LANGS[lang][1], context=build_context(schemes)), text)
            audio = speak(answer, language=lang)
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