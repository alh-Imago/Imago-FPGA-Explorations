#!/usr/bin/env python3
"""record_v2.py OUT.html: a recording of live_v2 (record_v1.py with scales and history): tank_yard as a whole simulated chip. First a short run that the page plays again, ten times slower than chip time; then more readings, only for the history page. The values are made up."""
import json, math, os, random, shutil, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(); os.environ["PICKER_DATA"] = D; sys.path[:0] = [os.path.join(H, ".."), H]
import gen_bridge_v2 as G, links_v1 as L, session_v1 as S, channels_v1 as C, history_v1 as HI, live_v2 as V
d = G.Design(json.load(open(os.path.join(H, "../specs/tank_yard.json")))); k = L.SimLink(d); s = S.Session(d, k); s.connect(); ch = C.Channels(d.name, V.defaults(d)); h = HI.History(d.name); h.begin(k.name)
for c, x in {0: dict(name="Diesel tank", unit="m", step="0.01", meaning="Depth from the bottom of the tank"), 1: dict(name="Water tank", unit="m", step="0.01"), 2: dict(name="Main pump", unit="rpm"), 3: dict(name="Outside heat", unit="°C", step="0.1", meaning="Sensor on the pump house wall")}.items(): ch.set(c, x)
AT = {c: (l.i, n) for l, n, c in d.units}
def send(c, real, how=""): i, n = AT[c]; s.send_value(i, n, S.shown(ch.scale(c).whole(real), s.places_in[i]), how); h.look(s, ch)
t0 = k.now(); views = []; rev = 0; SLOW = 10
def snap(note=None):
    global rev
    if s.rev != rev or note: v = s.view(rev); v["auto"] = []; v["now"] -= t0; views.append({"t": round((k.now() - t0) * SLOW, 3), "v": json.loads(json.dumps(v)), **({"note": note} if note else {})}); rev = s.rev
def until(t):
    while k.now() - t0 < t:
        if s.rest: k.clocks(20000)
        else: s.tick()
        h.look(s, ch); snap()
snap("The page is connected to the design.")
STEPS = [(.15, "The diesel gauge sends 12.50 m. It goes to two lines out.", lambda: send(0, "12.50")), (.35, "The main pump sends 1450 rpm.", lambda: send(2, "1450")), (.55, "The water gauge and the heat sensor at the same moment.", lambda: (send(1, "3.07"), send(3, "-2.0"))),
 (.80, "A message damaged on the way: the design must refuse it.", lambda: send(0, "12.61", "damaged")), (1.0, "The display stops listening, and the gauge goes on.", lambda: (s.hold(0, True), send(0, "12.70"))), (1.1, None, lambda: send(0, "12.80")), (1.2, None, lambda: send(0, "12.90")),
 (1.65, "The display listens again.", lambda: s.hold(0, False)), (1.8, "And the next reading arrives.", lambda: send(0, "13.00"))]
for t, note, f in STEPS: until(t); f(); snap(note)
until(2.1); r = random.Random(4); n = s.n
for i in range(70):
    send(0, "%.2f" % (13 - .045 * i + (1.6 if i > 45 else 0) + r.uniform(-.03, .03))); send(2, "%d" % (1450 + 90 * math.sin(i / 7) + r.uniform(-8, 8)))
    if i % 3 == 0: send(1, "%.2f" % (3.07 + .02 * i))
    if i % 4 == 0: t = k.now(); [s.tick() for _ in range(8)]; send(3, "%.1f" % (-2 + 5 * math.sin(i / 30)))
    while s.tick(): pass
    h.look(s, ch)
h.save(); k.close(); hist = {str(c): h.find(c, limit=40) for c in AT}; mom = {x["id"]: h.moment(x["t"], x["link"]) for q in hist.values() for x in q["rows"]}
for v in mom.values(): [x.pop("fate") for x in v]
for v in views: v["v"]["log"] = [dict(r, at=round(r["at"] - t0, 6), readings=[dict(q, outs=[dict(o, at=o["at"] and round(o["at"] - t0, 6)) for o in q["outs"]]) for q in r["readings"]]) for r in v["v"]["log"]]
p = open(os.path.join(H, "page_v2.html"), encoding="utf-8").read(); data = json.dumps({"info": dict(s.info(), live=True), "sheet": ch.table(), "views": views, "hist": hist, "moments": mom}, separators=(",", ":")).replace("<", "\\u003c"); a = "<script>\nconst $"; assert p.count(a) == 1
m = '<title>Live bridge: tank yard, a recording</title>\n<meta name="claude:search" content="Recording of a two-part tool for a generated FPGA interface bridge. Live: messages sent into the lines on the left, channels with their scale and unit in the middle, what the design sends out on the right. History: a chart and list of all readings of a channel, and every channel at one moment. Plays by itself.">'
open(sys.argv[1], "w", encoding="utf-8").write(p.replace(a, "<script>window.RECORDED=" + data + "</script>" + a).replace("<title>Live bridge</title>", m)); shutil.rmtree(D); print("%d looks, %d messages (%d played again), %d differences" % (len(views), s.n, n, len(s.errors))); sys.exit(bool(s.errors))
