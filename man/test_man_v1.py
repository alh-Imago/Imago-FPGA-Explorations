#!/usr/bin/env python3
"""test_man_v1.py: are the MAN files right, as far as that can be known here? Against the pin files of builds that have run on the boards, the sketches, the chip's own table, the MAN files of the core repository; then with bad wirings, which must be refused; then one design built for several boards."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import man_v1 as M
R = H + "/.."; CORE = next((p for p in (os.path.expanduser("~/Imago-Unicell-score"), "/home/claude/imago-unicell") if os.path.isdir(p + "/docs/man")), None); bad = 0
def ck(name, ok, more=""): global bad; bad += not ok; print("%-100s %s" % (name, "right" if ok else "WRONG " + str(more)[:300]), flush=True)
def skip(name, why): print("%-100s not looked at: %s" % (name, why))
T = M.things(); L = M.plans(); tang = T["tang-nano-20k"]; r = M.check(); ck("every file whole, every plan sound: %d boards and modules, %d plans" % (len(T), len(L)), not r, r)
lines = lambda t: sorted(x.strip() for x in t.split("\n") if x.strip() and not x.startswith(("//", "#")))
for n, k in (("rw1", "rw1"), ("rw2", "rw2"), ("rw2-rs485", "rw2"), ("rw3", "rw3"), ("rw3-gps", "rw3"), ("rw4", "rw4")):
    a = lines(M.pinfile(M.Plan(L[n], T).board(), L[n]["ports"], n)[0]); b = lines(open("%s/bridges/builds/%s/build/pins_%s_v1.cst" % (R, k, k)).read()); ck("%s: the pin file is, line for line, the one that ran on the Tang (%d lines)" % (n, len(b)), a == b, set(a) ^ set(b))
def sketch(k): f = "%s/bridges/builds/%s/esp32" % (R, k); d = os.listdir(f)[0]; return dict(re.findall(r"#define PIN_(\w+) (\d+)", open("%s/%s/%s.ino" % (f, d, d)).read()))
for n, W in (("rw1", {"TX": "72", "RX": "86"}), ("rw2", {"TX": "72", "RX": "86"}), ("rw3", {"TX": "72"}), ("rw4", {"TX": "72", "RX": "86", "GPS": "71"})):
    s = sketch(n); w = {(x["from"] + x["to"]) for x in L[n]["wires"]}; ck("%s: the ESP32's sketch uses the pins of the plan" % n, all("E:IO%sT:%s" % (s[a], t) in w or "T:%sE:IO%s" % (t, s[a]) in w for a, t in W.items()), (s, w))
s = sketch("rw2"); ck("rw2 with modules: the talk line of the sketch is IO%s" % s["DE"], any(x["from"] == "E:IO" + s["DE"] and x["to"] == "N:RTS" for x in L["rw2-rs485"]["wires"]))
P = M.Plan(L["rw4"], T); ck("rw4: the places are those Alan counted to on the board: ESP32 7, 9, 8 and 19, Tang 3, 4, 8 and 6", [(a[2]["n"], b[2]["n"]) for _, a, b in P.W] == [(7, 3), (9, 4), (8, 8), (19, 6)], [(a[2]["n"], b[2]["n"]) for _, a, b in P.W])
g = subprocess.run([sys.executable, H + "/gen/gen_man_v1.py", "--check"], capture_output=True, text=True)
if "ModuleNotFoundError" in g.stderr: skip("the files are as the generator writes them, the Tang's chip facts read from the chip's table", "needs: pip install apycula msgpack")
else: ck("the files are as the generator writes them, the Tang's chip facts read from the table of its chip", g.returncode == 0, g.stdout + g.stderr)
e = T["esp32-38pin-cp2102"]; x = T["esp32-sunfounder-extension"]; same = [(a[1]["pin"]) for q in x["rows"] for a in [(q, p) for p in q["pins"]] if a[1]["pin"].startswith("IO") and M.places(e, a[1]["pin"])[0][1]["kind"] != a[1]["kind"]]; ck("ESP32: board and extension board say the same of what each pin can do", not same, same); ck("ESP32: every file says which variant it is for", all("variant" in d for d in T.values() if d.get("family", "").startswith("esp32")))
if CORE:
    m = json.load(open(CORE + "/docs/man/tang-nano-20k.man.json")); c = tang["chip"]; g = lambda n: M.role(tang, n)["pin"]; ck("Tang against the core MAN: sizes, clock, serial, lights", (c["logic"], c["registers"], c["block_ram"], int(g("clock")), int(g("uart_tx")), int(g("uart_rx")), [int(g("led%d" % i)) for i in range(6)]) == (m["device"]["logic"]["lut4_total"], m["device"]["logic"]["ff_total"], m["device"]["bram"]["blocks"], m["board"]["clock"]["CLK_27M"]["pin"], m["board"]["uart"]["tx"]["pin"], m["board"]["uart"]["rx"]["pin"], [m["board"]["leds"]["LED%d_N" % i] for i in range(6)]))
    k = T["kintex7-ypcb00338"]; m = json.load(open(CORE + "/docs/man/kintex7-ypcb00338.man.json")); ck("Kintex card against the core MAN: logic, clock, lights", (k["chip"]["logic"], M.role(k, "clock")["pin"], M.role(k, "clock")["hz"], [M.role(k, "led%d" % i)["pin"] for i in range(3)]) == (m["device"]["logic"]["lut6_total"], m["board"]["clock"]["CLK"]["pin"], m["board"]["clock"]["CLK"]["freq_hz"], [m["board"]["leds"]["LED%d" % i]["pin"] for i in range(3)]))
    x = M.pinfile(k, [["SYS_CLK", "clock"]] + [["led[%d]" % i, "led%d" % i] for i in range(3)], "")[0]; n = lambda t: sorted(re.sub(r"[{}]", "", y) for y in lines(t)); f = CORE + "/s-core/wirefab/k7/wfk7_v1.xdc"; ck("Kintex card: the pin file is, line for line, the one all wirefab builds on the card use", os.path.exists(f) and n(x) == n(open(f).read()), set(n(x)) ^ set(n(open(f).read())) if os.path.exists(f) else "not found")
    a = T["arria10-mustang-f100"]; m = json.load(open(CORE + "/docs/man/mustang-f100-a10.man.json")); ck("Arria card against the core MAN: logic, clock", (a["chip"]["logic"], M.role(a, "clock")["pin"], M.role(a, "clock")["hz"]) == (m["device"]["alm_total"], m["board"]["clock"]["CLK_100M"]["pin"], m["board"]["clock"]["CLK_100M"]["freq_hz"]))
else: skip("the MAN files of the core repository", "not on this machine")
q = [p for x in T["qmtech-xc7k325t"]["rows"] for p in x["pins"]]; ck("QMTECH: 42 signals and 50 places on JP5", sum(p["kind"] == "io" for p in q) == 42 and sorted(p["n"] for p in q) == list(range(1, 51)))
# wirings that would do harm or can not work
def refused(name, base, change):
    p = copy.deepcopy(L[base]); change(p); b = M.Plan(p, T).bad; ck("refused: %s" % name, bool(b), "NOT REFUSED"); print("      " + "; ".join(b)[:190])
def wire(i, end, to):
    def f(p): p["wires"][i][end] = to
    return f
def add(a, b): return lambda p: p["wires"].append(dict(id="new", **{"from": a, "to": b}))
refused("the ESP32's 5 V to a signal pin of the Tang", "rw4", wire(0, "from", "E:5V")); refused("a signal to the Tang's 3.3 V pin (one place beside 72)", "rw4", wire(1, "to", "T:3V3")); refused("ground to the 3.3 V pin", "rw4", wire(3, "to", "T:3V3")); refused("no ground between the boards", "rw4", lambda p: p["wires"].pop(3)); refused("two wires into one pin", "rw4", wire(0, "to", "T:72"))
refused("a pin of the ESP32 that its own memory uses (IO6)", "rw4", wire(0, "from", "E:IO6")); refused("a pin that can only listen is to talk (IO34)", "rw4", wire(0, "from", "E:IO34")); refused("the module's output to the Tang's output side: TX-O and RX-I changed over", "rw2-rs485", lambda p: (wire(1, "from", "M:RX-I")(p), wire(4, "to", "M:TX-O")(p))); refused("5 V to a module that is to get 3.3 V", "rw2-rs485", wire(2, "from", "T:5V")); refused("a module without power", "rw3-gps", lambda p: p["wires"].pop(1)); refused("a wire to a pin where the design has nothing", "rw4", wire(0, "to", "T:76")); refused("a pin that is not there", "rw4", wire(0, "to", "T:99")); refused("two ports of the design on one pin", "rw4", lambda p: p["ports"].append(["MORE", "T:72", "in"]))
refused("two boards' supplies joined", "rw4", add("E:3V3", "T:3V3"))
def v18(p): p["boards"]["T"] = "low"
low = copy.deepcopy(tang); low["id"] = "low"; low["io"] = dict(volts=1.8, stands=1.8, trust="made up"); p = copy.deepcopy(L["rw4"]); v18(p); b = M.Plan(p, {**T, "low": low}).bad; ck("refused: 3.3 V signals into a board that stands 1.8 V", bool(b)); print("      " + "; ".join(b)[:190])
ck("refused: rw4 for the Kintex card, which has no pins", bool(M.pinfile(T["kintex7-ypcb00338"], L["rw4"]["ports"], "")[1]))
# one design, several boards
D = tempfile.mkdtemp(prefix="man_")
def yosys(c): return subprocess.run(["yosys", "-q", "-p", c], capture_output=True, text=True, cwd=D)
if shutil.which("yosys") and shutil.which("iverilog"):
    shutil.copy(H + "/demo/blink_v1.v", D)
    for i, syn in (("tang-nano-20k", "synth_gowin -json x.json"), ("kintex7-ypcb00338", "synth_xilinx -family xc7"), ("arria10-mustang-f100", "synth"), ("qmtech-xc7k325t", "synth_xilinx -family xc7"), ("icebreaker", "synth_ice40 -json x.json")):
        d = T[i]; open(D + "/board.vh", "w").write(M.header(d)); y = yosys("read_verilog blink_v1.v; hierarchy -check -top blink_v1; " + syn); hz = M.role(d, "clock")["hz"]; on = M.role(d, "led0")["lit"] == "high"
        open(D + "/t.v", "w").write("module t; reg c = 0; wire [1:0] l; blink_v1 b (c, l); integer k; initial begin #1; if (l !== %s) $display(\"BAD\"); b.t = %d; #1 c = 1; #1 c = 0; #1; if (l[0] !== %s) $display(\"BAD\"); $finish; end endmodule" % ("2'b00" if on else "2'b11", hz - 1, "1'b1" if on else "1'b0"))
        v = subprocess.run("iverilog -g2012 -o a t.v blink_v1.v && ./a", shell=True, capture_output=True, text=True, cwd=D); t, b = M.pinfile(d, L["blink"]["ports"], "blink"); ck("one design for %-55s %3d MHz, LED on = %d" % (d["name"] + ":", hz // 1000000, on), y.returncode == 0 and not b and v.returncode == 0 and "BAD" not in v.stdout, y.stderr + v.stdout + v.stderr)
        if i == "tang-nano-20k":
            open(D + "/x.cst", "w").write(t); pn = next((p for p in ("nextpnr-himbaechel", "nextpnr-himbaechel-gowin", "yowasp-nextpnr-himbaechel-gowin") if shutil.which(p)), None)
            if pn: z = subprocess.run([pn, "--device", d["tools"]["device"], "--vopt", "family=GW2A-18C", "--vopt", "cst=x.cst", "--json", "x.json", "--write", "y.json", "--freq", "%d" % (hz // 1000000)], capture_output=True, text=True, cwd=D); ck("   and placed and routed for the Tang with that pin file", z.returncode == 0 and "PASS at 27" in z.stderr, z.stderr[-300:])
            else: skip("   placed and routed for the Tang", "no nextpnr")
else: skip("one design for several boards", "no yosys or iverilog")
shutil.rmtree(D, ignore_errors=True); print("MAN FILES %s" % ("NOT RIGHT" if bad else "PASS")); sys.exit(bad != 0)
