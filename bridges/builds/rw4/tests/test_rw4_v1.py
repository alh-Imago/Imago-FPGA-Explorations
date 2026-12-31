#!/usr/bin/env python3
"""test_rw4_v1.py [SECONDS]: the ESP32 sketch that plays both, the Tang design and the PC's monitor, all as they are, together in simulation (Verilator); then trouble on one line, which must not touch the other, and planted faults."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, os.path.join(B, "card")); import rw4_monitor_v1 as M
secs = sys.argv[1] if len(sys.argv) > 1 else "14"; bad = 0; TOP = "rw4_top_v1"; INO = "/esp32/rw4_units_and_gps_v1/rw4_units_and_gps_v1.ino"
def build(change=None):
    D = tempfile.mkdtemp(prefix="rw4_"); [shutil.copy(os.path.join(B, "rtl", f), D) for f in os.listdir(B + "/rtl")]; shutil.copy(B + "/build/%s.v" % TOP, D); shutil.copy(H + "/both_main_v1.cpp", D); shutil.copy(H + "/stub/Arduino.h", D); shutil.copy(B + INO, D + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(D + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(D + "/" + f, "w").write(s.replace(a, b))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", TOP, "-CFLAGS", "-O2 -I" + D, "-Mdir", D + "/o"] + [D + "/" + f for f in sorted(os.listdir(D)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
    return D + "/o/V" + TOP
def run(exe, fault=0, err="0", t=secs):
    L = subprocess.run([exe, str(t), err, str(fault)], capture_output=True, text=True).stdout.splitlines(); w = M.Watch(); e = [None] * 4
    for x in L:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E":
            q = M.MB.espline(x)
            if q: e[0] = e[0] or q; e[1] = q
            q = M.GP.espline(x)
            if q: e[2] = e[2] or q; e[3] = q
        else: print(x)
    return w, w.verdict((e[0], e[1]), (e[2], e[3]))
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-100s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else more), flush=True)
P = ThreadPoolExecutor(os.cpu_count()); good = build(); S = int(secs); G = P.submit(run, good, 0, "0", 2 * S); J = [(m, P.submit(run, good, 0, e)) for m, e in (("the ESP32's clock 2 % fast", "-20"), ("the ESP32's clock 2 % slow", "20"))]
def line(w): m, g = w.m.n, w.g.n; return "Modbus %d asked, %d good, %d refused, %d silent; GPS %d good, %d refused, %d fixes" % (m["asked"], m["good"], m["refused"], m["none"], g["good"], g["refused"], g["fixes"])
w, R = G.result(); ck("%d s: %s" % (2 * S, line(w)), not R and w.m.n["good"] > 15 * S and w.g.n["fixes"] > S, R); print("   " + w.now())
for m, j in J: w, R = j.result(); ck(m, not R and w.g.n["fixes"] > 5, R)
A = [P.submit(run, good, f) for f in (1, 2, 3, 4, 5, 6)]; V = [j.result() for j in A]
def told(name, wr): w, R = wr; ck("noticed: " + name, bool(R), "not noticed"); print("      " + "; ".join(R)[:210])
told("the Modbus answer wire is off", V[0]); ck("   the GPS does not care", not [x for x in V[0][1] if x.startswith("GPS")] and V[0][0].g.n["fixes"] > 5, V[0][1])
told("the GPS wire is off", V[1]); ck("   Modbus does not care", not [x for x in V[1][1] if x.startswith("Modbus")] and V[1][0].m.n["good"] > 7 * S, V[1][1])
told("the two wires into the Tang are changed over", V[2])
for i, a, b in ((3, "GPS", "Modbus"), (4, "Modbus", "GPS")): w, R = V[i]; ck("disturbances on the %s wire: %s; no wrong reading, %s does not care" % (a, line(w), b), not (w.m.bad if a == "GPS" else w.g.bad) and not w.g.bad and not [x for x in R if x.startswith(b)] and not [x for x in w.m.bad if "do not" in x], R)
told("the Modbus answer wire is off for 3 s", V[5]); w = V[5][0]; ck("   it goes on by itself: %d good answers" % w.m.n["good"], not w.m.bad and w.m.n["good"] > 5 * S and not w.g.bad, w.m.bad)
T = "rw4_top_v1.v"; I = "wf_two_in_v1.v"
for m, j in [(m, P.submit(lambda c=c: run(build(c)))) for m, c in (("a GPS word is thrown away when a Modbus word comes at the same time or the queue is busy", (I, "assign b_r = !full && !a_v && b_v", "assign b_r = b_v && (full || a_v || rp[2:0] == 3'd5)")), ("the words of the two lines are mixed up", (I, "a_v ? a : b;", "a_v ? a : {b[31:28], a[27:24], b[23:0]};")), 
                ("the GPS listens on the Modbus wire", (T, ".rx(GPS_IN)", ".rx(LINE_IN)")), ("the GPS holds up the Modbus answers in the ESP32 (no room for a second of sentences)", ("sketch.cpp", "send(false);\n  Serial.printf", "send(false); Serial1.flush();\n  Serial.printf")))]: told(m, j.result())
print("TWO LINES rw4, SIMULATION %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
