#!/usr/bin/env python3
"""test_rw3_v1.py [SECONDS]: the ESP32 sketch that plays the GPS, the Tang design and the PC's monitor, all as they are, together in simulation (Verilator); then wire trouble and planted faults."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, os.path.join(B, "card")); import rw3_monitor_v1 as M
secs = sys.argv[1] if len(sys.argv) > 1 else "14"; bad = 0; TOP = "rw3_top_v1"; INO = "/esp32/rw3_fake_gps_v1/rw3_fake_gps_v1.ino"
def build(change=None):
    D = tempfile.mkdtemp(prefix="rw3_"); [shutil.copy(os.path.join(B, "rtl", f), D) for f in os.listdir(B + "/rtl")]; shutil.copy(B + "/build/%s.v" % TOP, D); shutil.copy(H + "/loop_main_v1.cpp", D); shutil.copy(H + "/stub/Arduino.h", D); shutil.copy(B + INO, D + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(D + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(D + "/" + f, "w").write(s.replace(a, b))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", TOP, "-CFLAGS", "-O2 -I" + D, "-Mdir", D + "/o"] + [D + "/" + f for f in sorted(os.listdir(D)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
    return D + "/o/V" + TOP
def run(exe, fault=0, err="0", rate="9600", t=secs):
    L = subprocess.run([exe, str(t), err, str(fault), rate], capture_output=True, text=True).stdout.splitlines(); w = M.Watch(); first = last = None
    for x in L:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E": last = M.espline(x); first = first or last
    return w, w.verdict((first, last))
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-92s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else more), flush=True)
P = ThreadPoolExecutor(os.cpu_count()); good = build(); G = P.submit(run, good, 0, "0", "9600", 3 * int(secs)); J = [(n, P.submit(run, good, *a)) for n, a in (("the sender's clock 2 % fast", (0, "-20")), ("the sender's clock 2 % slow", (0, "20")))]
w, R = G.result(); n = w.n; D = sorted(w.d); ck("%d s together: %d sentences good, %d refused, %d words, %d fixes, farthest %.0f m" % (3 * int(secs), n["good"], n["refused"], n["words"], n["fixes"], w.far), not R and n["fixes"] > 25 and n["refused"] == 4, R); print("   last byte to first word %.2f to %.2f microseconds; channels %s" % (D[0] / 27, D[-1] / 27, sorted(w.v)))
for m, j in J: w, R = j.result(); ck(m, not R and w.n["fixes"] > 5, R)
def told(name, j): w, R = j.result(); ck("noticed: " + name, bool(R), "not noticed"); print("      " + "; ".join(R)[:200])
J = [(m, P.submit(run, good, *a)) for m, a in (("the wire is off", (1,)), ("the wire is off from 8.3 to 10.6 s", (2,)), ("the signal is upside down", (3,)), ("the GPS talks at 4800 baud", (0, "0", "4800")), ("the GPS talks at 38400 baud", (0, "0", "38400")))]
for m, j in J: told(m, j)
w, R = run(good, 2); ck("wire off and on again: no wrong reading, fixes go on after it", not w.bad and w.n["fixes"] > 5, w.bad)
w, R = run(good, 4, t=3 * int(secs)); ck("disturbances on the wire: %d sentences refused, %d good, no wrong reading" % (w.n["refused"], w.n["good"]), not w.bad and w.n["refused"] > 8, w.bad)
C = "wf_gps_rx_v1.v"
for m, j in [(m, P.submit(lambda c=c: run(build(c)))) for m, c in (("a sentence with a wrong check sum is let through", (C, "else if ({rxh, hx} == cs)", "else if (1'b1)")), ("west is taken for east", (C, "lo <= west ? -pos[23:0] : pos[23:0]", "lo <= pos[23:0]")), ("minutes are taken for hundredths of a degree", (C, "8'd60 : r2[6:0]", "8'd61 : r2[6:0]")), ("positions are given without a fix", (C, "fix && h_ht, 1'b0, fix, fix}", "fix && h_ht, 1'b0, 1'b1, 1'b1}")),
                ("the words of every sentence but the first of a second are late", ("rw3_top_v1.v", "(pace == 0)", "(pace == 0) && sc[22:0] == 0")), ("the ESP32 forgets to damage sentences", ("sketch.cpp", "t % 10 == 9", "false")))]: told(m, j)
print("GPS rw3, SIMULATION %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
