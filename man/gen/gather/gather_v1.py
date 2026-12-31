#!/usr/bin/env python3
"""gather_v1.py LITEX.json AMARANTH.json [--pins FOLDER]: writes man/cards from what extract_litex_v1.py and extract_amaranth_v1.py took out of LiteX-Boards and Amaranth-Boards. --pins: a clone of openXC7/prjxray-db (else fetched), to hold every AMD 7-series card against its chip.
Rules: nothing is made up. A light whose level is not said is marked so. A pin that the open tables do not know on that chip is named in the card. What we have and have tried (man/boards) is not written here."""
import collections, glob, json, os, re, sys
H = os.path.normpath(os.path.dirname(os.path.abspath(__file__)) + "/../.."); sys.path.insert(0, H); import opentables_v1 as T, pinread_v1 as R
OURS = {"ypcb_00338_1p1", "sipeed_tang_nano_20k", "icebreaker", "qmtech_kintex7_devboard"}
# the same card in both collections: Amaranth's name -> LiteX's
SAME = dict(alchitry_au="alchitry_au", alchitry_ptv2="alchitry_pt_v2", arrow_deca="terasic_deca", atlys="digilent_atlys", butterstick="gsd_butterstick", de0nano="terasic_de0nano", de10_lite="terasic_de10lite", de10_nano="terasic_de10nano", de1_soc="terasic_de1soc", ebaz4205="ebaz4205", ecpix5="lambdaconcept_ecpix5", fomu_hacker="kosagi_fomu_hacker", fomu_pvt="kosagi_fomu_pvt", genesys2="digilent_genesys2", ice40_up5k_b_evn="lattice_ice40up5k_evn", icebreaker="icebreaker", icebreaker_bitsy="icebreaker_bitsy", icepi_zero="icepi_zero", icesugar="muselab_icesugar", icesugar_pro="muselab_icesugar_pro", kc705="xilinx_kc705", kcu105="xilinx_kcu105", logicbone="logicbone", orangecrab_r0_2="gsd_orangecrab", mist="mist", nexys4ddr="digilent_nexys4ddr", quickfeather="quicklogic_quickfeather", redpitaya_125_14="redpitaya", rz_easyfpga_a2_2="rz_easyfpga", supercon19badge="hackaday_hadbadge", tang_nano="sipeed_tang_nano", tang_nano_9k="sipeed_tang_nano_9k", tang_primer_20k="sipeed_tang_primer_20k", tinyfpga_bx="tinyfpga_bx", ulx3s="radiona_ulx3s", versa_ecp5="lattice_versa_ecp5", versa_ecp5_5g="lattice_versa_ecp5", ecp5_5g_evn="lattice_ecp5_evn", arty_a7="digilent_arty", arty_s7="digilent_arty_s7", arty_z7="digilent_arty_z7", cmod_a7="digilent_cmod_a7")
WORD = dict(ax="AX", qmtech="QMTECH", sipeed="Sipeed", digilent="Digilent", terasic="Terasic", xilinx="Xilinx", alinx="ALINX", trenz="Trenz", lattice="Lattice", ulx3s="ULX3S", ecp5="ECP5", icestick="iCEstick", icesugar="iCESugar", icebreaker="iCEBreaker", evn="Evaluation", fpga="FPGA", ddr="DDR", pcie="PCIe", colorlight="Colorlight", antmicro="Antmicro", radiona="Radiona", gsd="GSD", orangecrab="OrangeCrab", butterstick="ButterStick", tinyfpga="TinyFPGA", adi="ADI", de0="DE0", de0nano="DE0-Nano", de10lite="DE10-Lite", de10nano="DE10-Nano", de1soc="DE1-SoC", de2="DE2", max10="MAX 10", cyclone10="Cyclone 10", kintex7="Kintex-7", artix7="Artix-7", basys3="Basys 3", cmod="Cmod")
RENAME = {"qmtech_xc7k325t": "qmtech_xc7k325t_core"}      # another board than our QMTECH one
def title(n): return " ".join(WORD.get(w, w.upper() if re.search(r"\d", w) or len(w) < 3 else w.capitalize()) for w in n.split("_"))
def volts(level):
    if not level: return None
    m = re.search(r"(\d\.\d)", level) or re.search(r"(?:LVCMOS|LVTTL|SSTL|HSTL|LVDS_?)(\d)(\d)", level.replace("LVCMOS12D", "LVCMOS12"))
    return 3.3 if level in ("LVTTL", "SB_LVCMOS", "SB_LVTTL") else None if not m else float(m[1]) if "." in m[1] else int(m[1] + m[2]) / 10
