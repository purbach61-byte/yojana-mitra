# Each rule is (field, allowed values), or ("age", (min, max)).
# needs_check=True means our questions can't confirm everything, so the best result is "maybe".
RULES = {
 "pm-kisan":   {"must": [("land", ["yes"]), ("tax", ["no"])], "needs_check": True,
                "why": "Meant for farmer families who own cultivable land."},
 "pm-fasal-bima": {"must": [("occupation", ["farmer"])], "needs_check": False,
                "why": "Meant for farmers, including tenant farmers."},
 "ayushman":   {"must": [], "needs_check": True,
                "why": "Families on official lists, and every citizen aged 70 and above, are covered."},
 "pmay-g":     {"must": [("area", ["rural"]), ("house", ["no"])], "needs_check": True,
                "why": "Meant for rural families without a proper house, chosen from official lists."},
 "ujjwala":    {"must": [("gender", ["female"]), ("age", (18, 120))], "needs_check": True,
                "why": "Meant for adult women from poor households without a gas connection."},
 "sukanya":    {"must": [("girl", ["yes"])], "needs_check": False,
                "why": "Meant for families with a girl child below 10 years."},
 "nsp":        {"must": [("occupation", ["student"])], "needs_check": True,
                "why": "Scholarships differ by course, category and state, so check each one."},
 "mudra":      {"must": [("occupation", ["self_employed", "unemployed", "homemaker", "worker"])], "needs_check": True,
                "why": "Meant for small businesses and people starting one."},
 "apy":        {"must": [("age", (18, 40)), ("bank", ["yes"]), ("tax", ["no"])], "needs_check": True,
                "why": "Meant for workers aged 18 to 40 with a bank account."},
 "pmjdy":      {"must": [("bank", ["no"])], "needs_check": False,
                "why": "Meant for people who do not yet have a bank account."},
 "vb-g-ram-g": {"must": [("area", ["rural"]), ("age", (18, 120)),
                         ("occupation", ["farmer", "worker", "unemployed", "homemaker", "other"])],
                "needs_check": True,
                "why": "Meant for rural households whose adults can do unskilled manual work."},
 "subhadra":   {"must": [("gender", ["female"]), ("age", (21, 59)), ("tax", ["no"])], "needs_check": True,
                "why": "Meant for women of Odisha aged 21 or above and below 60. Other conditions apply."},
 "mbpy":       {"must": [("age", (60, 120))], "needs_check": True,
                "why": "Meant for residents of Odisha aged 60 or above. Widows of any age can also apply."},              
}


def _test(rule, a):
    field, allowed = rule
    v = a.get(field)
    if v in (None, "", "unsure"):
        return "unknown"
    if field == "age":
        return "ok" if allowed[0] <= v <= allowed[1] else "fail"
    return "ok" if v in allowed else "fail"


def evaluate(a, schemes):
    out, hidden = [], 0
    for s in schemes:
        r = RULES.get(s["slug"])
        if not r:
            continue
        tests = list(r["must"])
        if s["state"] != "All India":
            tests.append(("state", [s["state"]]))
        results = [_test(t, a) for t in tests]
        if "fail" in results:
            hidden += 1
            continue
        sure = all(x == "ok" for x in results) and not r["needs_check"]
        if s["slug"] == "ayushman" and (a.get("age") or 0) >= 70:
            sure = True  # all citizens aged 70 and above are covered, whatever their income
        out.append({"scheme": s, "status": "likely" if sure else "maybe", "why": r["why"]})
    out.sort(key=lambda x: x["status"] != "likely")
    return out, hidden