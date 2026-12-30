#!/usr/bin/env python3
"""record_v3.py OUT.html: a recording of live_v3: the whole simulated chip wfstk2, shown a thousand times slower than chip time; then more readings, only for the history page. The values are made up."""
import json, math, os, random, shutil, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(); os.environ["PICKER_DATA"] = D; sys.path[:0] = [os.path.join(H, ".."), H]
import links_v2 as L, session_v2 as S, channels_v1 as C, history_v1 as HI, live_v2 as V2, live_v3 as V, steps_v1 as ST
spec = os.path.join(H, "../../../wirefab-stack/builds/wfstk2/build/wfstk2.json"); st = L.S2.Stack(json.load(open(spec))); d = st.d; k = L.SimLink(st, print); s = S.Session(st, k); s.connect(); ch = C.Channels(st.name, V2.defaults(d)); h = HI.History(st.name); h.begin(k.name)
for c, x in {0: dict(name="Mains power", unit="kW", step="0.1"), 1: dict(name="Boiler pressure", unit="bar", step="0.01", meaning="Must stay below 6.00"), 2: dict(name="Flow", unit="l/min", step="1"), 3: dict(name="Height", unit="m", step="0.1"), 4: dict(name="Speed over ground", unit="m/s", step="0.01"), 5: dict(name="Engine", unit="rpm", step="1"), 6: dict(name="Oil heat", unit="°C", step="0.1"), 7: dict(name="Spare", step="1")}.items(): ch.set(c, x)
AT = {c: (l.i, n) for l, n, c in d.units}
def send(c, real, how=""): i, n = AT[c]; s.send_value(i, n, S.S.shown(ch.scale(c).whole(real), s.places_in[i]), how); h.look(s, ch)
t0 = k.now(); views = []; rev = 0; SLOW = 1000
def snap(note=None):
    global rev
    if s.rev != rev or note: v = s.view(rev); v["auto"] = []; v["now"] -= t0; views.append({"t": round((k.now() - t0) * SLOW, 3), "v": json.loads(json.dumps(v)), **({"note": note} if note else {})}); rev = s.rev
def until(t):
    while k.now() - t0 < t / SLOW:
        if s.rest: k.clocks(20000)
        else: s.tick()
        h.look(s, ch); snap()
snap("The page is connected to the design.")
STEPS = [(1, "Boiler pressure comes in as Modbus. It crosses both wirefabs and leaves on the line 'plant'.", lambda: send(1, "4.75")), (5, "Height comes in as GPS-style text. Its group is a direct out of the first wirefab.", lambda: send(3, "12.5")), (9, "The engine sends a CAN frame. It leaves as a CAN frame on 'logger', with another identifier.", lambda: send(5, "2150")),
 (13, "Three lines at the same moment.", lambda: (send(0, "7.4"), send(4, "3.21"), send(6, "88.5"))), (18, "A message damaged on the way: refused at the door.", lambda: send(1, "4.80", "damaged")), (22, "A word sent by hand, without a protocol, to a free out.", lambda: s.word(9, 0, 1250))]
for t, note, f in STEPS: until(t); f(); snap(note)
until(27); r = random.Random(4); n = s.n
for i in range(60):
    send(1, "%.2f" % (4.75 + .5 * math.sin(i / 9) + r.uniform(-.04, .04))); send(5, "%d" % (2150 + 400 * math.sin(i / 6) + r.uniform(-20, 20))); send([0, 2, 3, 4, 6][i % 5], ["7.%d" % (i % 10), "%d" % (40 + i % 7), "12.%d" % (i % 10), "3.%02d" % (20 + i), "%.1f" % (88 + i / 10)][i % 5])
    while s.tick(): pass
    h.look(s, ch)
h.save(); k.close(); hist = {str(c): h.find(c, limit=30) for c in AT}; mom = {x["id"]: h.moment(x["t"], x["link"]) for q in hist.values() for x in q["rows"]}
for v in mom.values(): [x.pop("fate") for x in v]
for v in views:
    v["v"]["log"] = [dict(x, at=round(x["at"] - t0, 6), readings=[dict(q, outs=[dict(o, at=o["at"] and round(o["at"] - t0, 6)) for o in q["outs"]]) for q in x["readings"]]) for x in v["v"]["log"]]
steps = {"steps": [ST.steps(st)[0], {"step": "simulated", "state": "done", "text": "whole chip, 13 parts right (29 Dec 2026)"}, {"step": "timing", "state": "done", "text": "WNS 4.591 ns, WHS 0.024 ns, unrouted nets 0"}, {"step": "on the card", "state": "done", "text": "card test right, 13 parts (30 Dec 2026)"}]}
p = open(os.path.join(H, "page_v3.html"), encoding="utf-8").read(); data = json.dumps({"info": dict(s.info(), live=True), "sheet": ch.table(), "views": views, "hist": hist, "moments": mom, "steps": steps}, separators=(",", ":")).replace("<", "\\u003c"); a = "<script>\nconst $"; assert p.count(a) == 1
m = '<title>Live design: two joined wirefabs, a recording</title>\n<meta name="claude:search" content="Recording of a live page for an FPGA design with two joined wirefabs. A picture shows messages in Modbus, GPS-style text and CAN frames crossing the design and leaving in other protocols; below are the lines, the channels with scale and unit, a log of every byte, and a history page with a chart. Plays by itself.">'
open(sys.argv[1], "w", encoding="utf-8").write(p.replace(a, "<script>window.RECORDED=" + data + "</script>" + a).replace("<title>Live bridge</title>", m)); shutil.rmtree(D); print("%d looks, %d messages (%d played again), %d differences" % (len(views), s.n, n, len(s.errors))); sys.exit(bool(s.errors))
