#!/usr/bin/env python3
"""test_rw1_v1.py [SECONDS]: the ESP32 sketch as it is, the Tang design as it is and the PC's monitor as it is, together in simulation (Verilator); then wires cut and faults planted, which the monitor must notice."""
import os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, os.path.join(B, "card")); import rw1_monitor_v1 as M
secs = sys.argv[1] if len(sys.argv) > 1 else "12"; bad = 0
def build(change=None, sketch=None):
    D = tempfile.mkdtemp(prefix="rw1_"); [shutil.copy(os.path.join(B, "rtl", f), D) for f in os.listdir(B + "/rtl")]; shutil.copy(B + "/build/rw1_top_v1.v", D); shutil.copy(H + "/loop_main_v1.cpp", D); shutil.copy(H + "/stub/Arduino.h", D); shutil.copy(B + "/esp32/rw1_modbus_box_v1/rw1_modbus_box_v1.ino", D + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(D + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(D + "/" + f, "w").write(s.replace(a, b))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "rw1_top_v1", "-CFLAGS", "-O2 -I" + D, "-Mdir", D + "/o"] + [D + "/" + f for f in sorted(os.listdir(D)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
    return D + "/o/Vrw1_top_v1"
def run(exe, err="0", wires="3", at="0", t=secs):
    L = subprocess.run([exe, t, err, wires, at], capture_output=True, text=True).stdout.splitlines(); w = M.Watch(); first = last = None
    for x in L:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E": last = M.espline(x); first = first or last
    return w, first, last, w.verdict((first, last))
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-74s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else more), flush=True)
good = build(); w, a, b, R = run(good, t=str(3 * int(secs))); D = sorted(w.d)
ck("%s s together: %d frames in, %d refused, %d sentences out, %d back at the ESP32" % (3 * int(secs), w.n["frames"], w.n["refused"], w.n["out"], b[2]), not R and w.n["out"] > 25 * int(secs), R); print("   translation %.2f to %.2f microseconds" % (D[0] / 27, D[-1] / 27))
for e in ("20", "-20"): R = run(good, e)[3]; ck("the ESP32's clock %+d %% off" % (int(e) // 10), not R, R)
def noticed(name, R): ck("fault: %s" % name, bool(R), "not noticed"); print("      " + "; ".join(R)[:200])
noticed("the wire IO17 to 72 is not there", run(good, wires="2")[3]); noticed("the wire 86 to IO16 is not there", run(good, wires="1")[3]); noticed("the wire IO17 to 72 comes off after 6 s", run(good, wires="2", at="6")[3])
for name, c in (("a damaged frame is let through", ("wf_modbus_rx_v2.v", "if ({b, crcl} == crc)", "if (1'b1)")), ("the channel in the sentence is one too high", ("rw1_top_v1.v", ".word(f[rp[3:0]])", ".word(f[rp[3:0]] + 32'h10000000)")), ("the lowest bit of the value is lost", ("wf_modbus_rx_v2.v", "3'b010, 1'b0, cnts}", "3'b010, 1'b0, cnts[23:1], 1'b0}")),
                ("the sentence's check sum misses a character", ("wf_nmea_tx_v1.v", "(st > HEAD && st < STAR)", "(st > ID0 && st < STAR)")), ("the ESP32 forgets to damage frames", ("sketch.cpp", "n % 10 == 9", "false")), ("every 16th sentence is lost", ("rw1_top_v1.v", "if (wv && !full) wp", "if (wv && !full && n_ok[3:0] != 4'd5) wp"))): noticed(name, run(build(c))[3])
print("REAL WIRE rw1, SIMULATION %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
