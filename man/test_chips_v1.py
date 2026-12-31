#!/usr/bin/env python3
"""test_chips_v1.py: the chips, the signals of the boards and the readers of the makers' pin files."""
import copy, json, os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import chips_v1 as C, pinread_v1 as R
O = H + "/original/docs/man/"; bad = 0
def ck(ok, t, more=""): global bad; bad += not ok; print("  %-5s %s %s" % ("ok" if ok else "WRONG", t, "" if ok else more))
r = subprocess.run([sys.executable, H + "/gen/gen_chips_v1.py", "--check"], capture_output=True, text=True); ck(not r.returncode, r.stdout.strip(), r.stderr[-300:])
B = C.boards(); k, q, t = B["kintex7-ypcb00338"], B["qmtech-xc7k325t"], B["tang-nano-20k"]; ck(C.check(B)[0] == [], "boards, signals and chips fit together", C.check(B)[0])
print("figures of the chips, against others' figures")
h = k.chip["has"]; ck((h["slices"], h["logic"], h["multipliers"]) == (74650, 298600, 1920), "Kintex 480T: slices, logic and multipliers are those of the core project's MAN")
ck(round(4607300 / h["registers"], 2) == 7.71 and round(11700 / h["block_ram"], 2) == 12.25, "    registers and block RAM give the percentages Vivado printed for wfstk4")
ck(q.chip["has"]["block_ram"] * 36 == 16020, "325T: block RAM is what the board's manual says (16,020 Kbit)"); m = json.load(open(O + "tang-nano-20k.man.json"))["device"]; g = t.chip["has"]; ck((g["logic"], g["registers"], g["block_ram"], g["multipliers"]) == (m["logic"]["lut4_total"], m["logic"]["ff_total"], m["bram"]["blocks"], m["dsp"]["multipliers_18x18"]), "Tang: as in the core project's MAN")
print("the Kintex card: two sources that know nothing of each other")
F = {n["net"]: k.pins[n["pin"]]["name"] for n in k.nets["nets"] if n["group"] == "loading flash"}; ck(len(F) == 45, "45 signals of the flash", len(F))
ck(all("_A%02d_" % (i - 1) in F["linear_flash_addr_%d" % i] for i in range(1, 26)), "    each address line is on the chip's pin for that address"); ck(all("_D%02d_" % i in F["linear_flash_dq_i_%d" % i] for i in range(16)), "    each data line on the pin for that bit")
P = [n["net"] for n in k.nets["nets"] if re.search(r"_p(\[\d+\])?$|clkp$", n["net"])]; ck(len(P) == 2 + 1 + 16 + 2 * 10, "%d signals that go as a pair: each is on a pair of the chip (part of 'fit together')" % len(P))
D = [n for n in k.nets["nets"] if "_dqs_p" in n["net"]]; ck(len(D) == 18 and all("DQS" in k.pins[n["pin"]]["name"] for n in D), "18 strobes of the memory are on the pins made for strobes")
for i in (0, 1): u = {n["net"]: n["pin"] for n in R.read(O + "kintex7-ypcb00338-ddr3/MEMORY_CH%d.ucf" % i)["nets"]}; w = {n["net"][3:]: n["pin"] for n in k.nets["nets"] if n["net"].startswith("c%d_ddr3" % i)}; ck(u == w, "memory %d: the .ucf and the .prj say the same of all %d signals" % (i, len(w)), [x for x in u if u[x] != w.get(x)][:5])
print("QMTECH, header JP5, typed from a drawing"); a, b = [[p["pin"] for p in r["pins"] if p["kind"] == "io"] for r in q.b["rows"]]
ck(len(a) == 21 and all(C.pair_of(q, x) == y for x, y in zip(a, b)) and {q.pins[x]["bank"] for x in a + b} == {"12"}, "each odd pin and the even one beside it are a pair of the chip, all in bank 12")
print("readers of pin files")
full = """CHIP  "blank"  ASSIGNED TO AN: 10AX000TEST

Pin Name/Usage               : Location  : Dir.   : I/O Standard      : Voltage : I/O Bank  : User Assignment
-------------------------------------------------------------------------------------------------------------
GND                          : A1        : gnd    :                   :         :           :
VCCIO2A                      : A2        : power  :                   : 1.8V    : 2A        :
RESERVED_INPUT_WITH_WEAK_PULLUP : A3     :        :                   :         : 2A        :
GND*                         : A4        :        :                   :         : 2A        :
NC                           : A5        :        :                   :         :           :
nCE                          : A6        :        :                   :         : CSS       :
GXB_NC                       : A7        :        :                   :         : 1C        :
clk                          : A8        : input  : 1.8 V             :         : 2A        : Y
led                          : A9        : output : 1.8 V             :         : 2A        : N
"""
pk = """Device/Package xc7ktest 1/1/2012 00:00:00


Pin   Pin Name               Memory Byte Group  Bank  VCCAUX Group  Super Logic Region  I/O Type  No-Connect
A1    GND                    NA                 NA    NA            NA                  NA        NA
A2    VCCO_14                NA                 14    NA            NA                  NA        NA
A3    IO_L12P_T1_MRCC_14     1                  14    NA            NA                  HR        NA
A4    IO_L1N_T0_D01_DIN_14   0                  14    NA            NA                  HR        NA
A5    MGTXTXP3_116           NA                 116   NA            NA                  GTX       NA
A6    TCK_0                  NA                 0     NA            NA                  CONFIG    NA
A7    MGTAVCC                NA                 NA    NA            NA                  NA        NA

Total Number of Pins, 7
"""
T = tempfile.mkdtemp()
def rd(name, text): open(T + "/" + name, "w").write(text); return R.read(T + "/" + name)
d = rd("x.pin", full); ck([p["kind"] for p in d["pins"]] == "ground supply io io none config transceiver io io".split() and d["whole"], "Quartus: kinds of pins; whole", [(p["name"], p["kind"]) for p in d["pins"]]); ck([p["used_here"]["fixed"] for p in d["pins"] if "used_here" in p and p["kind"] == "io"] == [True, False], "    a pin the tool chose by itself is told from one the design asked for")
d = R.read(O + "mustang-f100-a10-v3.pin.txt"); ck(not d["whole"] and d["part"] == "10AX066H2F34E2SG", "    the excerpt kept in original/ is seen to be one")
d = rd("xpkg.txt", pk); ck([p["kind"] for p in d["pins"]] == "ground supply clock-io io transceiver config supply".split() and d["whole"], "AMD package file: kinds of pins; whole", [(p["name"], p["kind"]) for p in d["pins"]]); d = rd("ypkg.txt", pk.replace("Pins, 7", "Pins, 8")); ck(not d["whole"], "    a pin short: seen")
d = rd("a.xdc", "# set_property PACKAGE_PIN Z9 [get_ports no]\nset_property PACKAGE_PIN A3 [get_ports {a[0]}]\nset_property IOSTANDARD LVCMOS18 [get_ports {a[0]}]\nset_property -dict { PACKAGE_PIN B4 IOSTANDARD LVCMOS33 } [get_ports { b }]\n"); ck(d["nets"] == [dict(net="a[0]", pin="A3", level="LVCMOS18"), dict(net="b", pin="B4", level="LVCMOS33")], ".xdc in both ways of writing", d["nets"])
ck({n["net"]: n["pin"] for n in R.read(H + "/../bridges/builds/rw4/build/pins_rw4_v1.cst")["nets"]}.get("LINE_IN") == "72", ".cst of rw4"); d = rd("a.qsf", 'set_location_assignment PIN_E23 -to CLK\nset_instance_assignment -name IO_STANDARD "1.8 V" -to CLK\n'); ck(d["nets"] == [dict(net="CLK", pin="E23", level="1.8 V")], ".qsf")
for n, x in (("b.xml", '<pin index="1" name="a" location="A1"/>'), ("b.txt", "hello"), ("b.xdc", "# nothing")):
    try: rd(n, x); ck(False, n + " was taken")
    except R.Unread as e: ck(True, "refused: %s: %s" % (n, str(e)[:60]))
