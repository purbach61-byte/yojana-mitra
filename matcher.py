import os
import re
import sqlite3
from gnani_client import ask_llm

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schemes.db")


def _rows(sql, args=()):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql, args)]
    con.close()
    return rows


def get_all():
    return _rows("SELECT * FROM schemes ORDER BY category, name_en")


def get_one(sid):
    r = _rows("SELECT * FROM schemes WHERE id=?", (sid,))
    return r[0] if r else None


def find_schemes(question, top_k=2):
    schemes = get_all()
    catalog = "\n".join(
        f'{s["id"]}: {s["name_en"]} - {s["summary_en"]} Who can apply: {s["eligibility_en"]}'
        for s in schemes)
    reply = ask_llm(
        "Match the person's question (it may be in any Indian language) to the government schemes below. "
        "Reply with ONLY the ids of schemes that directly help with what the person asked, "
        "most relevant first, separated by commas. Return at most 2, and only one if the second is a weak fit. "
        "Do not return a scheme the person is clearly too old or too young for. "
        "If nothing fits, reply NONE.\n\n" + catalog,
        question,
    )
    by_id = {s["id"]: s for s in schemes}
    found = []
    for n in re.findall(r"\d+", reply):
        s = by_id.get(int(n))
        if s and s not in found:
            found.append(s)
    return found[:top_k]