FAMILY = [("EP4CE", "Cyclone IV E"), ("EP4CGX", "Cyclone IV GX"), ("5CE", "Cyclone V"), ("5CG", "Cyclone V"), ("5CS", "Cyclone V"), ("10M", "MAX 10"), ("10CL", "Cyclone 10 LP"), ("EP3C", "Cyclone III"), ("5SG", "Stratix V"), ("10AX", "Arria 10"), ("A5E", "Agilex 5"), ("A3C", "Agilex 3")]
CACHE = {}
def chip(dev, cls, pins):
    """what is known of a chip: (its part of the card's file, pin file style, how to build, names of its pins or None)"""
    d = dev.lower(); P = None; info = {}; style = None; build = "not known here"
    def look(name):
        if name not in CACHE:
            try: CACHE[name] = T.find(name, pins or T.fetch)
            except T.NoTable as e: CACHE[name] = str(e)
        return CACHE[name]
    if d.startswith("xc7"):
        q = re.fullmatch(r"(xc7[a-z]+\d+t?)(i|l)?-?(\d[a-z]?)?-?([a-z]{3,4}\d+)-?(\d.*)?", d); part = "%s%s-%s" % (q[1], q[4], (q[5] or q[3] or "1").rstrip("abcdefghijklmnopqrstuvwxyz")) if q else dev
        x = look(re.sub(r"-\d$", "", part)); info = dict(part=part.upper(), maker="AMD", vivado_part=part, **T.size7(part)); P = x if isinstance(x, dict) else None; style = dict(format="xdc", up="PULLUP true", down="PULLDOWN true"); build = "Vivado, part " + part
    elif d.startswith("xc"):
        info = dict(part=dev.upper(), maker="AMD"); s6 = d.startswith(("xc6", "xc3")); build = "Xilinx ISE (the older tool; Vivado does not know this chip)" if s6 else "Vivado, part " + dev
        if not s6: info["vivado_part"] = dev; style = dict(format="xdc", up="PULLTYPE PULLUP", down="PULLTYPE PULLDOWN")
    elif d.startswith("ice40"):
        n = d.replace("ice40-", "ice40").replace("hx8k-tq144:4k", "hx4k-tq144"); x = look(n); info = dict(part=dev, maker="Lattice"); style = dict(format="pcf", up="-pullup yes")
        if isinstance(x, dict): P = x; info = dict(part=x["part"], maker="Lattice", tool_device=x["tool_device"], tool_package=x["tool_package"], **x["has"]); build = "yosys synth_ice40, nextpnr-ice40 --%s --package %s, icepack (open)" % (x["tool_device"], x["tool_package"])
        else: style = None
    elif d.startswith("lfe5u"):
        x = look(dev); info = dict(part=dev, maker="Lattice"); style = dict(format="lpf", up="PULLMODE=UP", down="PULLMODE=DOWN")
        if isinstance(x, dict): P = x; info = dict(part=dev, maker="Lattice", tool_device=x["tool_device"], tool_package=x["tool_package"], **x["has"]); build = "yosys synth_ecp5, nextpnr-ecp5 --%s --package %s, ecppack (open)" % (x["tool_device"], x["tool_package"])
        else: style = None
    elif d.startswith("gw"):
        import apycula, lzma, msgpack
        info = dict(part=dev, maker="Gowin"); c = []
        for f in sorted(glob.glob(os.path.dirname(apycula.__file__) + "/*.msgpack.xz")):
            if (dev, f) not in CACHE:
                try: CACHE[dev, f] = T.gowin(dev + ":" + os.path.basename(f)[:-11])
                except T.NoTable: CACHE[dev, f] = None
            if CACHE[dev, f]: c.append(CACHE[dev, f])
        if c:
            x = c[-1]; P = x; info = dict(part=x["part"], maker="Gowin", tool_family=x["tool_family"], **x["has"]); build = "yosys synth_gowin, nextpnr-himbaechel --vopt family=%s, gowin_pack (open)" % x["tool_family"]; style = dict(format="cst", clock="PULL_MODE=NONE", out="DRIVE=8", up="PULL_MODE=UP", down="PULL_MODE=DOWN")
            if len(c) > 1: info["versions"] = "the printed name covers %s; %s taken here. A design for one does not load into the other: look at the chip" % (" and ".join(y["tool_family"] for y in c), x["tool_family"])
    elif cls.startswith("Altera") or any(dev.startswith(a) for a, _ in FAMILY):
        info = dict(part=dev, maker="Intel"); build = "Intel Quartus"; style = dict(format="qsf", up="WEAK_PULL_UP_RESISTOR ON", family=next((b for a, b in FAMILY if dev.startswith(a)), "?"))
    else: info = dict(part=dev, maker={"CologneChip": "Cologne Chip", "Microsemi": "Microchip", "Anlogic": "Anlogic", "LatticeNexus": "Lattice", "Lattice": "Lattice", "QuickLogic": "QuickLogic", "Efinix": "Efinix"}.get(cls.replace("Platform", ""), "Lattice" if d.startswith(("lcmxo", "lfcpnx", "lfd2", "lifcl")) else "other"))
    if P: info["file"] = None
    return info, style, build, {p["pin"]: p for p in P["pins"]} if P else None
