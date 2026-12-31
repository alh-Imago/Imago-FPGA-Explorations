#!/usr/bin/env python3
"""pinread_v1.py FILE [--json]: reads the pin files the makers' tools write, and says what is in them. Two kinds:
  a CHIP, every pin of it:   Quartus .pin (of any finished build, an empty one too)   AMD's package file (xc...pkg.txt)   package_pins.csv of the open Xilinx tools
  a BOARD, pin and signal:   .xdc  .ucf  .cst  .qsf  .pcf  .lpf  MIG .prj  part0_pins.xml of a Vivado board file
A chip gives {"part", "pins": [{"pin", "name", "kind", "bank", ...}]}, a board {"nets": [{"net", "pin", "level", ...}]}.
kind: io (for signals)  clock-io (a signal pin that can take a clock)  config  transceiver  analog  supply  ground  none (no connection)"""
import json, os, re, sys
class Unread(Exception): pass
def amd_name(n, bank=None):
    """what the name of a pin of a 7-series chip says"""
    m = re.fullmatch(r"IO_L(\d+)([PN])_T(\d)(?:_(.+))?_(\d+)", n)
    if m:
        s = [x for x in (m[4] or "").split("_") if x]; clk = [x for x in s if x in ("MRCC", "SRCC")]; o = dict(kind="clock-io" if clk else "io", pair="%s L%s%s" % (m[5], m[1], m[2])); s = "_".join(x for x in s if x not in clk)
        return dict(o, **({"also": s} if s else {}))
    if re.fullmatch(r"IO_\d+(_.+)?_\d+", n): return dict(kind="io")
    if n.startswith("MGT") and not n.startswith(("MGTAVCC", "MGTAVTT", "MGTVCCAUX")): return dict(kind="transceiver")
    if n.startswith("GND") or n == "MGTAGND": return dict(kind="ground")
    if n.startswith(("VCC", "MGTAVCC", "MGTAVTT", "MGTVCCAUX")): return dict(kind="supply")
    if n == "NC": return dict(kind="none")
    if re.match(r"(VP|VN|DXP|DXN|VREFP|VREFN)_", n): return dict(kind="analog")
    return dict(kind="config")
def quartus(t):
    m = re.search(r'^CHIP\s+"([^"]*)"\s+ASSIGNED TO AN:\s*(\S+)', t, re.M)
    if not m: raise Unread("no line CHIP ... ASSIGNED TO AN")
    P = []; seen = set()
    for l in t[m.end():].splitlines():
        c = [x.strip() for x in l.split(":")]
        if len(c) < 6 or not re.fullmatch(r"[A-Z]{0,2}\d+", c[1]) or c[0].startswith("--"): continue
        n, pin, way, lev, volt, bank = c[:6]; user = c[6] if len(c) > 6 else ""
        if pin in seen: raise Unread("pin %s is there twice" % pin)
        seen.add(pin); u = n.upper()
        if u.startswith("GND") and "*" not in u and "+" not in u: k = "ground"
        elif u.startswith("GND"): k = "io"                                         # GND*, GND+: a free signal pin or clock pin, to be tied to ground in this build
        elif u.startswith(("VCC", "VREF", "GXB_VCC")) or re.match(r"VCC|VREF", u): k = "supply"
        elif u.startswith("GXB") or re.match(r"[14][A-Z]?$", bank) and bank[0] in "14" and "GXB" in u: k = "transceiver"
        elif re.match(r"(NC|DNU)\b", n): k = "none"                               # nCE, nCONFIG and the like are something else
        elif bank == "CSS" or u.startswith("ALTERA_RESERVED"): k = "config"
        else: k = "io"
        d = dict(pin=pin, name=n, kind=k, bank=bank)
        if k in ("io", "config") and not u.startswith(("RESERVED", "GND", "~")): d["used_here"] = dict(way=way, level=lev, fixed=user == "Y")
        P.append(d)
    return dict(what="chip", form="Quartus .pin", part=m[2], of_build=m[1], pins=P, whole=not re.search(r"omitted", t) and any(p["kind"] == "ground" for p in P))
