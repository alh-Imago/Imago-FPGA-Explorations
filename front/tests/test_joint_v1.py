#!/usr/bin/env python3
"""test_joint_v1.py [SECONDS] [--build]: the block "joint", a servo whose real place comes back: what is refused; blocks/servo_feedback.json in simulation with its ESP32 sketch and a servo that turns its potentiometer (lines_main_v4.cpp); the arm held fast, the potentiometer off, the line off; planted faults; its page. --build: placed for the Tang."""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); F = H + "/.."; sys.path[:0] = [H, F, F + "/../bridges/builds/rw4/card"]; import gen_lines_v2 as G, bench_v1 as Q, pagecheck_v1 as C, use_v1 as U2
A = [x for x in sys.argv[1:] if x != "--build"]; S = int(A[0]) if A else 15; bad = 0; T = tempfile.mkdtemp(prefix="jnt_"); D = lambda: json.load(open(F + "/blocks/servo_feedback.json")); b = lambda d, n: next(x for x in d["blocks"] if x["name"] == n)
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-150s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else str(more)[:900]), flush=True)
up = lambda **k: lambda d: b(d, "arm").update(k)
for name, change, word in (("no place that comes back", lambda d: b(d, "arm").pop("sees"), "where the arm really is"), ("the same value for both", up(sees="wanted"), "where the arm really is"), ("the two in different units", lambda d: b(d, "angle")["of"]["pot_x"].update(unit="bar"), "same unit"), ("a speed that is none", up(per_s=0), "per_s"), ("nearly nothing as tolerance", up(within=0.1), "within"), ("another word for what to do", up(then="stop"), "then:"), ("a misspelt key", up(speed=3), "speed")):
    d = D(); change(d)
    try: G.make(d, check=True); ck("refused: " + name, False, "was taken")
    except G.No as e: ck("refused: " + name, word in str(e), e)
    except Exception as e: ck("refused: " + name, False, repr(e))
def made(name, change=lambda d: None): d = D(); d["name"] = name; change(d); X = G.make(d, T + "/" + name); return X[0], X[2]
def turned(d): b(d, "arm").update(range=[180, 0]); b(d, "angle")["of"]["pot_x"].update(real=[180, 0]); b(d, "angle")["of"]["stick_x"].update(real=[180, 0])
M = {n: made(n, c) for n, c in (("base", lambda d: None), ("tell", up(then="tell")), ("turned", turned))}; d, o = M["base"]
ck("made again from its own design.json it is the same design", G.make(json.load(open(o + "/design.json")), check=True)[0]["id"] == d["id"])
N = U2.Design(o).names(); r = C.look(o + "/pages", "arm.html", N); ck("its page is there, and asks only for what the design has: " + ", ".join(r["uses"]), not r["bad"] and len(r["uses"]) == 3, r); open(o + "/pages/arm.html", "w").write("mine"); G.make(json.load(open(o + "/design.json")), o); ck("a page that was changed is not overwritten", open(o + "/pages/arm.html").read() == "mine")
n = {0: "all well", 8: "the arm held fast for 6 s", 9: "the potentiometer's wire off, reads 0", 10: "nobody turns the potentiometer", 6: "the whole line off for 3.1 s", 7: "a motor shakes the wire"}
X = [("base", None, f) for f in n] + [("tell", None, f) for f in (0, 8)] + [("turned", None, f) for f in (0, 8)]
P = [(("base_top.v", ".STEP(20'd270)", ".STEP(20'd700)"), 0, "it goes too fast"), (("base_top.v", ".AFTER(32'd54000000)", ".AFTER(32'd4000000000)"), 8, "an alarm that never comes"), (("base_top.v", ".LOOSE(1'b1)", ".LOOSE(1'b0)"), 8, "it does not let go"), (("base_top.v", ".K2(32'd1966080)", ".K2(32'd1000000)"), 0, "the place worked out wrongly in the card"), (("wf_servo_v2.v", "(blind ? target : here)", "(target)"), 0, "it jumps to the place at the start"), (("base_top.v", ".HI(20'd64500)", ".HI(20'd50000)"), 0, "a stop in the wrong place"), (("wf_servo_v2.v", "if (cs == QUIET) qs <= 1'b1;", "if (0) qs <= 1'b1;"), 6, "a place that is old is taken for new")]
with ThreadPoolExecutor(os.cpu_count()) as E: K = list(dict.fromkeys([(a, c) for a, c, _ in X] + [("base", c) for c, _, _ in P])); B = dict(zip(K, E.map(lambda x: Q.sim(*M[x[0]], x[1]), K))); R = list(E.map(lambda x: Q.lines(B[x[0], x[1]], S, 0, x[2]), X + [("base", c, f) for c, f, _ in P]))
want = {0: (0, 0), 7: (0, 0), 8: (1, 0), 9: (1, 0), 10: (None, 0), 6: (None, 1)}
for (m, _, f), x in zip(X, R):
    w, r = Q.judge(M[m][0], x); q = w.servos[0][1]; r = [z for z in r if z.startswith("arm")]; a, z = want[f]; loose = q.n["loose"] > 10
    ck("%s%s: %s" % (n[f], {"base": "", "tell": ", it only tells", "turned": ", the other way round"}[m], q.say(True)), not r and q.n["right"] > 3 * S and (a is None or q.alarms[1] == a) and q.alarms[2] == z and (loose == (f in (8, 9, 10, 6) and m != "tell")) and (f != 10 or q.alarms[1] >= 1), (r, q.n, q.alarms))
for (c, f, t), x in zip(P, R[len(X):]): w, r = Q.judge(M["base"][0], x); y = [z for z in r if z.startswith("arm")]; ck("noticed: %s: %s" % (t, (y or [""])[0]), bool(y), (r, w.servos[0][1].n))
if "--build" in sys.argv: d, _, o = G.make(D(), T + "/real"); r = subprocess.run(["bash", o + "/build.sh"], capture_output=True, text=True); ck("servo_feedback for the Tang: %s" % " ".join(re.findall(r"LUT4: *\d+/ *\d+ +\d+%|[\d.]+ MHz \(PASS[^)]*\)", r.stdout)), r.returncode == 0 and "made: out/" in r.stdout, r.stdout[-300:] + r.stderr[-300:])
shutil.rmtree(T, ignore_errors=True); Q.clean(); print("FRONT, JOINT", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