GROUPS = [(r"^(user_|board_)?(led|rgb)", "lights"), (r"btn|button|sw\d|switch|dip", "buttons and switches"), (r"rst|reset", "reset"), (r"^(sys_?|ser_|ext_)?clk", "clocks"), (r"^(serial|uart)", "serial"), (r"ddr|sdram|hyperram|psram|sram|cellular|lpddr", "memory"), (r"flash|epcs|epcq", "loading flash"), (r"sdcard|sd_card|emmc", "SD card"), (r"^eth|mdio|rgmii|sgmii", "network"), (r"pcie", "PCIe"), (r"hdmi|vga|dvi|gpdi|lcd|oled|tmds|dp_|seven|segment|display", "picture"), (r"usb|ulpi|ftdi|fifo", "USB"), (r"sfp|qsfp|gtx|gth|serdes", "fast links"), (r"audio|i2s|pdm|mic", "sound"), (r"i2c|spi", "slow buses"), (r"camera|mipi|csi", "camera"), (r"adc|dac", "analog"), (r"ps7|hps", "processor")]
def group(n): return next((g for r, g in GROUPS if re.search(r, n)), "other")
def plain(nets):
    """names as they are looked at here (led3), and as they are written (clk50, led3, clk50_1)"""
    top = {}
    for n in nets: q = re.match(r"(.*)#(\d+)", n[0]); top[q[1]] = max(top.get(q[1], 0), int(q[2]))
    def nice(n): q = re.match(r"(.*)#(\d+)(.*)", n); return q[1] + ("" if not top[q[1]] else ("_" if q[1][-1].isdigit() else "") + q[2]) + q[3]
    return {n[0].replace("#", ""): nice(n[0]) for n in nets}, [[n[0].replace("#", "")] + list(n[1:]) for n in nets]
