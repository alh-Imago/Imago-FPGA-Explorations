#!/usr/bin/env python3
"""test_live_v2.py: the channel sheet, the history and the page's server of live_v2.py.
1. Scales: real value <-> whole number against exact fractions, also with a zero point and a falling scale.
2. History: random readings with scales that change on the way; every search against a plain search through a list.
3. The whole thing with a simulated chip: what the history holds equals the session's log, a scale changed on the way leaves old readings as they were, and a program that is killed loses at most its last second.
4. The server: senseless wishes and other web sites are refused; looking back works with no chip."""
import http.client, json, os, random, shutil, signal, subprocess, sys, tempfile, time
from fractions import Fraction as Fr
HERE = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(prefix="live2_"); os.environ["PICKER_DATA"] = D; sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import channels_v1 as C, history_v1 as H
bad = 0
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-66s %s" % (name, "right" if ok else "WRONG " + str(more)), flush=True)
def refused(f):
    try: f(); return False
    except C.Bad: return True
def scales(r, n=4000):
    for _ in range(n):
        st = r.choice(["1", "0.01", "0.25", "-0.1", "5", "0.0001", "1.8", "-3"]); z = r.choice(["0", "-40", "32", "0.5", "1000000"]); k = C.Scale({"step": st, "zero": z}); w = r.choice([r.randrange(-1 << 23, 1 << 23), r.randrange(-9, 9)]); t = k.real(w)
        if Fr(t) != w * Fr(st) + Fr(z) or k.whole(t) != w or not refused(lambda: k.whole(str(float(t) + float(st) / 3))): return "%s %s %d %s" % (st, z, w, t)
    return ""
def search(r):
    ch = C.Channels("t", {0: {"name": "a", "step": "0.01"}, 1: {"name": "b"}}); h = H.History("t"); L = []; t = 1.7e9; run = {}
    for link in ("card", "simulated chip"): h.begin(link); run[link] = h.run
    for i in range(3000):
        if i % 700 == 699: ch.set(0, {"name": "a", "unit": "u%d" % i, "step": r.choice(["-0.5", "0.1", "2"]), "zero": r.choice(["0", "-7", "3.3"])})
        t += r.random(); c = r.randrange(2); w = r.randrange(-500, 500); link = r.choice(list(run)); m = h.db.execute("INSERT INTO message (run,n,t,chip,line,how,hex,refused) VALUES (?,?,?,0,'x','message','','')", (run[link], i, t)).lastrowid
        h.db.execute("INSERT INTO reading (message,t,channel,whole,scale,fate) VALUES (?,?,?,?,?,'[]')", (m, t, c, w, h.scale(c, ch.now(c)))); k = ch.scale(c); L.append((t, c, link, Fr(k.real(w)), k.text(w)))
    h.save()
    for _ in range(150):
        c = r.randrange(2); f = {}; T = [x[0] for x in L]
        if r.random() < .5: f["link"] = r.choice(list(run))
        if r.random() < .5: f["t0"] = r.choice(T)
        if r.random() < .5: f["t1"] = r.choice(T)
        if r.random() < .5: f["low"] = "%.3f" % r.uniform(-300, 300)
        if r.random() < .5: f["high"] = "%.3f" % r.uniform(-300, 300)
        want = [x for x in L if x[1] == c and x[2] == f.get("link", x[2]) and f.get("t0", 0) <= x[0] <= f.get("t1", 9e9) and Fr(f.get("low", "-99999999")) <= x[3] <= Fr(f.get("high", "99999999"))]; g = h.find(c, limit=9999, points=r.choice([50, 9999]), **f)
        if g["count"] != len(want) or [x["text"] for x in g["rows"]] != [x[4] for x in want[::-1]]: return "search %s: %d, wanted %d" % (f, g["count"], len(want))
        if want and (abs(min(p[2] for p in g["points"]) - float(min(x[3] for x in want))) > 1e-6 or abs(max(p[3] for p in g["points"]) - float(max(x[3] for x in want))) > 1e-6): return "a peak is lost in the picture"
        if len(list(h.csv(c, **f))) != len(want) + 1: return "csv"
        t = r.choice(T) + r.random() - .5; m = {x["channel"]: x["text"] for x in h.moment(t)}; w = {x[1]: x[4] for x in L if x[0] <= t}
        if m != w: return "moment %s %s" % (m, w)
    h.close(); return ""
