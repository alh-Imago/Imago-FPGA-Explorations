"""bench_v1.py: for the tests: a made folder and its ESP32 sketch in simulation on plain wires (lines_main_v2.cpp), and what watch_v2.py says of it. Taken out of test_blocks_v1.py."""
import os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); import gen_lines_v2 as G, watch_v2 as W; T = tempfile.mkdtemp(prefix="bench_")
def clean(): shutil.rmtree(T, ignore_errors=True)
def sim(d, out, change=None, ino=None):
    """builds the simulation of a made folder; ino: another sketch than its own"""
    o = tempfile.mkdtemp(prefix="s_", dir=T); n = d["name"]; [shutil.copy(out + "/rtl/" + f, o) for f in os.listdir(out + "/rtl")]; shutil.copy(out + "/%s_top.v" % n, o); v3 = bool(G.servos(d) or G.sensed(d)); shutil.copy(H + "/lines_main_v%d.cpp" % (4 if any(b["block"] == "joint" for b in G.servos(d)) else 3 if v3 else 2), o); shutil.copy(H + "/stub/Arduino.h", o); shutil.copy(ino or out + "/esp32/%s_player/%s_player.ino" % (n, n), o + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(o + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(o + "/" + f, "w").write(s.replace(a, b))
    L = d["lines"]; w = ["0,0,0", "0,0,0"]
    for i, l in enumerate(L): w[i] = "%d,%s,%s" % (l["baud"], G.PLAY[i]["rx"][2:], G.PLAY[i]["tx"][2:]) if l["protocol"] == "modbus" else "%d,-1,4" % l["baud"]
    if G.listens(d): w[1 if L[0]["protocol"] == "modbus" else 0] = "%d,23,%s" % (G.outs(d)[0]["baud"], "4" if any(l["protocol"] == "gps" for l in L) else "-1")      # the ESP32 hears the line out on the other side of the port that plays the GPS
    hear = (1 if L[0]["protocol"] == "modbus" else 0) if G.listens(d) else None
    asks = lambda i: i < len(L) and L[i]["protocol"] == "modbus"; top = "V%s_top" % n
    hz = G.man_v1.role(G.man_v1.card(d["board"]), "clock")["hz"]; open(o + "/bufg.v", "w").write("module BUFG (input wire I, output wire O); assign O = I; endmodule\n") if "BUFG" in open(out + "/%s_top.v" % n).read() else None; df = ["HZ %d" % hz, "USBCPB ((double)HZ / %d)" % d["report_baud"], "TOP " + top, 'TOPH "%s.h"' % top, "WANT0 " + w[0], "WANT1 " + w[1], "SET1(b) " + ("(d->LINE1_IN = (b))" if len(L) > 1 else "(void)(b)")] + ["OUT%d %s" % (i, "d->LINE%d_OUT" % i if asks(i) else "d->OUT0_TX" if i == hear else "1") for i in (0, 1)] + ["SERVO_%s %s" % (c, "d->SERVO%d" % i if i < len(G.servos(d)) else "0") for i, c in enumerate("AB")]; open(o + "/conf.h", "w").write("".join("#define %s\n" % x for x in df))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", n + "_top", "-CFLAGS", "-O2 -I" + o, "-Mdir", o + "/o"] + [o + "/" + f for f in sorted(os.listdir(o)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-2500:], r.stderr[-1500:]); sys.exit(1)
    return o + "/o/" + top
def lines(exe, t=14, err=0, fault=0): return subprocess.run([exe, str(t), str(err), str(fault)], capture_output=True, text=True).stdout.splitlines()
def judge(d, X):
    w = W.Watch(d)
    for x in X:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E": w.esp32(x[2:])
        else: w.odd.append(x)
    return w, w.verdict()
