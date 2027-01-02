#!/usr/bin/env python3
"""test_servo_v1.py [SECONDS] [--build]: the servo block: what is refused; blocks/servo_joystick.json in simulation, its ESP32 sketch sending a stick that moves and measuring the pulses, watch_v2.py comparing them; other shapes; the line taken off for 3 s; planted faults. --build: placed for the Tang."""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); F = H + "/.."; sys.path[:0] = [H, F, F + "/../bridges/builds/rw4/card"]; import gen_lines_v2 as G, bench_v1 as Q
A = [x for x in sys.argv[1:] if x != "--build"]; S = int(A[0]) if A else 14; bad = 0; T = tempfile.mkdtemp(prefix="srv_"); D = lambda: json.load(open(F + "/blocks/servo_joystick.json")); b = lambda d, n: next(x for x in d["blocks"] if x["name"] == n)
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-120s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else str(more)[:900]), flush=True)
up = lambda **k: lambda d: b(d, "arm").update(k)
for name, change, word in (("a value that does not come in", up(of="elbow"), "which value turns it"), ("a stop outside the range", up(stops=[10, 200]), "how far it may turn"), ("a place for silence beyond the stops", up(quiet=175), "within its stops"), ("a pulse no servo takes", up(pulse_us=[100, 2500]), "between 400 and 2600"), ("a range without width", up(range=[90, 90]), "two different numbers"), ("silence shorter than the value's own pace", up(quiet_ms=60), "taken for silence"), ("a pin that is taken", up(pins={"out": "72"}), "72"), ("three servos", lambda d: d["blocks"].extend([dict(b(d, "arm"), name="b", pins={}), dict(b(d, "arm"), name="c", pins={})]), "two are made so far"),
          ("to take from a servo", lambda d: d["blocks"].append({"name": "z", "block": "scale", "in": "arm", "of": {"arm_angle": {"times": 2}}}), "gives nothing on"), ("an ESP32 pin that reads no voltage", lambda d: b(d, "stick")["readings"][0].update(esp="IO17"), "IO34"), ("a misspelt key", up(stop=[1, 2]), "stop")):
    d = D(); change(d)
    try: G.make(d, check=True); ck("refused: " + name, False, "was taken")
    except G.No as e: ck("refused: " + name, word in str(e), e)
    except Exception as e: ck("refused: " + name, False, repr(e))
def made(name, change=lambda d: None): d = D(); d["name"] = name; change(d); X = G.make(d, T + "/" + name); return X[0], X[2]
def bare(d): d["blocks"] = [b(d, "stick"), {"name": "arm", "block": "servo", "in": "stick", "range": [0, 4095]}]; d["watch"] = []
def two(d): b(d, "stick")["readings"].append({"name": "stick_y", "address": 1, "function": 4, "register": 1, "signed": False, "esp": "IO35"}); b(d, "angle")["of"]["stick_y"] = {"raw": [0, 4095], "real": [-90, 90], "unit": "°", "places": 1, "as": "lift"}; d["blocks"].append({"name": "lifter", "block": "servo", "in": "angle", "of": "lift", "range": [-90, 90], "pulse_us": [600, 2400], "stops": [-60, 45]}); d["blocks"].append({"name": "chart", "block": "nmea_out", "in": "angle"})
V = [("base", lambda d: None), ("turned", up(range=[180, 0])), ("bare", bare), ("two", two), ("loose", up(quiet="loose")), ("hold", up(quiet="hold"))]; M = {n: made(n, c) for n, c in V}; d, o = M["base"]
ck("made again from its own design.json it is the same design", G.make(json.load(open(o + "/design.json")), check=True)[0]["id"] == d["id"]); w = open(o + "/WIRING.txt").read(); ck("the wiring says where the servo's supply comes from, and that the stick gets 3.3 V", "never to 3.3 V" in w and "NOT 5 V" in w and "IO27" in w)
P = [("base", ("base_top.v", "32'd1966080", "32'd1900000"), 0, "a wrong number in the sum"), ("base", ("base_top.v", "20'd16500", "20'd13500"), 0, "a stop that is missing"), ("base", ("wf_servo_v1.v", "quiet <= 1'b1", "quiet <= 1'b0"), 6, "it goes on though no value comes"), ("base", ("base_top.v", "20'd540000", "20'd500000"), 0, "pulses too close together"), ("base", ("wf_servo_v1.v", "if (hit) kept <= hw[23:0]", "if (hit && !have) kept <= hw[23:0]"), 0, "a servo that stays at the first value"), ("base", ("base_top.v", ".pwm(SERVO0)", ".pwm()"), 0, "the wire is off")]
X = [(n, None, f) for n, f in ([(n, 0) for n, _ in V] + [(n, 6) for n in ("base", "loose", "hold")] + [("base", 7)])] + [p[:3] for p in P]
with ThreadPoolExecutor(os.cpu_count()) as E: K = list(dict.fromkeys((n, c) for n, c, _ in X)); B = dict(zip(K, E.map(lambda x: Q.sim(*M[x[0]], x[1]), K))); R = list(E.map(lambda x: Q.lines(B[x[0], x[1]], S, 0, x[2]), X))
text = dict(base="servo_joystick", turned="the other way round", bare="the stick straight to the servo, no scale between", two="two servos, and a line out beside them", loose="loose when nothing comes", hold="holds when nothing comes")
for (n, _), x in zip(V, R):
    w, r = Q.judge(M[n][0], x)
    for z, q in w.servos: ck("%s: %s" % (text[n], q.say(True)), not r and q.n["right"] > 5 * S and not q.n["wrong"] and q.hi - q.lo > 800 and not q.n["safe"], (r, q.n))
