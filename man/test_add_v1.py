#!/usr/bin/env python3
"""test_add_v1.py: a user adds a card of their own. Everything in a folder of its own, nothing in man/ is touched. Vivado and Quartus are played by small scripts that write what those would write: the real ones have to be tried."""
import io, json, os, re, stat, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); T = tempfile.mkdtemp(prefix="own_"); os.environ["IMAGO_OWN"] = T + "/own"; sys.path.insert(0, H); import add_v1 as A, chips_v1 as C, man_v1 as M, pinread_v1 as R
bad = 0; E = dict(os.environ)
def ck(ok, t, more=""): global bad; bad += not ok; print("  %-5s %s %s" % ("ok" if ok else "WRONG", t, "" if ok else str(more)[:500]), flush=True)
def cli(*a, path=None): r = subprocess.run([sys.executable, H + "/add_v1.py", *a], capture_output=True, text=True, env=dict(E, **({"PATH": path + ":" + E["PATH"]} if path else {}))); return r.returncode, r.stdout + r.stderr
def no(t, word, *a): c, o = cli(*a); ck(c == 1 and word in o and "Traceback" not in o, "refused: " + t, o)
def w(n, t, x=False): p = T + "/" + n; os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(t); x and os.chmod(p, 0o755); return p
before = subprocess.run("cat man_v1.py boards/* chips/* nets/* modules/* | sha256sum", shell=True, cwd=H, capture_output=True, text=True).stdout
print("the chip, from the open tools"); t = open(H + "/gen/sources/xc7k325tffg676-1.pins.csv").read()
def get(p):
    if p == "kintex7/xc7k325tffg676-2/package_pins.csv": return t
    raise KeyError(p)
