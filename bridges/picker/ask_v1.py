#!/usr/bin/env python3
"""ask_v1.py (bridges, picker): asks the standard questions (questions.json) and makes a protocol part in your own library.
  python3 ask_v1.py
? shows help. A description is only saved as ready when the example messages come out right; otherwise it is kept as a draft, and says why."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import library_v1 as L
Q = json.load(open(os.path.join(HERE, "questions.json"))); esc = lambda t: t.replace("\\r", "\r").replace("\\n", "\n").replace("\\t", "\t")
def ask(q, ok=lambda x: ""):
    """one question, asked again until the answer can be used"""
    while True:
        print("\n" + q["ask"])
        for i, (k, t) in enumerate(q.get("choices", {}).items()): print("  %d  %-16s %s" % (i + 1, k, t))
        try: a = input("> ")
        except EOFError: raise SystemExit("\nstopped: nothing was saved")
        a = a if q.get("raw") else a.strip()
        if a == "?": print("  " + q.get("help", "no more help for this one")); continue
        try:
            if "choices" in q:
                c = list(q["choices"]); a = c[int(a) - 1] if a.isdigit() and 1 <= int(a) <= len(c) else a
                if a not in c: print("  please choose one of the list"); continue
            elif q.get("yesno"):
                if a.lower()[:1] not in ("y", "n"): print("  yes or no, please"); continue
                a = a.lower()[0] == "y"
            elif "number" in q or "real" in q:
                lo, hi = q.get("number") or q["real"]; a = int(a, 0) if "number" in q else float(a)
                if not lo <= a <= hi: print("  from %s to %s, please" % (lo, hi)); continue
            elif not a and not q.get("empty"): print("  an answer is needed here"); continue
            e = ok(a)
        except ValueError: e = "that is not a number that can be used here"
        if e: print("  " + e); continue
        return a
def name_ok(n): return "" if L.re.fullmatch(r"[a-z][a-z0-9_]{2,40}", n) and n not in L.names() else "3 to 41 small letters, digits or _, beginning with a letter, and not one that exists already"
def questions(d, x, qs):
    for q in qs:
        if q.get("when_bytes") and x.get("bytes", 1) < q["when_bytes"]: continue
        def ok(a):
            if q["to"] == "hex": return "" if bytes.fromhex(a) else "at least one byte"
            if q["to"] in ("poly", "start", "xor"): return "" if 0 <= int(a, 16) <= 0xFFFF else "at most FFFF"
            return name_ok(a) if q["to"] == "name" else ""
        a = ask(dict(q, raw=q["to"] == "text"), ok); x[q["to"]] = esc(a) if q["to"] == "text" else "0x%04x" % int(a, 16) if q["to"] in ("poly", "start", "xor") else a
def picture(d):
    for i, x in enumerate(d["frame"]): print("   %d  %-8s %s" % (i + 1, x["is"], ", ".join("%s %r" % (k, v) for k, v in x.items() if k != "is")))
def main():
    d = {}; print("A new protocol part. ? gives help on a question."); questions(d, d, Q["start"]); d["links"] = ["uart"]; d["frame"] = F = []; form = d["form"]
    while True:
        if F: print("\nso far:"); picture(d)
        k = ask({"ask": Q["parts"]["ask"], "choices": {k: t for k, t in Q["parts"]["choices"].items() if form == "binary" or k not in ("counter", "any")}})
        if k == "end":
            if any(x["is"] == "value" for x in F): break
            print("  there is no value in it yet"); continue
        if k not in ("fixed", "any") and any(x["is"] == k for x in F): print("  there is a part '%s' already; one is the most" % k); continue
        x = {"is": k}
        if k == "check":
            if not F: print("  a check needs something before it"); continue
            C = Q["check"]; p = ask({"ask": C["ask"], "choices": {n: t["title"] for n, t in C["presets"].items()}}); x.update(C["presets"][p]["set"])
            if p == "own": questions(d, x, C["own"])
            a = ask({"ask": "%s (1 to %d)" % (C["first"], len(F)), "number": [1, len(F)]}); x["covers"] = [a, ask({"ask": "%s (%d to %d)" % (C["last"], a, len(F)), "number": [a, len(F)]})]
            if form == "binary" and "crc" in x["kind"]: x["order"] = ask(C["order"])
        else: questions(d, x, Q[k][form])
        F.append(x)
    questions(d, d, Q["end"]); d["examples"] = []
    try: f = L.Frame(d)
    except L.Wrong as e: f = None; print("\nThis can not work yet: %s" % e)
    E = Q["example"]; print("\n" + E["ask"])
    while True:
        def ok(a): return "" if not a or form == "text" or bytes.fromhex(a) else "at least one byte"
        m = ask({"ask": E["message"][form], "empty": True}, ok)
        if not m: break
        e = {"text": esc(m)} if form == "text" else {"hex": m}; e["address"] = ask({"ask": E["address"], "number": [0, 65535]}) if any(x["is"] == "address" for x in F) else 0; e["value"] = ask({"ask": E["value"], "number": [-(1 << 31), 1 << 32]}); d["examples"].append(e)
    print("\nyour description:"); picture(d); bad = "" if f else "the description is not complete"; p = os.path.join(L.MINE, d["name"] + (".json" if f else ".draft"))
    if f:
        f = L.Frame(d); bad = f.examples()
        for n in f.notes: print("remember: " + n)
        if not bad: print("written by us, address 1, value 1234: %r" % ((f.build(1 if f.a else 0, 1234) or b"(does not fit)") if f.text else (f.build(1 if f.a else 0, 1234) or b"").hex(" ")))
    if bad: p = p.replace(".json", ".draft")
    os.makedirs(L.MINE, exist_ok=True); open(p, "w").write(json.dumps(d, indent=1) + "\n")
    if bad: print("\nNOT READY: %s\nkept as a draft: %s\nCorrect it there, then: python3 library_v1.py check %s ; when it is right, give it the ending .json" % (bad, p, p)); return 1
    L.note(d["name"], "remark", "", "made with the standard questions; source: %s; its %d examples come out right" % (d["source"], len(d["examples"])))
    print("\nREADY: %s is in your library (%s).\nNext: python3 test_frame_v1.py %s   tests it in simulation and notes the result" % (d["name"], p, d["name"])); return 0
if __name__ == "__main__": sys.exit(main())
