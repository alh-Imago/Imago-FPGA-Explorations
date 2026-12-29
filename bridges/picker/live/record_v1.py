#!/usr/bin/env python3
"""record_v1.py OUT.html: a recording of the live view: tank_yard as a whole simulated chip, a short run of wishes, with everything that the page was shown. The result is one page that plays it again without the program. Shown ten times slower than chip time."""
import json, os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, ".."), H]
import gen_bridge_v2 as G, links_v1 as L, session_v1 as S
d = G.Design(json.load(open(os.path.join(H, "../specs/tank_yard.json")))); k = L.SimLink(d); s = S.Session(d, k); s.connect(); t0 = k.now(); views = []; rev = 0; SLOW = 10
def snap(note=None):
    global rev
    if s.rev != rev or note: v = s.view(rev); v["auto"] = []; v["now"] -= t0; views.append({"t": round((k.now() - t0) * SLOW, 3), "v": json.loads(json.dumps(v)), **({"note": note} if note else {})}); rev = s.rev
def until(t):
    while k.now() - t0 < t:
        if s.rest: k.clocks(20000)
        else: s.tick()
        snap()
snap("The page is connected to the design.")
STEPS = [(.15, "A tank gauge sends 12.50. It goes to two lines out.", lambda: s.send_value(0, 0, "12.50")), (.35, "A pump sends 1450.", lambda: s.send_value(1, 0, "1450")),
 (.55, "The second gauge and the second pump at the same moment.", lambda: (s.send_value(0, 1, "3.07"), s.send_value(1, 1, "-20"))), (.80, "A message damaged on the way: the design must refuse it.", lambda: s.send_value(0, 0, "12.61", "damaged")),
 (1.0, "The display stops listening, and the gauge goes on.", lambda: (s.hold(0, True), s.send_value(0, 0, "12.70"))), (1.1, None, lambda: s.send_value(0, 0, "12.80")), (1.2, None, lambda: s.send_value(0, 0, "12.90")), (1.65, "The display listens again.", lambda: s.hold(0, False)), (1.8, "And the next reading arrives.", lambda: s.send_value(0, 0, "13.00"))]
for t, note, f in STEPS: until(t); f(); snap(note)
until(2.1); k.close(); print("%d looks, %d messages, %d differences" % (len(views), s.n, len(s.errors))); [print(r["id"], r["value"], [(o["line"], o["state"], o.get("ms")) for q in r["readings"] for o in q["outs"]], [x["why"] for x in r["refused"]]) for r in s.log]
for v in views: v["v"]["log"] = [dict(r, at=round(r["at"] - t0, 6), readings=[dict(q, outs=[dict(o, at=o["at"] and round(o["at"] - t0, 6)) for o in q["outs"]]) for q in r["readings"]]) for r in v["v"]["log"]]
p = open(os.path.join(H, "page_v1.html"), encoding="utf-8").read(); data = json.dumps({"info": s.info(), "views": views}, separators=(",", ":")).replace("<", "\\u003c"); a = "<script>\nconst $"; assert p.count(a) == 1
open(sys.argv[1], "w", encoding="utf-8").write(p.replace(a, "<script>window.RECORDED=" + data + "</script>" + a).replace("<title>Live bridge</title>", "<title>Live bridge: tank yard, a recording</title>\n<meta name=\"claude:search\" content=\"Recording of a live view of a generated FPGA interface bridge: messages sent into the lines on the left, channels in the middle, what the design sends out on the right, and a log of every message with its bytes. Plays by itself; press Details on a message.\">")); sys.exit(bool(s.errors))