id = A.from_xray("xc7k325tffg676-2", get); ck(id == "xc7k325tffg676-2" and len(C.load("chips")[id]["pins"]) == 442, "a 7-series chip (table given by the test)"); ck(A.from_xray("xc7k999tffg676-1", get) is None, "one that has no table: says so")
c, o = cli("remove", id); ck(not c and id not in C.load("chips"), "taken out again", o)
c, o = cli("chip", "xc7k480tffg1156-3"); ck(not c and "here already" in o, "another speed of a chip we have: the same pins, not fetched again", o)
c, o = cli("chip", "GW1NR-LV9QN88PC6/I5"); d = C.load("chips").get("gw1nr-lv9qn88pc6-i5"); ck(not c and d and len(d["pins"]) == 71 and d["maker"] == "Gowin" and d["has"]["logic"] == 8640 and d["has"]["registers"] == 6480, "a Gowin chip, with its sizes", o); no("a Gowin name that is not whole", "whole", "chip", "GW1N-9"); no("a name that is none", "no name", "chip", "x;rm")
print("the chip, from a blank project")
c, o = cli("chip", "xcku040-ffva1156-2-e"); b = T + "/own/blank/xcku040-ffva1156-2-e/"; s = open(b + "blank_vivado.tcl").read(); ck(c == 1 and "blank_vivado.tcl" in o and "link_design -part xcku040-ffva1156-2-e" in s and "write_bitstream" not in s, "no Vivado on this PC: the project is written, and what to do is said", o)
src = C.load("chips")["xc7k325t-ffg676"]["pins"]; csv = "imago-pins,xczz1-ffg676-1\nhas,slices_l,100\nhas,slices_m,50\nhas,block_ram,7\n" + "".join("pin,%s,%s,%s\n" % (p["pin"], p["name"], p["bank"]) for p in src) + "pin,AZ1,GND,\npin,AZ2,VCCO_12,12\nend,444\n"
w("viv/vivado", "#!/bin/sh\ncp %s pins.csv\n" % w("v.csv", csv), True); c, o = cli("chip", "xczz1-ffg676-1", path=T + "/viv"); d = C.load("chips").get("xczz1-ffg676-1"); ck(not c and d and len(d["pins"]) == 444 and d["has"]["block_ram"] == 7 and "logic" not in d["has"], "Vivado (played) is run by itself, its pins are stored", o)
rows = "".join("%-28s : %-9s :        :                   :         : 2%s        :\n" % ("GND*", "%s%d" % (l, n), l) for l in "ABCD" for n in range(1, 9)); pin = 'CHIP  "blank"  ASSIGNED TO AN: 10AXTEST\n\nPin Name/Usage : Location : Dir. : I/O Standard : Voltage : I/O Bank : User Assignment\n-----\n' + rows + "GND : E1 : gnd : : : :\nVCCIO2A : E2 : power : : 1.8V : 2A :\nclk : E3 : input : 1.8 V : : 2A : N\nnCE : E4 : : : : CSS :\n"
w("qq/quartus_sh", "#!/bin/sh\n[ -f blank.v ] && mkdir -p output_files && cp %s output_files/blank.pin && cp %s output_files/blank.fit.summary\n" % (w("q.pin", pin), w("q.sum", "Logic utilization (in ALMs) : 3 / 251,680 ( < 1 % )\nTotal DSP Blocks : 0 / 1,687 ( 0 % )\nTotal RAM Blocks : 0 / 2,131 ( 0 % )\n")), True)
c, o = cli("chip", "10AXTEST", path=T + "/qq"); d = C.load("chips").get("10axtest", {}); ck(not c and len(d["pins"]) == 36 and d["has"] == dict(logic=251680, logic_unit="ALM", block_ram=2131, multipliers=1687), "Quartus (played): pins, and sizes from its summary", o); ck(next(p for p in d["pins"] if p["pin"] == "E3")["name"] == "IO", "    what the blank design did with a pin is not taken for a fact of the chip")
w("bad/quartus_sh", "#!/bin/sh\necho Error: no licence for this device\nexit 3\n", True); c, o = cli("chip", "10AXOTHER", path=T + "/bad"); ck(c == 1 and "no licence" in o, "the tool fails: its last words are shown", o)
no("an excerpt", "not a whole pin file", "file", H + "/original/docs/man/mustang-f100-a10-v3.pin.txt"); no("a csv that was cut off", "not a whole", "file", w("cut.csv", csv.rsplit("pin,AZ2", 1)[0])); no("a card's file given as a chip", "step 2", "file", H + "/original/docs/man/kintex7-ypcb00338.xdc")
k = C.load("chips")["xc7k480t-ffg1156"]; f = "imago-pins,xc7k480tffg1156-1\nhas,slices_l,47500\nhas,slices_m,27150\nhas,block_ram,955\n" + "".join("pin,%s,%s,%s\n" % (p["pin"], p["name"], p["bank"]) for p in k["pins"]) + "pin,A1,GND,\nend,563\n"
c, o = cli("compare", w("k.csv", f)); ck(not c and "0 differ" in o and "1 ground" in o, "compare: a file that agrees", o); c, o = cli("compare", w("k2.csv", f.replace("IO_L13P_T2_MRCC_14", "IO_L13N_T2_MRCC_14").replace("ram,955", "ram,900"))); ck(c == 1 and "2 differ" in o and "AA28" in o, "    and one that does not", o)
w("vk/vivado", "#!/bin/sh\ncp %s pins.csv\n" % (T + "/k.csv"), True); c, o = cli("blank", "xc7k480tffg1156-1", path=T + "/vk"); ck(not c and "0 differ" in o and "xc7k480tffg1156-1" not in C.load("chips"), "blank, for a chip that is here: compared, not stored twice", o)
print("the card"); A.from_xray("xc7k325tffg676-2", get); X = """## master file of a card
set_property -dict { PACKAGE_PIN F22 IOSTANDARD LVCMOS33 } [get_ports { clk }]; #IO_L12P
set_property -dict { PACKAGE_PIN R26 IOSTANDARD LVCMOS33 } [get_ports { led[0] }]
set_property -dict { PACKAGE_PIN P26 IOSTANDARD LVCMOS33 } [get_ports { led[1] }]
#set_property -dict { PACKAGE_PIN AD21 IOSTANDARD LVCMOS33 } [get_ports { ja[0] }]
set_property -dict { PACKAGE_PIN AE22 IOSTANDARD LVCMOS33 } [get_ports { txd }]
set_property -dict { PACKAGE_PIN AE23 IOSTANDARD LVCMOS33 } [get_ports { rxd }]
"""
x = w("m.xdc", X); g = ("card", "My K7 board", "--chip", "xc7k325tffg676-2", "--pins", x, "--clock", "clk", "50", "--led", "led[0]", "low", "--led", "led[1]", "low", "--serial", "txd", "rxd"); c, o = cli(*g); B = M.things().get("my-k7-board", {}); ck(not c and B.get("io", {}).get("volts") == 3.3 and [r["id"] for r in B["roles"]] == "clock led0 led1 uart_tx uart_rx".split(), "from the .xdc that comes with it", o)
r = subprocess.run([sys.executable, H + "/man_v1.py", "target", "my-k7", "blink"], capture_output=True, text=True).stdout; ck("PACKAGE_PIN F22" in r and "create_clock -period 20.000" in r and "PACKAGE_PIN R26" in r and "IOSTANDARD LVCMOS33" in r, "    a design for any board gets its pin file for this one", r); r = subprocess.run([sys.executable, H + "/man_v1.py", "header", "my-k7"], capture_output=True, text=True); ck(r.returncode == 0 and "50000000" in r.stdout and "not known" in r.stdout, "    and its header", r.stderr); r = subprocess.run([sys.executable, H + "/man_v1.py", "show", "my-k7"], capture_output=True, text=True); ck(r.returncode == 0 and "50 MHz" in r.stdout, "    and can be shown", r.stderr[-300:])
r = subprocess.run([sys.executable, H + "/chips_v1.py", "my-k7"], capture_output=True, text=True).stdout; ck("led" in r and "400 signal pins" in r, "    it can be looked at like ours", r); r = subprocess.run([sys.executable, H + "/chips_v1.py", "check"], capture_output=True, text=True).stdout; ck("BOARDS FIT" in r, "    and is checked with ours", r)
c, o = cli("size", "xc7k325tffg676-2", "logic", "203800", "registers", "407600"); r = subprocess.run([sys.executable, H + "/man_v1.py", "header", "my-k7"], capture_output=True, text=True).stdout; ck(not c and "203800" in r, "    sizes from the data sheet reach the card", o + r); no("a size of something else", "things are", "size", "xc7k325tffg676-2", "wheels", "4")
y = lambda n, a, b: w(n, X.replace(a, b))
def ch(*r):
    L = list(g)
    for a, b in r: i = L.index(a); L[i:i + len(b)] = b
    return L