def card(id, name, nets, dev, cls, clk, conn, prog, src, pins, other=None):
    alone = other is not None and other["url"] == src["url"]; written, nets = plain(nets); same = "" if alone else " (the second source says the same)"
    info, style, build, P = chip(dev, cls, pins); good = lambda p: bool(re.fullmatch(r"[A-Z]{0,2}\d{1,3}|[A-Z]\d[A-Z]?|IO[TBLR]\d+[A-Z]|IO_[NSEW][ABC]_[AB]\d|PIN_\w+", p or "")); size = collections.Counter(re.sub(r"[.\[].*", "", n[0]) for n in nets)
    at = {}; order = sorted(range(len(nets)), key=lambda i: (-size[re.sub(r"[.\[].*", "", nets[i][0])], i)); skipped = 0
    for i in order:                                                                     # one pin, one line: the largest group it stands in gives the name
        n, p, l = nets[i][:3]; p = re.sub(r"^PIN_", "", p or "")
        if not good(p): skipped += 1; continue
        if p in at: at[p][2] is None and at[p].__setitem__(2, l); n not in at[p][3] and n != at[p][0] and at[p][3].append(n)
        else: at[p] = [n, i, l, []]
    known = {n: p for p, v in at.items() for n in [v[0]] + v[3]}; lev = {p: v[2] for p, v in at.items()}; say = {}                    # what the second source says of a pin
    for n, p, l, way, inv, hz in (other or {}).get("nets", []): say.setdefault(p, []).append((n.replace("#", ""), inv, hz))
    roles = []; trust = src["short"] + ", not tried"; agree = lambda p, w: trust + (same if any(re.search(w, x[0]) for x in say.get(p, [])) else "")
    # clock
    C = [];
    for n, p in known.items():
        m = re.fullmatch(r"(?:sys_|board_)?clk(\d{1,3}(?:_\d+)?)0", n) if src["short"] == "LiteX-Boards" else None; f = None
        if clk and clk[0] and n == clk[0] + "0" and clk[1]: f = 1e9 / float(clk[1])
        elif m: f = float(m[1].replace("_", ".")) * 1e6
        elif src["short"] == "Amaranth-Boards" and clk and n == clk[0] + "0" and clk[1]: f = clk[1]
        h = next((x[2] for x in say.get(p, []) if x[2]), None)
        if f or h: C.append((not (clk and clk[0] and n == clk[0] + "0"), n, p, round(h or f), bool(h)))
    C = [c for c in C if 1e4 < c[3] < 1e9 and not (lev.get(c[2]) or "").upper().startswith(("LVDS", "DIFF", "MLVDS"))]; C.sort()
    if C: q = C[0]; roles.append(dict(id="clock", pin=q[2], dir="in", hz=round(q[3], -2) if abs(q[3] - round(q[3], -2)) < 2 else q[3], trust=trust + (same if q[4] else ""), **({"level": lev[q[2]]} if lev[q[2]] else {})))
    pair = any(re.search(r"clk.*\.p$", n) for n in known) and not C
    # lights
    L = []
    for n, p in known.items():
        m = re.fullmatch(r"(?:user_|board_|usr_)?led(?:_?[rgybo])?(_n)?(\d+)(?:\[(\d+)\])?", n)
        if m and p not in [x[1] for x in L]:
            inv = next((x[1] for x in say.get(p, []) if re.match(r"led|rgb", x[0])), None); low = inv if inv is not None else True if m[1] else None; L.append(((int(m[2]), int(m[3] or 0), n), p, low))
    L.sort()
    for i, (k, p, low) in enumerate(L): roles.append(dict(id="led%d" % i, pin=p, dir="out", lit="low" if low else "high", trust=trust + ("; which level lights it is not said, high is taken" if low is None else ""), **({"level": lev[p]} if lev[p] else {})))
    for a, b, way in (("serial0.tx", "uart_tx", "out"), ("serial0.rx", "uart_rx", "in"), ("uart0.tx", "uart_tx", "out"), ("uart0.rx", "uart_rx", "in")):
        if a in known and not any(r["id"] == b for r in roles): roles.append(dict(id=b, pin=known[a], dir=way, trust=agree(known[a], r"uart.*" + a[-2:])))
    B = sorted((int(m[2]), p, bool(m[1])) for n, p in known.items() for m in [re.fullmatch(r"(?:user_)?(?:btn|button)(_n)?(\d+)", n)] if m)
    for i, (k, p, low) in enumerate(B): roles.append(dict(id="button%d" % (i + 1), pin=p, dir="in", trust=trust, **({"also": "pressed = low"} if low else {})))
    V = collections.Counter(v for v in map(volts, lev.values()) if v); v0 = volts(lev.get(roles[0]["pin"])) if C else None; v = v0 or (V.most_common(1)[0][0] if V else None); V = sorted(V)
    if style and "io" not in style:
        l = lev.get(C[0][2]) if C else None
        if style["format"] in ("xdc", "lpf", "cst"): style["io"] = l or "LVCMOS%d" % round((v or 3.3) * 10)
        elif style["format"] == "qsf" and l: style["io"] = l
    rows = []; J = []
    for c, m in conn.items():
        items = list(enumerate(m)) if isinstance(m, list) else [(k, x) for k, x in m.items()]; w = [(k, re.sub(r"^PIN_", "", str(x))) for k, x in items if x and good(re.sub(r"^PIN_", "", str(x)))]
        if not w: continue
        nice = c.replace("_", " ") if src["short"] == "Amaranth-Boards" else c
        if all(str(k).isdigit() for k, _ in w): rows.append(dict(name="connector " + nice, count="by the numbers of the published file%s. Which hole that is, only the card's papers say" % (", which begin at 0" if isinstance(m, list) else ""), pins=[dict(n=int(k), pin=x, kind="io") for k, x in w]))
        else: J += [("%s.%s" % (c, k), x) for k, x in w]
    for n, p in J:
        if p in at: at[p][3].append(n)
        else: at[p] = [n, 10 ** 6, None, []]
    odd = sorted(p for p in list(at) + [q["pin"] for r in rows for q in r["pins"]] if P is not None and p not in P); odd = list(dict.fromkeys(odd)); every = {p for p in at} | {q["pin"] for r in rows for q in r["pins"]}
    S = [dict(net=written.get(v[0], v[0]), pin=p, group="connector " + v[0].split(".")[0] if v[1] == 10 ** 6 else group(v[0]), **({"level": v[2]} if v[2] else {}), **({"also_called": [written.get(x, x) for x in v[3][:6]]} if v[3] else {}), trust=trust) for p, v in sorted(at.items(), key=lambda x: x[1][1])]
    o = [g for _, g in GROUPS] + ["other"]; S.sort(key=lambda x: (o.index(x["group"]) if x["group"] in o else 99, [int(y) if y.isdigit() else y for y in re.split(r"(\d+)", x["net"])]))
    cau = []
    if odd: cau.append("%d of its %d pins are not signal pins of this chip in the open tools' table: %s. They can be pins of a fixed use, or a mistake in the published file." % (len(odd), len(every), ", ".join(odd[:12]) + (" ..." if len(odd) > 12 else "")))
    if len(V) > 1: cau.append("Its signals work at several levels: %s V. Look at each signal's own." % ", ".join(map(str, V)))
    if pair: cau.append("Its clocks come in as pairs (LVDS and the like): no first project from here.")
    if "versions" in info: cau.append("The chip: " + info.pop("versions") + ".")
    info.pop("file", None); load = "not known here"; note = {}
    if prog and prog.get("cmd"): load = " ".join(prog["cmd"]) + " FILE." + dict(cst="fs", pcf="bin", lpf="bit", xdc="bit", qsf="sof").get((style or {}).get("format"), "bit"); note = dict(note="the command as the published file has it; not tried")
    check = "every one of its %d pins is a pin of this chip in the open tools' table" % len(every) if P is not None and not odd else "%d of %d pins are, %d are not in the open tools' table" % (len(every) - len(odd), len(every), len(odd)) if P is not None else "not held against the chip: no open table for it"
    if other and not alone: a = {p for p in say if p in every}; check += "; Amaranth-Boards names %d pins of it, %d of them are here too" % (len(say), len(a))
    d = dict(man="3.0", id=id, short=name, name=name, kind="fpga board", have="gathered from the net, 31 Dec 2026", gathered=True, usb=[], io=dict(volts=v, stands=v, trust="the level of its clock in the published file" if v0 else "the commonest level in the published file" if v else "not said"), chip=dict(info, trust="the published file names the chip" + ("; sizes: man/gen/sources" if "logic" in info else "")),
        roles=roles, **({"pinfile": style} if style else {}), tools=dict(build=build, device=info["part"], load=load, **note), hold="not described", numbers_printed="not known", rows=rows, cautions=cau, trust=dict(rows="from %s; nothing tried by us" % src["name"], pins=check, places_seen="none"), sources=[src["url"]] + ([other["url"]] if other and not alone else []), licence=src["licence"], copyright=src["copyright"],
        signals=dict(board=id, chip=info["part"], note="Read out of %s." % src["name"], groups={}, sources=[], nets=S))
    return d