print("planted faults")
def fault(t, board, change):
    X = C.boards(); s = X[board]; b, n = copy.deepcopy(s.b), copy.deepcopy(s.nets); change(b, n); X[board] = C.Board(b, C.load("chips"), {board: n}); e = C.check(X)[0]; ck(bool(e), "noticed: " + t, "not noticed"); e and print("          " + e[0][:140])
net = lambda n, x: next(y for y in n["nets"] if y["net"] == x); K = "kintex7-ypcb00338"
fault("a pin the chip does not have", K, lambda b, n: net(n, "LM73_ALERT").update(pin="AZ99")); fault("two signals on a pin", K, lambda b, n: net(n, "LM73_ALERT").update(pin="N24")); fault("a pair torn apart", K, lambda b, n: net(n, "default_200mhz_clk1_n").update(pin="N29")); fault("a clock on a pin that takes none", K, lambda b, n: net(n, "default_50mhz_clk0").update(pin="AA25"))
fault("a PCIe lane on an ordinary pin", K, lambda b, n: net(n, "pcie_tx0_p").update(pin="N29")); fault("two levels in one bank", K, lambda b, n: net(n, "LM73_ALERT").update(level="LVCMOS33")); fault("a pin typed wrong in a row to wire", "qmtech-xc7k325t", lambda b, n: b["rows"][0]["pins"][3].update(pin="AD27")); fault("the Tang's clock on a pin the chip does not have", "tang-nano-20k", lambda b, n: next(r for r in b["roles"] if r["id"] == "clock").update(pin="58"))
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))
