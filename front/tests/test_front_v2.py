#!/usr/bin/env python3
"""test_front_v2.py [SECONDS] [--build]: gen_lines_v2.py: what it refuses; its folders in simulation (Verilator), the design with the ESP32 sketch that comes with it and watch_v2.py, all as they are; the two judges of build rw4 on the design made from rw4's description; trouble on the lines; planted faults. --build: also places them for the Tang (needs the open tools)."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); F = H + "/.."; RW4 = F + "/../bridges/builds/rw4"; sys.path[:0] = [F, RW4 + "/card"]; import gen_lines_v2 as G, watch_v2 as W, rw4_monitor_v1 as M
A = [x for x in sys.argv[1:] if x != "--build"]; S = int(A[0]) if A else 14; bad = 0; D = lambda n: json.load(open(F + "/designs/%s.json" % n)); T = tempfile.mkdtemp(prefix="front_")
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-108s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else more), flush=True)
def sim(d, out, change=None, ino=None):
    """builds the simulation of a made folder; ino: another sketch than its own"""
    o = tempfile.mkdtemp(prefix="s_", dir=T); n = d["name"]; [shutil.copy(out + "/rtl/" + f, o) for f in os.listdir(out + "/rtl")]; shutil.copy(out + "/%s_top.v" % n, o); shutil.copy(H + "/lines_main_v2.cpp", o); shutil.copy(H + "/stub/Arduino.h", o); shutil.copy(ino or out + "/esp32/%s_player/%s_player.ino" % (n, n), o + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(o + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(o + "/" + f, "w").write(s.replace(a, b))
    L = d["lines"]; w = ["0,0,0", "0,0,0"]
    for i, l in enumerate(L): w[i] = "%d,%s,%s" % (l["baud"], G.PLAY[i]["rx"][2:], G.PLAY[i]["tx"][2:]) if l["protocol"] == "modbus" else "%d,-1,4" % l["baud"]
    asks = lambda i: i < len(L) and L[i]["protocol"] == "modbus"; top = "V%s_top" % n
    hz = G.man_v1.role(G.man_v1.card(d["board"]), "clock")["hz"]; open(o + "/bufg.v", "w").write("module BUFG (input wire I, output wire O); assign O = I; endmodule\n") if "BUFG" in open(out + "/%s_top.v" % n).read() else None; df = ["HZ %d" % hz, "USBCPB ((double)HZ / %d)" % d["report_baud"], "TOP " + top, 'TOPH "%s.h"' % top, "WANT0 " + w[0], "WANT1 " + w[1], "SET1(b) " + ("(d->LINE1_IN = (b))" if len(L) > 1 else "(void)(b)")] + ["OUT%d %s" % (i, "d->LINE%d_OUT" % i if asks(i) else "1") for i in (0, 1)]; open(o + "/conf.h", "w").write("".join("#define %s\n" % x for x in df))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", n + "_top", "-CFLAGS", "-O2 -I" + o, "-Mdir", o + "/o"] + [o + "/" + f for f in sorted(os.listdir(o)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-2500:], r.stderr[-1500:]); sys.exit(1)
    return o + "/o/" + top
def lines(exe, t=S, err=0, fault=0): return subprocess.run([exe, str(t), str(err), str(fault)], capture_output=True, text=True).stdout.splitlines()
def judge(d, X):
    w = W.Watch(d)
    for x in X:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E": w.esp32(x[2:])
        else: w.odd.append(x)
    return w, w.verdict()
def say(w): return "; ".join("%s %d good, %d refused%s" % (l["name"], j.n["good"], j.n["refused"], ", %d silent" % j.n["none"] if "none" in j.n else ", %d fixes" % j.n["fixes"]) for l, j in zip(w.D["lines"], w.J))
def ofline(R, d, i): return [x for x in R if x.startswith(d["lines"][i]["name"] + ": ")]
# ---- what is refused, and that it says why
def no(name, change, word, base="two_lines"):
    d = D(base); change(d)
    try: G.make(d, check=True); ck("refused: " + name, False, "was taken")
    except G.No as e: ck("refused: " + name, word in str(e), str(e)); 
    except Exception as e: ck("refused: " + name, False, repr(e))
m = lambda d: d["lines"][0]; r0 = lambda d: d["lines"][0]["readings"][0]
for x in (("a board without pins", lambda d: d.update(board="kintex7-ypcb00338"), "no pins"), ("a board that is not there", lambda d: d.update(board="tangoo"), "not there"), ("a card whose signals are not at 3.3 V", lambda d: d.update(board="lattice-versa-ecp5"), "clock"), ("a card without a serial line", lambda d: d.update(board="sitlinv-a-e115fb"), ""), ("three lines", lambda d: d["lines"].append(copy.deepcopy(d["lines"][1])), "one or two"), ("two GPS", lambda d: d["lines"].__setitem__(0, {"protocol": "gps", "name": "g2"}), "two GPS"),
          ("a protocol that is not made", lambda d: m(d).update(protocol="can"), "not made"), ("unit 17", lambda d: r0(d).update(address=17), "1 to 16"), ("no address", lambda d: r0(d).pop("address"), "address"), ("function 6", lambda d: r0(d).update(function=6), "input registers"), ("true as a register", lambda d: r0(d).update(register=True), "65535"), ("two readings of one name", lambda d: r0(d).update(name="unit_2"), "more than once"),
          ("a reading twice", lambda d: r0(d).update(address=2), "same reading"), ("a misspelt key", lambda d: r0(d).update(registre=1), "registre"), ("a name that is no name", lambda d: r0(d).update(name="Druck; rm"), "small letters"), ("asked too often", lambda d: m(d).update(every_ms=60), "every_ms has to be"), ("no time for the answer", lambda d: m(d).update(late_ms=5), "too short"), ("300 baud", lambda d: m(d).update(baud=300), "can not be done"),
          ("a pin that does not exist", lambda d: m(d)["pins"].update({"in": "99"}), "99"), ("one pin twice", lambda d: m(d)["pins"].update({"in": "71"}), "71"), ("a supply pin", lambda d: m(d)["pins"].update({"in": "3V3"}), "3V3"), ("17 readings", lambda d: m(d).update(readings=[dict(address=1, register=i) for i in range(17)]), "16 is the most"), ("one channel twice", lambda d: [g.update(channel=3) for g in m(d)["readings"][:2]], "channel 3"), ("no lines", lambda d: d.update(lines=[]), "one or two"),
          ("two lines of text in 'what'", lambda d: d.update(what="a\nendmodule"), "one line"), ("two registers, unsigned", lambda d: r0(d).update(signed=False), "unsigned")): no(*x)
# ---- made
designs = {}
def mk(d, tag=""): q = G.make(d, T + "/" + d["name"] + tag); designs[d["name"] + tag] = q[0]; return q[0], q[2]
two, two_o = mk(D("two_lines")); tail = lambda f: sorted(re.sub(r'"[^"]*"', '""', x) for x in open(f).read().splitlines() if x[:2] == "IO")
ck("the pin file made from rw4's description is rw4's, but for the names and the way the lights are written", tail(two_o + "/two_lines.cst") == tail(RW4 + "/build/pins_rw4_v1.cst"))
again = G.make(D("two_lines"), two_o)[0]; ck("made twice, the same design; another name for a reading asks for no new build of the inside", again["id"] == two["id"] and all(os.path.exists(two_o + "/" + f) for f in ("build.sh", "run.sh", "WIRING.txt", "watch_v2.py", "load.sh")))
x = T + "/foreign"; os.makedirs(x); open(x + "/letter.txt", "w").write("mine")
try: G.make(D("two_lines"), x); ck("a folder it did not make is not touched", False)
except G.No: ck("a folder it did not make is not touched", os.listdir(x) == ["letter.txt"])
P = ThreadPoolExecutor(os.cpu_count()); e2 = sim(two, two_o)
gps = dict(name="only_gps", board="tang-nano-20k", lines=[dict(protocol="gps")]); one = dict(name="one_meter", board="tang-nano-20k", lines=[dict(protocol="modbus", baud=115200, every_ms=60, late_ms=30, through="straight", readings=[dict(address=11, register=65535)])])
slow = dict(name="slow_and_gps", board="tang-nano-20k", lines=[dict(protocol="gps", baud=38400), dict(protocol="modbus", baud=2400, readings=[dict(address=a, function=3 + a % 2, register=1000 * a, registers=1 + a % 2, name="r%d" % a) for a in range(1, 14)])])
fast = dict(name="fifty", board="qmtech-ep4ce15-starter-kit", lines=[dict(protocol="modbus", baud=9600, readings=[dict(name="a", address=1, register=3), dict(name="b", address=1, register=4, registers=2)]), dict(protocol="gps")]); slowc = dict(name="twelve", board="icebreaker", lines=[dict(protocol="modbus", baud=115200, every_ms=60, late_ms=30, readings=[dict(name="a", address=3, register=0)])]); hund = dict(name="hundred", board="digilent-arty", lines=[dict(protocol="modbus", baud=38400, readings=[dict(name="a", address=2, register=9)])])
elsewhere = [(lambda q: (q[0], sim(*q), q[1]))(mk(d)) for d in (fast, slowc, hund, dict(D("two_lines"), name="ice_two", board="icebreaker", lines=[{k: v for k, v in l.items() if k != "pins"} for l in D("two_lines")["lines"]]))]
allof = [(two, e2, two_o)] + [(lambda q: (q[0], sim(*q), q[1]))(mk(d)) for d in (D("boiler_room"), D("two_modbus"), gps, one, slow)]
J = [(d, P.submit(lines, e, 2 * S if d is two else S)) for d, e, o in allof] + [(d, P.submit(lines, e, 7)) for d, e, o in elsewhere]
for d, j in J: w, R = judge(d, j.result()); ck("%s: %s" % (d["name"], say(w)), not R and all(x.n["good"] > 3 for x in w.J), R); print("   " + w.now()[:170]); (d is two) and globals().update(X2=j.result())
# ---- rw4's own judges and rw4's own sketch
TR = {"B0": "B", "B1": "G", "T0": "T", "X0": "X", "X1": "Y", "N0": "N", "D0": "D"}
def rw4(X):
    w = M.Watch(); e = [None] * 4
    for x in X:
        if x[0] == "E":
            q = M.MB.espline(x.replace("line 0: ", "")); q and (e.__setitem__(0, e[0] or q), e.__setitem__(1, q)); q = M.GP.espline(x); q and (e.__setitem__(2, e[2] or q), e.__setitem__(3, q)); continue
        x = x[2:]; k = x[:2]
        if x[0] == "W": w.line(x)
        elif k == "N0": w.line("N%X" % (int(x[2:], 16) + 1))                         # rw4 says the unit, the generated design the reading
        elif k in TR: w.line(TR[k] + x[2:])
        elif k == "C0": c0 = x[2:14]
        elif k == "C1": c1 = x[2:]
        elif x[0] == "S": w.line("C" + c0 + x[5:9]); w.line("E" + c1[:8] + x[1:5] + c1[12:])
    return w, w.verdict((e[0], e[1]), (e[2], e[3]))
w, R = rw4(X2); ck("the judges of rw4 say the same of it: %d good, %d fixes" % (w.m.n["good"], w.g.n["fixes"]), not R and w.m.n["good"] == judge(two, X2)[0].J[0].n["good"], R)
old = sim(two, two_o, ino=RW4 + "/esp32/rw4_units_and_gps_v1/rw4_units_and_gps_v1.ino")
Y = [P.submit(lines, old)] + [P.submit(lines, e2, S, e) for e in (-20, 20)] + [P.submit(lines, e2, max(S, 13) if f == 6 else S, 0, f) for f in (1, 2, 3, 4, 5, 6)]; Y = [judge(two, y.result()) for y in Y]
ck("with the sketch of rw4 as it was, still in the ESP32: %s" % say(Y[0][0]), not Y[0][1] and Y[0][0].J[0].n["good"] > 7 * S, Y[0][1])
for i, t in ((1, "fast"), (2, "slow")): ck("the ESP32's clock 2 %% %s" % t, not Y[i][1], Y[i][1])
def told(name, wr): w, R = wr; ck("noticed: " + name, bool(R), "not noticed"); print("      " + "; ".join(R)[:210])
told("the wire into line 0 is off", Y[3]); ck("   the GPS does not care", not ofline(Y[3][1], two, 1), Y[3][1]); told("the GPS wire is off", Y[4]); ck("   Modbus does not care", not ofline(Y[4][1], two, 0), Y[4][1]); told("the two wires are changed over", Y[5])
for i, a in ((6, 0), (7, 1)): w, R = Y[i]; ck("disturbances on line %d: %s; no wrong reading, the other line does not care" % (a, say(w)), not w.odd and not any(j.bad for j in w.J) and not ofline(R, two, 1 - a), R)
w, R = Y[8]; told("line 0 off for 3 s", Y[8]); ck("   it goes on by itself: %s" % say(w), not w.J[0].bad and w.J[0].n["good"] > 5 * S, R)
w = judge(two, [x for x in X2])[0]; w.J[0].val[1] = (5, w.J[0].val[1][1] - 60); ck("a reading that has not come for a minute is shown as old", "unit_2 5 (OLD: 60 s)" in w.now() and "unit_1" in w.now() and w.now().count("OLD") == 1, w.now())
wrong = judge(dict(two, id="00000000"), X2)[1]; ck("another design in the board is noticed", len(wrong) == 1 and "another design" in wrong[0], wrong)
ck("a folder's own design.json, made again, is the same design", G.make(json.load(open(two_o + "/design.json")), check=True)[0]["id"] == two["id"])
import pty, tty, threading, time                                                     # the watching program itself, on a serial port that a program plays
a, b = pty.openpty(); tty.setraw(a); tty.setraw(b); feed = [x[2:] + "\n" for x in X2 if x[0] == "T"]; stop = []
def play():
    for x in feed * 9:
        if stop: return
        os.write(a, x.encode()); time.sleep(0.0004)
threading.Thread(target=play, daemon=True).start(); r = subprocess.run([sys.executable, two_o + "/watch_v2.py", "test", "4", "--port", os.ttyname(b), "--esp", "/dev/nothing"], capture_output=True, text=True); stop.append(1)
ck("watch_v2.py on a port: it hears %s" % (re.search(r"\d+ good answers", r.stdout) or ["nothing"])[0], "meters: asked" in r.stdout and "going on without it" in r.stdout and os.path.exists(two_o + "/result.txt") and re.search(r"two_lines (PASS|FAIL)", r.stdout) and "the board says" not in r.stdout, r.stdout[-600:] + r.stderr[-600:])
stop.clear(); threading.Thread(target=play, daemon=True).start(); u = subprocess.Popen([sys.executable, two_o + "/use_v1.py", "--no-browser", "--port", "8477", "--serial", os.ttyname(b)], stdout=subprocess.PIPE, text=True); u.stdout.readline(); import http.client
def values(): c = http.client.HTTPConnection("127.0.0.1", 8477, timeout=9); c.request("GET", "/values"); return json.loads(c.getresponse().read())
for _ in range(40):
    v = values()
    if v and all(x["ok"] or "hidden" in x["why"] for x in v.values()): break
    time.sleep(0.2)
stop.append(1); u.terminate(); u.wait(9); ck("page 2 (use_v1.py) on the same port: %s" % ", ".join("%s %s" % (n, x["text"]) for n, x in v.items() if x["ok"]), len([1 for x in v.values() if x["ok"]]) == 10, v)
# ---- planted faults
three, three_o = [(d, o) for d, e, o in allof if d["name"] == "two_modbus"][0]; boil, boil_o = [(d, o) for d, e, o in allof if d["name"] == "boiler_room"][0]; Q = "wf_modbus_poll_v1.v"
C = [("the channel of the unit instead of the reading's", boil, boil_o, (Q, "{CHAN[4*who +: 4], mw[27:0]}", "mw")), ("the wrong register is asked", boil, boil_o, (Q, "FIRST[16*who +: 16]", "FIRST[15:0]")), ("any unit's answer is taken", boil, boil_o, (Q, "wire [2:0] te = (ti == unit[3:0] - 4'd1) ?", "wire [2:0] te = 0 ?")),
     ("a word of the second line is lost when the first has one", two, two_o, ("wf_two_in_v1.v", "assign b_r = !full && !a_v && b_v", "assign b_r = b_v && (full || a_v || rp[2:0] == 3'd5)")), ("the second line's words are never taken", three, three_o, ("two_modbus_top.v", ".b_v(wv[1])", ".b_v(1'b0)")), ("the silence is still counted in 16 bits (9600 baud)", boil, boil_o, ("boiler_room_top.v", ".GAP(24'd98438)", ".GAP(24'd32902 >> 3)")),
     ("the last reading is never asked", three, three_o, ("two_modbus_top.v", ".N(3)", ".N(2)"))]
for (t, d, o, c), j in [(c, P.submit(lambda c=c: judge(c[1], lines(sim(c[1], c[2], c[3]))))) for c in C]: told(t, j.result())
if "--build" in sys.argv:
    for d, e, o in allof:
        r = subprocess.run(["bash", o + "/build.sh"], capture_output=True, text=True); n = re.search(r"LUT4:\s*(\d+)", r.stdout); f = re.search(r"([\d.]+) MHz \(PASS", r.stdout); est = int(G.make(D(d["name"]) if os.path.exists(F + "/designs/%s.json" % d["name"]) else {k: v for k, v in d.items() if k not in ("id", "report_baud", "usb", "card")}, check=True)[1].split()[0].replace(",", ""))
        ck("placed for the Tang: %s: %s logic cells (estimate %d, %+.0f %%), %s MHz" % (d["name"], n and n[1], est, 100 * est / int(n[1]) - 100 if n else 0, f and f[1]), "made: out/" in r.stdout and n and abs(est / int(n[1]) - 1) < .15, r.stdout[-400:] + r.stderr[-300:])
shutil.rmtree(T); print("FRONT, GENERATOR %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