no("a chip that is not there", "not in the database yet", *ch(("--chip", ["--chip", "xc7a1"]))); no("the wrong chip for the file", "Another chip", *ch(("--chip", ["--chip", "gw1nr-lv9qn88pc6-i5"]))); no("a clock that is not in the file", "Like it: clk", *ch(("--clock", ["--clock", "clock", "50"]))); no("no number of MHz", "no number", *ch(("--clock", ["--clock", "clk", "fast"]))); no("which level lights it: not said", "low or high", *ch(("--led", ["--led", "led[0]", "on"])))
no("two signals on a pin", "two signals", *ch(("--pins", ["--pins", y("m2.xdc", "AE22", "AE23")]))); no("a clock on a pin that takes none", "can not take one", *ch(("--pins", ["--pins", y("m3.xdc", "F22", "AD25")]))); no("two levels in a bank", "two levels", *ch(("--pins", ["--pins", y("m4.xdc", "AE22 IOSTANDARD LVCMOS33", "AE22 IOSTANDARD LVCMOS18")]))); no("the name of one of ours", "among ours", *ch(("card", ["card", "Tang Nano 20K"]))); no("no clock", "--clock", *[z for z in g if z not in ("--clock", "clk", "50")])
no("a chip that a card still uses", "still used", "remove", "xc7k325tffg676-2"); c, o = cli("remove", "My K7 board"); ck(not c and "my-k7-board" not in M.things() and not os.path.exists(T + "/own/nets/my-k7-board.json"), "the card taken out, with its signals", o); no("something that is not there", "nothing of your own", "remove", "tang-nano-20k")
ck(before == subprocess.run("cat man_v1.py boards/* chips/* nets/* modules/* | sha256sum", shell=True, cwd=H, capture_output=True, text=True).stdout, "nothing of ours was touched"); subprocess.run(["rm", "-rf", T]); print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))
