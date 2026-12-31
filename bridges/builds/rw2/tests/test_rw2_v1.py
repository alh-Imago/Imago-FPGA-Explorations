#!/usr/bin/env python3
"""test_rw2_v1.py [SECONDS]: the ESP32 sketch as it is, two RS-485 modules (a model), the Tang design as it is and the PC's monitor as it is, together in simulation (Verilator); then wiring mistakes and planted faults, which the monitor must notice."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, os.path.join(B, "card")); import rw2_monitor_v1 as M
secs = sys.argv[1] if len(sys.argv) > 1 else "10"; bad = 0; TOP = "rw2_top_v1"; INO = "/esp32/rw2_modbus_units_v1/rw2_modbus_units_v1.ino"
def build(change=None):
    D = tempfile.mkdtemp(prefix="rw2_"); [shutil.copy(os.path.join(B, "rtl", f), D) for f in os.listdir(B + "/rtl")]; shutil.copy(B + "/build/%s.v" % TOP, D); shutil.copy(H + "/line_main_v1.cpp", D); shutil.copy(H + "/stub/Arduino.h", D); shutil.copy(B + INO, D + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(D + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(D + "/" + f, "w").write(s.replace(a, b))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", TOP, "-CFLAGS", "-O2 -I" + D, "-Mdir", D + "/o"] + [D + "/" + f for f in sorted(os.listdir(D)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
    return D + "/o/V" + TOP
def run(exe, line=1, fault=0, err="0", t=secs):
    L = subprocess.run([exe, str(t), err, str(line), str(fault)], capture_output=True, text=True).stdout.splitlines(); w = M.Watch(); first = last = None; both = 0
    for x in L:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E": last = M.espline(x); first = first or last
        elif x[0] == "Z": both = int(x[2:])
    R = w.verdict((first, last)); return w, last, both, R + (["both ends drove the line at once for %.1f ms" % (both / 27000)] if both else [])
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-86s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else more), flush=True)
P = ThreadPoolExecutor(os.cpu_count())
good = build(); LN = {0: "no modules, three wires", 1: "RS-485, idle line shows rest", 2: "RS-485, idle line shows the opposite", 3: "RS-485, idle line shows noise"}
J = [(l, P.submit(run, good, l, 0, "0", 3 * int(secs))) for l in LN]
for l, j in J:
    w, b, both, R = j.result(); n = w.n; D = sorted(w.d) or [0]; ck("%s: asked %d, good %d, refused %d, silent %d, stray bytes %d" % (LN[l], n["asked"], n["good"], n["refused"], n["none"], n["stray"]), not R and n["good"] > 23 * int(secs), R); print("   request to answer %.1f to %.1f ms" % (D[0] / 1000, D[-1] / 1000))
J = [(e, P.submit(run, good, 3, 0, e)) for e in ("20", "-20")]
for e, j in J: R = j.result()[3]; ck("noise, and the ESP32's clock %+d %% off" % (int(e) // 10), not R, R)
def noticed(name, r): R = r[3]; ck("fault: %s" % name, bool(R), "not noticed"); print("      " + "; ".join(R)[:230])
J = [(t, P.submit(run, good, 1, f)) for f, t in ((1, "the pair is off"), (2, "A and B changed over at one end"), (3, "the Tang's RTS wire is off"), (4, "the ESP32's RTS wire is off"), (5, "the wire TX-O to the Tang is off"), (6, "the Tang's module always talks"), (7, "TX-O and RX-I changed over at the Tang"), (8, "the ESP32 has no power"))]
for t, j in J: noticed(t, j.result())
V = TOP + ".v"
J = [(name, P.submit(lambda c=c, l=l: run(build(c), l))) for name, l, c in (("a damaged answer is let through", 1, ("wf_modbus_rx_v2.v", "if ({b, crcl} == crc)", "if (1'b1)")), ("an answer is taken from any unit, and unit 2 answers as unit 3", 1, ("sketch.cpp", "f[len++] = id + 1;", "f[len++] = id == 1 ? 3 : id + 1;")), ("the lowest bit of the value is lost", 1, ("wf_modbus_rx_v2.v", "3'b010, 1'b0, cnts}", "3'b010, 1'b0, cnts[23:1], 1'b0}")),
                   ("the request's check sum misses a byte", 1, ("wf_modbus_ask_v1.v", "if (k < 6) crc", "if (k < 5) crc")), ("unit 3 is never asked", 1, (V, "who <= who + 1'b1; go", "who <= (who == 2'd1) ? 2'd3 : who + 1'b1; go")), ("the Tang lets the line go one byte early", 1, ("wf_modbus_ask_v1.v", "if (k == 7) st <= LAST", "if (k == 7) begin st <= KEEP; t <= 1; end")),
                   ("the Tang does not wait before its first byte, idle line noisy", 3, ("wf_modbus_ask_v1.v", "t <= LEAD - 1", "t <= 1")), ("the ESP32 does not wait before its first byte, idle line noisy", 3, ("sketch.cpp", "delay(LEAD_MS);", "")), ("the ESP32 does not let the line go", 1, ("sketch.cpp", "delayMicroseconds(100); digitalWrite(PIN_DE, LOW);", "delayMicroseconds(100);")), ("the ESP32 answers 70 ms late", 1, ("sketch.cpp", "delay(TURN_MS);", "delay(70);")))]
for name, j in J: noticed(name, j.result())
print("RS-485 LINE rw2, SIMULATION %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
