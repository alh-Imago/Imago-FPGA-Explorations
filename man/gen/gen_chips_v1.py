#!/usr/bin/env python3
"""gen_chips_v1.py [--check]: writes man/chips (every pin of a chip, what the chip has) and man/nets (which pin of the chip a board has joined to what). Nothing is typed here that can be read:
  Tang: the chip table of the open tools (pip install apycula msgpack)    Kintex: gen/sources, from the open Kintex tools    nets: the makers' board files in original/
Do not edit what it writes. A new chip or board: a line at the end."""
import json, lzma, os, re, sys
H = os.path.normpath(os.path.dirname(os.path.abspath(__file__)) + "/.."); O = H + "/original/docs/man/"; SRC = H + "/gen/sources/"; sys.path.insert(0, H); import opentables_v1 as T, pinread_v1 as R; OUT = {}
def put(path, d, key):
    """one pin a line"""
    L = d.pop(key); t = json.dumps(d, indent=1, ensure_ascii=False)[:-2] + ',\n "%s": [\n' % key + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in L) + "\n ]\n}\n"; json.loads(t); OUT[path] = t
def order(p): m = re.fullmatch(r"([A-Z]*)(\d+)", p["pin"]); return len(m[1]), m[1], int(m[2])
def put_x(id, part, maker_part):
    s = json.load(open(SRC + part + ".sites.json")); P = sorted(R.read(SRC + part + ".pins.csv")["pins"], key=order); n = s["SLICEL"] + s["SLICEM"]
    put("chips/%s.json" % id, dict(man="3.0", id=id, part=maker_part, vivado_part=part, maker="AMD",
        has=dict(logic=4 * n, logic_unit="LUT6", registers=8 * n, slices=n, slices_with_ram=s["SLICEM"], block_ram=s["RAMBFIFO36E1"], block_ram_unit="tiles of 36 Kbit", multipliers=s["DSP48E1"], clock_managers=s["MMCME2_ADV"], plls=s["PLLE2_ADV"], transceivers=s["GTXE2_CHANNEL"], pcie_blocks=s["PCIE_2_1"], jtag_chains=s["BSCAN"], clock_nets=s["BUFGCTRL"]),
        missing="supply, ground and the fixed loading pins (JTAG and the like) are not in the table", source="openXC7/prjxray-db, commit in gen/sources/README.md; logic is 4 and registers 8 for each slice", pins=P), "pins")
def put_gowin(id, table, chip, package, part):
    import apycula, msgpack
    D = msgpack.unpackb(lzma.open(os.path.join(os.path.dirname(apycula.__file__), table + ".msgpack.xz")).read(), raw=False, strict_map_key=False, use_list=False); T = D["pinout"][chip][package]; n = lambda l: sum(x in set(D["tile_types"][l]) for row in D["grid"] for x in row); P = []; where = {loc: pin for pin, (loc, fn) in T.items()}
    for pin, (loc, fn) in T.items():
        s = "/".join(fn); o = dict(pin=pin, name=loc, bank=str(D["pin_bank"][loc]), kind="clock-io" if re.search(r"GCLK|PLL\d?_[TC]_IN", s) else "io"); q = where.get(loc[:-1] + {"A": "B", "B": "A"}.get(loc[-1], "?"))
        if q: o["pair"] = q
        if s: o["also"] = s
        P.append(o)
    put("chips/%s.json" % id, dict(man="3.0", id=id, part=part, maker="Gowin", tool_family=table, has=dict(logic=n("M") * 32, logic_unit="LUT4", registers=n("M") * 24, block_ram=n("B"), block_ram_unit="blocks of 18 Kbit", multipliers=n("D") * 4, plls=2),
        missing="%d signal pins; supply and ground pins are not in the table" % len(P), source="Apicula, table %s, chip %s, package %s; the two PLLs from the core project's MAN" % (table, chip, package), pins=sorted(P, key=order)), "pins")
def put_table(id, part):
    d = T.find(part, None); P = sorted(d.pop("pins"), key=order); h = d.pop("has"); put("chips/%s.json" % id, dict(man="3.0", id=id, **{k: d[k] for k in d if k not in ("missing", "source")}, has=h, missing=d["missing"], source=d["source"], pins=P), "pins")
def group(n, rules):
    return next((g for r, g in rules if re.search(r, n)), "other")
def put_nets(board, chip, sources, nets, rules, seen={}, note="", say={}):
    L = []
    for n in nets:
        g = group(n["net"], rules); L.append(dict(net=n["net"], pin=n["pin"], group=g, **({"level": n["level"]} if n.get("level") else {}), **({"also_called": n["also_called"]} if n.get("also_called") else {}), trust=seen.get(n["pin"], "maker's file, not tried")))
    L.sort(key=lambda x: ([g for r, g in rules].index(x["group"]) if x["group"] != "other" else 99, [int(y) if y.isdigit() else y for y in re.split(r"(\d+)", x["net"])]))
    put("nets/%s.json" % board, dict(man="3.0", board=board, chip=chip, note=note, groups=say, sources=sources, nets=L), "nets")