q = Q.judge(M["base"][0], R[0])[0].servos[0][1]; ck("   it stops at its stops: %d and %d us" % (q.lo, q.hi), q.lo >= 600 and q.hi <= 2400 and q.lo < 625, (q.lo, q.hi)); ck("   and there is no pulse before the first value", "no pulse" in next(x for x in R[0] if "measures" in x), [x for x in R[0] if "measures" in x][:3])
for (n, _, _), x in zip(X[len(V):len(V) + 3], R[len(V):]):
    w, r = Q.judge(M[n][0], x); q = w.servos[0][1]; z = [y.split(": ", 1)[1] for y in x if "measures" in y]; still = max(len(list(g)) for k, g in __import__("itertools").groupby(z))
    ck("the line is off for 3.1 s, %s: %s" % ({"base": "to its safe place"}.get(n, n), q.say(True)), not any(y.startswith("arm") for y in r) and still >= 18 and (n == "hold" or q.n["safe"] >= 15) and q.n["right"] > 50, (r, q.n, still))
w, r = Q.judge(M["base"][0], R[len(V) + 3]); q = w.servos[0][1]; ck("a servo motor shakes the wire: " + q.say(True), not r and q.n["right"] > 5 * S and "stray" in q.say(True), (r, q.n))
for (n, c, f, t), x in zip(P, R[len(V) + 4:]): w, r = Q.judge(M[n][0], x); y = [z for z in r if z.startswith("arm")]; ck("noticed: %s: %s" % (t, (y or [""])[0]), bool(y), (r, w.servos[0][1].n))
w, r = Q.judge(M["base"][0], [x for x in R[0] if "measures" not in x]); ck("another sketch in the ESP32 is named", any("sketch of this design" in z for z in r), r)
if "--build" in sys.argv: n, (d, o) = "servo_joystick", G.make(D(), T + "/real")[::2]; r = subprocess.run(["bash", o + "/build.sh"], capture_output=True, text=True); ck("servo_joystick for the Tang: %s" % " ".join(re.findall(r"LUT4: *\d+/ *\d+ +\d+%|[\d.]+ MHz \(PASS[^)]*\)", r.stdout)), r.returncode == 0 and "made: out/" in r.stdout, r.stdout[-300:] + r.stderr[-300:])
shutil.rmtree(T, ignore_errors=True); Q.clean(); print("FRONT, SERVO", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