def amd_package(t):
    m = re.search(r"Device/Package\s+(\S+)", t); P = []
    for l in t.splitlines():
        c = l.split()
        if len(c) == 8 and re.fullmatch(r"[A-Z]{1,2}\d+", c[0]): P.append(dict(pin=c[0], name=c[1], bank=c[3] if c[3] != "NA" else "", **amd_name(c[1])))
    n = re.search(r"Total Number of Pins,\s*(\d+)", t)
    return dict(what="chip", form="AMD package file", part=m[1], pins=P, whole=bool(n) and int(n[1]) == len(P))
def vivado(t):
    """what blank_vivado.tcl (add_v1.py) writes: imago-pins,PART then has,THING,NUMBER and pin,PIN,NAME,BANK lines, end,NUMBER OF PINS"""
    L = [l.split(",") for l in t.splitlines()]; P = [dict(pin=l[1], name=l[2], bank=l[3], **amd_name(l[2])) for l in L if l[0] == "pin"]; end = [int(l[1]) for l in L if l[0] == "end"]
    return dict(what="chip", form="blank project, Vivado", part=L[0][1], pins=P, has={l[1]: int(l[2]) for l in L if l[0] == "has"}, whole=end == [len(P)] and len({p["pin"] for p in P}) == len(P))
def prjxray(t, part):
    P = [];
    for l in t.splitlines()[1:]:
        pin, bank, site, tile, name = l.split(","); P.append(dict(pin=pin, name=name, bank=bank, **amd_name(name)))
    return dict(what="chip", form="package_pins.csv of the open tools (no supply and ground pins)", part=part, pins=P, whole=False)