class Page:
    def __init__(s, *a, env=None):
        s.p = subprocess.Popen([sys.executable, os.path.join(HERE, "live_v2.py"), os.path.join(HERE, "specs/tank_yard.json"), "--no-browser", "--port", "0", *a], stdout=subprocess.PIPE, text=True, env=env); s.port = 0
        for l in s.p.stdout:
            if "open http" in l: s.port = int(l.split("127.0.0.1:")[1].split("/")[0]); break
    def ask(s, m, path, body=None, **hd): c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=40); c.request(m, path, body, dict({"Host": "127.0.0.1:%d" % s.port}, **{k.replace("_", "-"): v for k, v in hd.items()})); q = c.getresponse(); z = q.read(); c.close(); return q.status, z
    def get(s, path): return json.loads(s.ask("GET", path)[1])
    def do(s, **o): return json.loads(s.ask("POST", "/do", json.dumps(o), X_Live="1")[1])
    def rest(s):
        for _ in range(300):
            v = s.get("/view")
            if v["rest"]: return v
            time.sleep(.1)
def whole():
    p = Page(); ck("the page starts", p.port); ck("scale from the protocol: 1250 is 12.50", p.get("/sheet")["0"]["example"] == "12.50" and p.get("/sheet")["2"]["example"] == "1250")
    p.do(do="value", line=0, unit=0, value="12.50"); p.do(do="value", line=1, unit=0, value="300"); p.rest(); p.do(do="sheet", channel=0, name="Diesel", unit="cm", step="1", zero="100", meaning="depth"); p.do(do="sheet", channel=2, name="Heat", unit="°C", step="-0.5", zero="20")
    p.do(do="value", line=0, unit=0, value="1350"); p.do(do="value", line=1, unit=0, value="19.5"); p.do(do="value", line=0, unit=1, value="1.00", how="damaged"); v = p.rest(); L = {m["id"]: m for m in v["log"]}
    ck("a real value goes in as its whole number", [q["raw"] for m in v["log"] for q in m["readings"]] == [1250, 300, 1250, 1], v["log"]); ck("no differences from what was expected", v["wrong"] == 0)
    h0, h2 = p.get("/history?channel=0"), p.get("/history?channel=2"); ck("old readings keep their scale", [x["text"] for x in h0["rows"]] == ["1350 cm", "12.50"] and [x["text"] for x in h2["rows"]] == ["19.5 °C", "300"] and len(h0["units"]) == 2, h0["rows"])
    o = [(x["state"], x["ms"], x["hex"]) for r in h0["rows"] for x in r["fate"]]; ck("the history holds what the session says", o == [(x["state"], x["ms"], x["hex"]) for n in (3, 1) for x in L[n]["readings"][0]["outs"]] and all(x[0] == "sent" for x in o), o)
    W = [dict(do="value", line=0, unit=0, value="1350.5"), dict(do="value", line=0, unit=0, value="x"), dict(do="value", line=9, unit=0, value="1"), dict(do="value", line=0, unit=0), dict(do="value", line=0, unit=0, value="99999999"), dict(do="repeat", line=0, unit=0, value="1", ms=5), dict(do="sheet", channel=0, step="0"), dict(do="sheet", channel=0, step="1e99"), dict(do="sheet", channel=0, step="nan"), dict(do="sheet", channel=9, step="1"), dict(do="sheet", channel=0, name="x" * 41), dict(do="nonsense")]
    ck("12 senseless wishes refused", all("error" in p.do(**w) for w in W)); ck("and the sheet is as it was", p.get("/sheet")["0"]["example"] == "1350 cm" and p.get("/sheet")["0"]["changes"] == 1)
    ck("other web sites are refused", p.ask("GET", "/history?channel=0", Host="evil.example")[0] == 403 and p.ask("POST", "/do", '{"do":"sheet","channel":0}')[0] == 403); ck("senseless searches", all(p.ask("GET", q)[0] == 400 for q in ("/history?channel=x", "/history", "/history?channel=0&t0=inf", "/csv?channel=0&t1=abc")) and "error" in p.get("/history?channel=0&low=abc"))
    p.do(do="value", line=0, unit=0, value="1400"); p.rest(); time.sleep(1.6); p.p.kill(); p.p.wait()
    e = dict(os.environ, PATH="/usr/bin-none", CORE="/nowhere"); q = Page("--history", env=e); h = q.get("/history?channel=0"); ck("after a kill, looking back with no chip and no Verilator", h["count"] == 3 and h["rows"][0]["text"] == "1400 cm" and all(x["state"] == "sent" for x in h["rows"][0]["fate"]), h["rows"][:1])
    ck("sending is refused there", "error" in q.do(do="value", line=0, unit=0, value="1")); ck("search by real value", q.get("/history?channel=0&low=1300&high=1360")["count"] == 1); q.p.send_signal(signal.SIGINT); ck("it stops cleanly", q.p.wait(10) == 0)
r = random.Random(5); e = scales(r); ck("4000 values through random scales and back", not e, e); e = search(r); ck("150 searches through 3000 readings with 5 scales", not e, e); whole(); shutil.rmtree(D); print("LIVE VIEW 2 %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