put_x("xc7k480t-ffg1156", "xc7k480tffg1156-1", "XC7K480T-FFG1156"); put_x("xc7k325t-ffg676", "xc7k325tffg676-1", "XC7K325T-FFG676"); put_gowin("gw2ar-18c-qfn88", "GW2A-18C", "GW2AR-18C", "QFN88", "GW2AR-LV18QN88C8/I7")
X = R.read(O + "kintex7-ypcb00338-ddr3/part0_pins.xml")["nets"]; G = R.read(O + "kintex7-ypcb00338-ddr3/mig_01.prj")["nets"]; have = {n["pin"] for n in X}; ran = "seen: runs on the card"
put_nets("kintex7-ypcb00338", "xc7k480t-ffg1156", ["original/docs/man/kintex7-ypcb00338-ddr3/part0_pins.xml", "original/docs/man/kintex7-ypcb00338-ddr3/mig_01.prj"], X + [n for n in G if n["pin"] not in have],
    [(r"^default_", "clocks"), (r"GPIO_LED", "lights"), (r"SW_RESET", "reset"), (r"LM73", "temperature sensor"), (r"^IIC_.*PCIE", "slow wires of the PCIe edge"), (r"^pcie", "PCIe"), (r"^linear_flash", "loading flash"), (r"^c0_ddr3", "memory 0"), (r"^c1_ddr3", "memory 1")],
    {"AA28": ran, "P30": ran, "M30": ran, "N30": ran}, "Everything the maker's files join to the chip. A pin that is not here may still be joined to something they do not name.",
    {"loading flash": "holds what the card loads at power-up: never write to it", "memory 0": "2 GB DDR3 with error check, 72 bits; needs a controller", "memory 1": "the same again", "temperature sensor": "an LM73 on two wires (I2C)", "slow wires of the PCIe edge": "I2C (SMBus) to the edge connector. The only signals besides PCIe itself that these files bring to the outside: not tried, and what lies between is not known"})
A = json.load(open(O + "mustang-f100-a10.man.json"))["board"]; p = lambda s: s.replace("PIN_", ""); pc = A["pcie"]
put_nets("arria10-mustang-f100", "10ax066h2-f34 (not here yet)", ["original/docs/man/mustang-f100-a10.man.json"], [dict(net="CLK_100M", pin=p(A["clock"]["CLK_100M"]["pin"]))] + [dict(net="pcie_refclk_p", pin=p(pc["refclk"]["pin_p"]), level="CML"), dict(net="pcie_refclk_n", pin=p(pc["refclk"]["pin_n"]), level="CML"), dict(net="pcie_npor", pin=p(pc["reset"]["npor"])), dict(net="pcie_perst_n", pin=p(pc["reset"]["perst_n"]))] + [dict(net="jtag_" + k, pin=p(v)) for k, v in A["jtag"]["device_pins"].items() if k != "note"] + [dict(net=k, pin=p(v)) for k, v in A["configuration"]["pins"].items()],
    [(r"^CLK", "clocks"), (r"^pcie", "PCIe"), (r"^jtag", "loading (fixed by the chip)"), (r"MSEL|CONF|nC|DCLK|nSTAT|AS_", "loading (fixed by the chip)")], {"E23": "seen: runs on the card", "AB28": "seen: PCIe link trained, 12 July 2026", "AB27": "seen: PCIe link trained, 12 July 2026", "AC5": "seen: as above", "AE16": "seen: as above"}, "The two lights of the older file are left out: Quartus put them there by itself. The lanes of PCIe are known by bank only.")
put_table("ice40up5k-sg48", "ice40up5k-sg48")
put_nets("icebreaker", "ice40up5k-sg48", ["gen/sources/icebreaker.pcf: the card's own project, https://github.com/icebreaker-fpga/icebreaker-verilog-examples, last version before it moved to Codeberg"], R.read(SRC + "icebreaker.pcf")["nets"],
    [(r"^CLK", "clocks"), (r"^[RT]X", "USB serial"), (r"^(LEDR|LEDG|BTN_N)", "light and button on the card"), (r"^LED_", "three-colour light"), (r"^FLASH", "loading flash"), (r"^P1A", "PMOD 1A"), (r"^P1B", "PMOD 1B"), (r"^P2_", "PMOD 2")], {}, "One pin can have several names: PMOD 2 has a small board with lights and buttons on it, until that is snapped off.",
    {"three-colour light": "pins that can drive a light directly", "loading flash": "holds what the card loads at power-up", "PMOD 2": "with the lights LED1 to LED5 and the buttons BTN1 to BTN3 while the small board is on"})
sys.path.insert(0, H + "/gen/gather"); from gather_v1 import GROUPS
OL = json.load(open(SRC + "litex_ours.json"))
for b, c, seen in (("tang-nano-20k", "gw2ar-18c-qfn88", {p: "seen: runs on the board" for p in "4 69 70 15 16 17 18 19".split()}), ("qmtech-xc7k325t", "xc7k325t-ffg676", {})): put_nets(b, c, [OL[b]["source"]] + OL[b]["copyright"], OL[b]["nets"], GROUPS, {**{n["pin"]: "LiteX-Boards, not tried by us" for n in OL[b]["nets"]}, **seen}, "What LiteX-Boards names on this board. The rows of pins to wire are described apart.")
def main():
    old = [d + "/" + f for d in ("chips", "nets") if os.path.isdir(H + "/" + d) for f in os.listdir(H + "/" + d)]
    if sys.argv[1:] == ["--check"]:
        bad = [p for p, t in OUT.items() if not os.path.exists(H + "/" + p) or open(H + "/" + p).read() != t] + [p for p in old if p not in OUT]; print("\n".join("not as this script would write it: " + p for p in bad) or "chips and nets are as this script writes them"); return bool(bad)
    for p, t in OUT.items(): os.makedirs(os.path.dirname(H + "/" + p), exist_ok=True); open(H + "/" + p, "w").write(t)
    print("%d files written" % len(OUT)); return 0
if __name__ == "__main__": sys.exit(main())