def nets(t, ext):
    N = {}; at = lambda n: N.setdefault(n, dict(net=n)); br = lambda s: s.strip().strip("{}").strip().strip('"')
    if ext == ".xml":
        for m in re.finditer(r"<pin\s[^>]*>", t):
            a = dict(re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', m[0]))
            if "name" not in a or "loc" not in a: raise Unread("a pin without name or place: " + m[0][:90])
            at(a["name"]).update(pin=a["loc"], **({"level": a["iostandard"]} if a.get("iostandard") else {}))
    elif ext == ".prj":
        ctl = -1
        for m in re.finditer(r'<Controller number="(\d+)"|<Pin\s[^>]*>', t):
            if m[1] is not None: ctl = int(m[1]); continue
            a = dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', m[0])); at("c%d_%s" % (max(ctl, 0), a["name"])).update(pin=a["PADName"], **({"level": a["IOSTANDARD"]} if a.get("IOSTANDARD") else {}))
    elif ext == ".ucf":
        for m in re.finditer(r'^\s*NET\s+"([^"]+)"\s+LOC\s*=\s*"?(\w+)"?([^;]*);', t, re.M | re.I): l = re.search(r"IOSTANDARD\s*=\s*(\w+)", m[3], re.I); at(m[1]).update(pin=m[2], **({"level": l[1]} if l else {}))
    elif ext == ".xdc":
        t = re.sub(r"(?m)^\s*#.*$", "", t)
        for m in re.finditer(r"set_property\s+(.+?)\s+\[get_ports\s+(\{[^}]*\}|\S+?)\s*\]", t):
            a, n = m[1].strip(), br(m[2]); q = dict(zip(*[iter(re.sub(r"^-dict\s*\{|\}$", "", a).split())] * 2))
            for k, v in q.items():
                if k == "PACKAGE_PIN": at(n)["pin"] = v
                elif k == "IOSTANDARD": at(n)["level"] = v
    elif ext == ".pcf":                                                                  # one pin under several names is common here: the first is the name, the others are kept beside it
        pins = {}
        for l in t.splitlines():
            w = l.split("#")[0].split()
            if not w or w[0] != "set_io": continue
            q = []; k = 1
            while k < len(w):
                if w[k] in ("-pullup", "-pullup_resistor", "-io_std", "--pullup"): k += 2; continue
                if not w[k].startswith("-"): q.append(w[k])
                k += 1
            if len(q) != 2: raise Unread("a line that is not understood: " + l.strip()[:80])
            if q[1] in pins and pins[q[1]] != q[0]: at(pins[q[1]]).setdefault("also_called", []).append(q[0])
            else: pins[q[1]] = q[0]; at(q[0])["pin"] = q[1]
    elif ext == ".lpf":
        t = re.sub(r"(?m)(#|//).*$", "", t)
        for n, p in re.findall(r'LOCATE\s+COMP\s+"([^"]+)"\s+SITE\s+"([^"]+)"', t, re.I): at(n)["pin"] = p
        for n, a in re.findall(r'IOBUF\s+PORT\s+"([^"]+)"\s+([^;]*);', t, re.I): l = re.search(r"IO_TYPE\s*=\s*(\w+)", a, re.I); l and at(n).update(level=l[1])
    elif ext == ".cst":
        for n, p in re.findall(r'IO_LOC\s+"([^"]+)"\s+([\w,]+)\s*;', t): at(n)["pin"] = p
        for n, a in re.findall(r'IO_PORT\s+"([^"]+)"\s+([^;]*);', t): l = re.search(r"IO_TYPE=(\w+)", a); l and at(n).update(level=l[1])
    elif ext == ".qsf":
        for p, n in re.findall(r"set_location_assignment\s+PIN_(\w+)\s+-to\s+(\S+)", t): at(br(n))["pin"] = p
        for l, n in re.findall(r'set_instance_assignment\s+-name\s+IO_STANDARD\s+"([^"]+)"\s+-to\s+(\S+)', t): at(br(n))["level"] = l
    L = [n for n in N.values() if re.fullmatch(r"[A-Z]{0,2}\d+[A-Z]?(,\d+)?", n.get("pin", ""))]        # MIG writes "No connect" where there is none
    if not L: raise Unread("no signal with a pin in it")
    d = [n["pin"] for n in L]; return dict(what="board", form=ext, nets=L, twice=sorted({p for p in d if d.count(p) > 1}))
def read(path):
    t = open(path, encoding="utf-8", errors="replace").read(); e = os.path.splitext(path)[1].lower()
    if "ASSIGNED TO AN:" in t: return quartus(t)
    if t.startswith("imago-pins,"): return vivado(t)
    if t.lstrip().startswith("Device/Package"): return amd_package(t)
    if t.startswith("pin,bank,site,tile,pin_function"): return prjxray(t, os.path.basename(path).split(".pins")[0] if ".pins" in path else os.path.basename(os.path.dirname(os.path.abspath(path))))
    if e in (".xml", ".prj", ".ucf", ".xdc", ".cst", ".qsf", ".pcf", ".lpf"): return nets(t, e)
    raise Unread("a form that is not known here")
def main(a):
    js = "--json" in a; a = [x for x in a if x != "--json"]
    if len(a) != 1: print(__doc__); return 2
    import signal; signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try: d = read(a[0])
    except (OSError, Unread) as e: print("%s: not read: %s" % (a[0], e)); return 1
    if js: print(json.dumps(d, indent=1)); return 0
    if d["what"] == "chip":
        k = {}; [k.__setitem__(p["kind"], k.get(p["kind"], 0) + 1) for p in d["pins"]]; print("chip %s, from %s: %d pins: %s" % (d["part"], d["form"], len(d["pins"]), ", ".join("%d %s" % (n, x) for x, n in sorted(k.items(), key=lambda x: -x[1]))))
        if not d["whole"]: print("  NOT the whole chip: " + ("supply and ground pins are missing" if not any(p["kind"] == "ground" for p in d["pins"]) else "it does not say that it is complete"))
        u = [p for p in d["pins"] if "used_here" in p and p["kind"] == "io"]
        for p in u[:40]: print("  %-6s %-30s %s%s" % (p["pin"], p["name"], p["used_here"]["level"], "" if p["used_here"]["fixed"] else "   put there by the tool, not by the design: says nothing about the board"))
    else: print("board file %s: %d signals with a pin%s" % (d["form"], len(d["nets"]), "; used twice: " + ", ".join(d["twice"]) if d["twice"] else "")); [print("  %-28s %-6s %s" % (n["net"], n["pin"], n.get("level", ""))) for n in d["nets"][:200]]
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