def main(a):
    pins = None
    if "--pins" in a:
        i = a.index("--pins"); root = a[i + 1]; del a[i:i + 2]
        def pins(u): p = root + "/" + u.split("50b40e3080cbfecf8aaefda49e73617c5d50f18b/")[-1]; return (open(p).read() if os.path.exists(p) else None) if "prjxray" in u else T.fetch(u)
    L, A = json.load(open(a[0])), json.load(open(a[1])); out = {}; second = {}
    for k, v in A.items():
        f = k.split("/")[0]; v["url"] = "https://github.com/amaranth-lang/amaranth-boards/blob/f270d210e36b0787d62db77176c7b0e8032178d3/amaranth_boards/%s.py" % f
        if f in SAME: second.setdefault(SAME[f], v)
    for k, v in L.items():
        if k in OURS or k == "litex_acorn_baseboard": continue
        i = RENAME.get(k, k); out[i.replace("_", "-").lower()] = card(i.replace("_", "-").lower(), title(i), v["nets"], v["device"], v["cls"][0], (v["clk"], v["period"]), v["conn"], v["prog"], dict(short="LiteX-Boards", name="LiteX-Boards, platforms/%s.py" % k, url="https://github.com/litex-hub/litex-boards/blob/a32bc4da10e4eaf23ca2434d95d466533dfa0131/litex_boards/platforms/%s.py" % k, licence="BSD-2-Clause, man/cards/LICENCES.md", copyright=v["copyright"] or ["Copyright 2012-2026 LiteX-Hub community"]), pins, second.get(k))
    for k, v in A.items():
        f, c = k.split("/")
        if f in SAME or f == "mister": continue
        many = sum(x.startswith(f + "/") for x in A) > 1; d = v["device"]; n = title(f) + (" (%s)" % d if many else ""); id = f.replace("_", "-").lower() + ("-" + re.sub(r"[^a-z0-9]+", "-", d.lower()) if many else ""); pk = v["package"]; sp = v["speed"]
        dev = "%s%s-%s" % (d, pk, sp) if d.lower().startswith("xc7") else "%s-%s-%s" % (d, pk, sp) if d.lower().startswith("xc") else "ice40%s-%s" % (d[5:].lower(), pk.lower()) if d.startswith("iCE40") else "%s-%s%s" % (d, sp, pk) if d.startswith("LFE5") else d + pk + sp
        hz = next((x[5] for x in v["nets"] if x[5] and x[0].startswith(str(v["clk"]) + "#")), None); out[id] = card(id, n, [x[:3] for x in v["nets"]], dev, v["base"][0], (v["clk"], hz), v["conn"], None, dict(short="Amaranth-Boards", name="Amaranth-Boards, %s.py" % f, url=v["url"], licence="BSD-2-Clause, man/cards/LICENCES.md", copyright=["Copyright (C) 2019-2023 Amaranth HDL contributors"]), pins, v)
    out = {k: d for k, d in out.items() if len(d["signals"]["nets"]) + sum(len(r["pins"]) for r in d["rows"]) >= 5}
    os.makedirs(H + "/cards", exist_ok=True); [os.remove(p) for p in glob.glob(H + "/cards/*.json")]
    for k, d in out.items():
        t = json.dumps(d, indent=1, ensure_ascii=False); t = re.sub(r'\{\n\s+"(net|id|n)":[^{}]*\}', lambda m: re.sub(r"\s*\n\s*", " ", m[0]), t); json.loads(t); open(H + "/cards/%s.json" % k, "w").write(t + "\n")
    print(len(out), "cards;", sum(1 for d in out.values() if d.get("pinfile") and any(r["id"] == "clock" for r in d["roles"]) and any(r["id"] == "led0" for r in d["roles"])), "with a first project"); return out
if __name__ == "__main__": main(sys.argv[1:])
