#!/usr/bin/env python3
"""add_v1.py: puts a card of your own into the database. Two steps: the chip on it, then the card. No extra packages, but for Gowin chips (pip install apycula msgpack).

  1. the chip, every pin of it
    python3 man/add_v1.py chip PART          PART as the maker's tool writes it: xc7a35tcpg236-1, 10AX066H2F34E2SG, GW1NR-LV9QN88PC6/I5
        Looks in this order: is it here already; the open tools' tables (many AMD 7-series and Gowin chips: nothing to install); else it writes a BLANK PROJECT
        for the maker's tool (Vivado, Quartus) and, if that tool is on this PC, runs it and reads the pin file that comes out.
    python3 man/add_v1.py blank PART         the blank project in any case, also for a chip that is here: then the two are compared (part with speed, as the tool wants it)
    python3 man/add_v1.py file PINFILE       a pin file you have: Quartus .pin of any finished build, AMD's package file, blank_vivado's pins.csv
    python3 man/add_v1.py size CHIP logic 20800 registers 41600 block_ram 50 multipliers 90       what the data sheet says, where the pin file does not
    python3 man/add_v1.py compare PINFILE    holds such a file against the same chip in the database, changes nothing

  2. the card: what is joined to which pin. Most cards come with a file that says so (.xdc, .qsf, .cst, .ucf)
    python3 man/add_v1.py card "My card" --chip CHIP --pins master.xdc --clock clk 100 [--led led0 low]... [--reset rst] [--serial tx rx] [--volts 3.3]
        --clock SIGNAL MHz    --led SIGNAL low|high (which level lights it)    --serial OUT IN (seen from the chip)

    python3 man/add_v1.py list               your own cards and chips           python3 man/add_v1.py remove NAME      takes one out again

Yours are kept in man/own, apart from ours: a git pull never touches them. To pass a card on, send its files."""
import glob, json, lzma, os, re, shutil, subprocess, sys, tempfile, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import chips_v1 as C, man_v1 as M, pinread_v1 as R
XRAY = "https://raw.githubusercontent.com/openXC7/prjxray-db/50b40e3080cbfecf8aaefda49e73617c5d50f18b/"
class No(Exception): pass
def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def order(p): m = re.fullmatch(r"([A-Z]*)(\d+)", p["pin"]); return (len(m[1]), m[1], int(m[2])) if m else (9, p["pin"], 0)
def write(path, d, key=None):
    os.makedirs(os.path.dirname(path), exist_ok=True); d = dict(d); L = d.pop(key) if key else None; t = json.dumps(d, indent=1, ensure_ascii=False)
    if key: t = t[:-2] + ',\n "%s": [\n' % key + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in L) + "\n ]\n}"
    json.loads(t); open(path + ".new", "w").write(t + "\n"); os.replace(path + ".new", path)
def norm(p): return re.sub(r"[^a-z0-9]", "", p.lower())
def core(p):
    """a part without speed and temperature grade: two parts with the same core have the same pins"""
    p = p.lower(); m = re.match(r"(xc7[a-z]\d+t[a-z]?|xc7z\d+[a-z]?)-?\d?[a-z]?-?([a-z]{3}\d+)", p)
    return norm(m[1] + m[2]) if m else norm(p)
def here(part): return next((c for c in C.load("chips").values() if core(part) in (core(c["part"]), core(c.get("vivado_part", "-")))), None)
def store_chip(part, maker, pins, source, has=None, missing="", **more):
    if len(pins) < 4: raise No("only %d pins: that is no whole chip" % len(pins))
    d = [p["pin"] for p in pins]
    if len(set(d)) != len(d): raise No("a pin is there twice")
    if not any(p["kind"] in ("io", "clock-io") for p in pins): raise No("no pin for signals in it")
    id = slug(part); write(M.OWN + "/chips/%s.json" % id, dict(man="3.0", id=id, part=part, maker=maker, **more, has=has or {}, missing=missing, source=source, pins=sorted(pins, key=order)), "pins"); return id
# ---- the open tools' tables
def from_xray(part, get=None):
    m = re.fullmatch(r"(xc7([akzs])\w+?)(-\w+)?", part.lower())
    if not m: return None
    fam = {"a": "artix7", "k": "kintex7", "z": "zynq7", "s": "spartan7"}[m[2]]; get = get or (lambda p: urllib.request.urlopen(XRAY + p, timeout=30).read().decode())
    for g in [m[3]] if m[3] else ["-1", "-2", "-3"]:
        try: t = get("%s/%s%s/package_pins.csv" % (fam, m[1], g))
        except Exception as e:
            if getattr(e, "code", 0) == 404 or isinstance(e, KeyError): continue
            raise No("the open tools' table could not be fetched (%s). Is the PC on the net?" % e)
        P = R.prjxray(t, m[1] + g)["pins"]; return store_chip(m[1] + g, "AMD", P, "openXC7/prjxray-db, " + XRAY.split("/")[-2], missing="supply, ground and the fixed loading pins are not in the table; how much logic it has: not in it either", vivado_part=m[1] + g)
    return None
def from_gowin(part):
    try: import apycula, msgpack
    except ImportError: raise No("for Gowin chips: pip install apycula msgpack")
    for f in sorted(glob.glob(os.path.dirname(apycula.__file__) + "/*.msgpack.xz")):
        D = msgpack.unpackb(lzma.open(f).read(), raw=False, strict_map_key=False, use_list=False); K = {norm(k): k for k in D.get("packages", {})}
        if norm(part) not in K: continue
        part = K[norm(part)]; package, chip, speed = D["packages"][part]; T = D["pinout"][chip][package]; P = []; where = {v[0]: k for k, v in T.items()}; n = lambda l: sum(x in set(D["tile_types"].get(l, ())) for row in D["grid"] for x in row)
        for pin, (loc, fn) in T.items():
            s = "/".join(fn); o = dict(pin=str(pin), name=loc, bank=str(D["pin_bank"].get(loc, "?")), kind="clock-io" if re.search(r"GCLK|PLL\d?_[TC]_IN", s) else "io"); q = where.get(loc[:-1] + {"A": "B", "B": "A"}.get(loc[-1], "?")); q and o.update(pair=str(q)); s and o.update(also=s); P.append(o)
        return store_chip(part, "Gowin", P, "Apicula, %s, chip %s, package %s" % (os.path.basename(f)[:-11], chip, package), has=dict(dict(logic=8 * (n("C") + n("M")), logic_unit="LUT4", block_ram=n("B"), block_ram_unit="blocks of 18 Kbit"), **({} if chip.startswith("GW5") else dict(registers=6 * (n("C") + n("M")), multipliers=4 * n("D")))), missing="supply and ground pins are not in the table")
    return None
# ---- a blank project for the maker's own tool
VIVADO = r'''# blank_vivado.tcl, written by man/add_v1.py: opens the chip %PART% with nothing in it and writes down every pin. Builds nothing, loads nothing.
# Run:  vivado -mode batch -source blank_vivado.tcl          -> pins.csv
set here [file dirname [file normalize [info script]]]
link_design -part %PART%
set f [open $here/pins.csv.new w]
puts $f "imago-pins,%PART%"
foreach {name type} {slices_l SLICEL slices_m SLICEM multipliers DSP48E1 multipliers_e2 DSP48E2 block_ram RAMB36E1 block_ram_e2 RAMB36E2 clock_managers MMCME2_ADV plls PLLE2_ADV} {
    set n [llength [get_sites -quiet -filter "SITE_TYPE == $type"]]
    if {$name eq "block_ram" && $n == 0} { set n [llength [get_sites -quiet RAMB36_*]] }
    if {$n > 0} { puts $f "has,$name,$n" }
}
set n 0
foreach p [lsort -dictionary [get_package_pins]] { puts $f "pin,$p,[get_property PIN_FUNC $p],[get_property BANK $p]"; incr n }
puts $f "end,$n"
close $f
file rename -force $here/pins.csv.new $here/pins.csv
puts "written: $here/pins.csv, $n pins"
exit
'''
QUARTUS = r'''# blank_quartus.tcl, written by man/add_v1.py: an almost empty design for %PART%, only so that Quartus writes its pin file. Do NOT load what it makes into a card.
# Run:  quartus_sh -t blank_quartus.tcl                       -> output_files/blank.pin
cd [file dirname [file normalize [info script]]]
load_package flow
project_new blank -overwrite
set_global_assignment -name DEVICE %PART%
set_global_assignment -name TOP_LEVEL_ENTITY blank
set_global_assignment -name VERILOG_FILE blank.v
set_global_assignment -name PROJECT_OUTPUT_DIRECTORY output_files
set_global_assignment -name RESERVE_ALL_UNUSED_PINS_WEAK_PULLUP "AS INPUT TRI-STATED"
export_assignments
execute_module -tool map
execute_module -tool fit
project_close
'''
VIVADO_AT = "/media/*/*/Xilinx/*/Vivado /media/*/Xilinx/*/Vivado /mnt/*/Xilinx/*/Vivado /opt/Xilinx/*/Vivado /tools/Xilinx/*/Vivado ~/Xilinx/*/Vivado /media/*/*/Xilinx/Vivado/* /opt/Xilinx/Vivado/* /tools/Xilinx/Vivado/* ~/Xilinx/Vivado/*"
QUARTUS_AT = "/media/*/*/*/*/quartus/bin /opt/*/*/quartus/bin ~/*/*/quartus/bin"
def tool_at(q):
    """how the maker's tool is called on this PC: (what stands before the command, where it was found), or None. As vivado() in bridges/picker/builder_v1.py. VIVADO=.../Vivado or QUARTUS=.../quartus/bin say it by hand"""
    n = "quartus_sh" if q else "vivado"; hand = os.environ.get("QUARTUS" if q else "VIVADO")
    if not hand and shutil.which(n): return [], shutil.which(n)
    for p in [hand] if hand else sorted((x for g in os.environ.get("TOOLS_AT", QUARTUS_AT if q else VIVADO_AT).split() for x in glob.glob(os.path.expanduser(g))), reverse=True):   # the newest first
        if q and os.path.exists(p + "/quartus_sh"): return ["env", "PATH=%s:%s" % (p, os.environ["PATH"])], p
        if not q and os.path.exists(p + "/settings64.sh"): return ["bash", "-c", 'source "$0" >/dev/null 2>&1; exec "$@"', p + "/settings64.sh"], p      # settings64.sh needs bash
    return None
def blank(part, run=True):
    q = not re.match(r"xc", part, re.I); d = M.OWN + "/blank/" + slug(part); os.makedirs(d, exist_ok=True); name = "blank_quartus.tcl" if q else "blank_vivado.tcl"; open(d + "/" + name, "w").write((QUARTUS if q else VIVADO).replace("%PART%", part))
    if q: open(d + "/blank.v", "w").write("// nothing to do: one input, one register, one output, so that Quartus has something to place\nmodule blank (input wire a, input wire c, output reg b); always @(posedge c) b <= a; endmodule\n")
    out = d + ("/output_files/blank.pin" if q else "/pins.csv"); tool = tool_at(q); cmd = ["quartus_sh", "-t", name] if q else ["vivado", "-mode", "batch", "-source", name]
    if os.path.exists(out): os.remove(out)
    say = "a blank project is in  %s\n  On the PC with %s:  cd there and run  %s\n  then:  python3 man/add_v1.py %s %s" % (os.path.relpath(d), "Quartus" if q else "Vivado", " ".join(cmd), "compare" if here(part) else "file", os.path.relpath(out))
    if not (tool and run): raise No("%s%s" % ("" if tool else "%s was not found on this PC. Is it on a drive that is not mounted? Open that drive once in the file manager and try again, or say where it is: %s python3 man/add_v1.py ...\n  Else: " % (cmd[0], "QUARTUS=/.../quartus/bin" if q else "VIVADO=/.../Vivado"), say))
    print("running %s on a blank project, some minutes (%s)" % (cmd[0], tool[1]), flush=True); r = subprocess.run(tool[0] + cmd, cwd=d, capture_output=True, text=True)
    if not os.path.exists(out): raise No("%s did not write the pin file. Its last words:\n%s\n%s" % (cmd[0], "\n".join((r.stdout + r.stderr).strip().splitlines()[-8:]), say))
    return from_file(out, part) if not here(part) else compare(out)
def amounts(d, path):
    """what the chip has, if the tool said so"""
    if d["form"].startswith("blank"):
        h = d["has"]; n = h.get("slices_l", 0) + h.get("slices_m", 0); seven = d["part"].lower().startswith("xc7"); o = {k: h[k] for k in ("block_ram", "multipliers", "clock_managers", "plls") if k in h}
        return dict(dict(logic=4 * n, logic_unit="LUT6", registers=8 * n) if n and seven else {}, **o, **({"block_ram_unit": "tiles of 36 Kbit"} if "block_ram" in o else {}))
    o = {}
    for f in glob.glob(os.path.dirname(os.path.abspath(path)) + "/*.fit.summary"):
        t = open(f, errors="replace").read(); num = lambda k: next((int(m[1].replace(",", "")) for m in [re.search(k + r"[^:\n]*:\s*[\d,]+\s*/\s*([\d,]+)", t)] if m), None)
        for k, a in (("logic", "Logic utilization|Total logic elements"), ("block_ram", "Total RAM Blocks"), ("multipliers", "Total DSP Blocks"), ("plls", "Total PLLs")): v = num("(?:%s)" % a); v and o.update({k: v})
        if "logic" in o: o["logic_unit"] = "ALM" if "ALM" in t else "logic elements"
    return o
def from_file(path, want=None):
    d = R.read(path)
    if d["what"] != "chip": raise No("%s says what a CARD has joined to its pins, not what the chip has. It is for step 2: add_v1.py card ... --pins %s" % (os.path.basename(path), path))
    if not d["whole"]: raise No("%s is not a whole pin file: %s" % (os.path.basename(path), "supply and ground pins are missing from it, or it says itself that something was left out"))
    if want and norm(want) != norm(d["part"]): raise No("it is for %s, not for %s" % (d["part"], want))
    maker = "Intel" if d["form"].startswith("Quartus") else "AMD"; P = [{k: v for k, v in p.items() if k != "used_here" and v != ""} for p in d["pins"]]; [p.setdefault("bank", "") for p in P]
    if maker == "Intel":                                                                 # what this build did with a pin says nothing about the chip
        for p, q in zip(P, d["pins"]):
            if "used_here" in q and q["kind"] == "io": p["name"] = "IO"
    return store_chip(d["part"], maker, P, "%s, read by add_v1.py" % d["form"], amounts(d, path))
THINGS = ("logic", "registers", "block_ram", "multipliers", "plls", "clock_managers")
def size(chip, L):
    p = M.OWN + "/chips/%s.json" % slug(chip)
    if not os.path.exists(p): raise No("%s is not one of your own chips. There are: %s" % (chip, ", ".join(x[6:] for x in own() if x.startswith("chips/")) or "none"))
    if not L or len(L) % 2 or any(k not in THINGS for k in L[::2]) or not all(re.fullmatch(r"\d{1,9}", v) for v in L[1::2]): raise No("size CHIP THING NUMBER ..., things are: " + ", ".join(THINGS))
    d = json.load(open(p)); d["has"].update(dict(zip(L[::2], map(int, L[1::2]))), size_from="typed by the user"); write(p, d, "pins")
    for q in glob.glob(M.OWN + "/boards/*.json"):                                        # the cards that have this chip
        b = json.load(open(q))
        if b["chip"].get("file") == d["id"]: b["chip"].update({k: v for k, v in d["has"].items() if k in THINGS[:4]}); write(q, b)
def compare(path):
    d = R.read(path); c = here(d["part"])
    if d["what"] != "chip" or not c: raise No("the database has no such chip to compare with")
    a = {p["pin"]: p for p in d["pins"]}; b = {p["pin"]: p for p in c["pins"]}; bad = ["%s: %s here, %s in the file" % (x, b[x]["name"], a[x]["name"] if x in a else "nothing") for x in b if x not in a or (a[x]["name"] != b[x]["name"] and a[x]["kind"] != b[x]["kind"]) or a[x]["name"] != b[x]["name"] and d["form"] != "Quartus .pin"]
    more = [x for x in a if x not in b]; k = {}; [k.__setitem__(a[x]["kind"], k.get(a[x]["kind"], 0) + 1) for x in more]; h = amounts(d, path); bad += ["%s: %s here, %s in the file" % (x, c["has"][x], h[x]) for x in h if x in c["has"] and c["has"][x] != h[x]]
    print("%s: %d pins in the database, %d in the file; %d differ" % (c["part"], len(b), len(a), len(bad))); print("\n".join("  - " + x for x in bad[:20])) if bad else None; more and print("  only in the file: " + ", ".join("%d %s" % (n, x) for x, n in k.items())); return bool(bad)
# ---- the card
STYLE = dict(Gowin=("cst", dict(format="cst", io="LVCMOS33", clock="PULL_MODE=NONE", out="DRIVE=8", up="PULL_MODE=UP", down="PULL_MODE=DOWN")), AMD=("xdc", dict(format="xdc", up="PULLUP true", down="PULLDOWN true")), Intel=("qsf", dict(format="qsf", up="WEAK_PULL_UP_RESISTOR ON")))
def card(name, chip, pins=None, clock=None, leds=(), reset=None, serial=None, volts=None):
    X = C.load("chips"); c = X.get(slug(chip)) or here(chip)
    if not c: raise No("the chip %s is not in the database yet: python3 man/add_v1.py chip %s" % (chip, chip))
    id = slug(name)
    if not id: raise No("a name is wanted")
    if os.path.exists(H + "/boards/%s.json" % id): raise No("there is a board of that name among ours")
    if not pins: raise No("--pins: the file that says which signal is on which pin (.xdc, .qsf, .cst, .ucf). Without one: write a line for each signal you know, like  set_property PACKAGE_PIN A1 [get_ports clk]  into a file my.xdc")
    d = R.read(pins)
    if d["what"] != "board": raise No("--pins: that file is about a chip, not about a card")
    if d["twice"]: raise No("in %s these pins have two signals: %s. Take out what belongs to another version of the card" % (os.path.basename(pins), ", ".join(d["twice"])))
    N = {n["net"]: n for n in d["nets"]}; lost = [n for n in d["nets"] if n["pin"] not in {p["pin"] for p in c["pins"]}]
    if lost: raise No("%d of %d signals are on pins that %s does not have (%s). Another chip, or another card?" % (len(lost), len(N), c["part"], ", ".join("%s on %s" % (n["net"], n["pin"]) for n in lost[:4])))
    def at(s, what):
        if s not in N: raise No("%s: no signal '%s' in %s. Like it: %s" % (what, s, os.path.basename(pins), ", ".join([x for x in N if s.lower()[:3] in x.lower()][:8]) or ", ".join(list(N)[:8])))
        return N[s]
    if not clock: raise No("--clock SIGNAL MHz: without a clock nothing can be built. Signals that sound like one: %s" % (", ".join(x for x in N if re.search("cl(oc)?k|osc", x, re.I)) or "none"))
    try: hz = round(float(clock[1]) * 1e6)
    except ValueError: raise No("--clock SIGNAL MHz: '%s' is no number" % clock[1])
    if not 1e4 <= hz <= 2e9: raise No("--clock: %s MHz?" % clock[1])
    t = "said by the user"; lv = at(clock[0], "--clock").get("level", ""); m = re.search(r"(\d)(\d)$|(\d\.\d)", lv)
    roles = [dict(id="clock", pin=N[clock[0]]["pin"], dir="in", hz=hz, trust=t)]
    for i, (s, l) in enumerate(leds):
        if l not in ("low", "high"): raise No("--led %s: which level lights it, low or high?" % s)
        roles.append(dict(id="led%d" % i, pin=at(s, "--led")["pin"], dir="out", lit=l, trust=t))
    if reset: roles.append(dict(id="button1", pin=at(reset, "--reset")["pin"], dir="in", also="reset", trust=t))
    if serial: roles += [dict(id="uart_tx", pin=at(serial[0], "--serial")["pin"], dir="out", trust=t), dict(id="uart_rx", pin=at(serial[1], "--serial")["pin"], dir="in", trust=t)]
    v = volts or (float(m[3]) if m and m[3] else int(m[1] + m[2]) / 10 if m else None)
    if not v: raise No("--volts: the file does not say at which level the signals work (3.3, 2.5, 1.8 ...)")
    f, style = STYLE[c["maker"]]; style = dict(style); f == "xdc" and style.update(io=lv or "LVCMOS%d" % round(v * 10))
    if f == "qsf": style["family"] = "?"
    h = c["has"]; b = dict(man="3.0", id=id, short=name, name=name, kind="fpga board", have="added by the user", own=True, usb=[], io=dict(volts=v, stands=v, trust=t if volts else "the level of the clock in " + os.path.basename(pins)), chip=dict(part=c["part"], file=c["id"], maker=c["maker"], **{k: h[k] for k in ("logic", "logic_unit", "registers", "block_ram", "block_ram_unit", "multipliers") if k in h}, trust="man/chips or man/own/chips"),
        roles=roles, pinfile=style, tools=dict(build={"AMD": "Vivado, part " + c.get("vivado_part", c["part"]), "Intel": "Intel Quartus", "Gowin": "yosys synth_gowin, nextpnr-himbaechel, gowin_pack (open)"}[c["maker"]], device=c["part"], load="not known"), hold="no pins to wire described", numbers_printed=False, rows=[], cautions=["Added by its user: nothing of it has been tried by us."], trust=dict(rows="none described", places_seen="none"), sources=[os.path.basename(pins)])
    n = dict(man="3.0", board=id, chip=c["id"], note="Read from %s." % os.path.basename(pins), groups={}, sources=[os.path.basename(pins)], nets=[dict(net=x["net"], pin=x["pin"], group=re.split(r"[\[_\d]", x["net"].lower())[0] or "other", **({"level": x["level"]} if x.get("level") else {}), trust="the card's file, not tried") for x in d["nets"]])
    bad = C.check({id: C.Board(b, X, {id: n})})[0]
    if bad: raise No("this does not fit the chip:\n  - " + "\n  - ".join(bad[:10]))
    write(M.OWN + "/boards/%s.json" % id, b); write(M.OWN + "/nets/%s.json" % id, n, "nets"); return id
def own(): return [os.path.relpath(p, M.OWN)[:-5] for d in ("boards", "chips") for p in sorted(glob.glob(M.OWN + "/%s/*.json" % d))]
def take(a, k, n):
    """--key and its n values out of the arguments"""
    if k not in a: return None
    i = a.index(k); v = a[i + 1:i + 1 + n]
    if len(v) < n or any(x.startswith("--") for x in v): raise No("%s wants %d value%s" % (k, n, "" if n == 1 else "s"))
    del a[i:i + 1 + n]; return v[0] if n == 1 else v
def main(a):
    if not a or a[0] not in ("chip", "blank", "file", "size", "compare", "card", "list", "remove") or (a[0] != "list" and len(a) < 2): print(__doc__); return 2
    w, a = a[0], list(a[1:]); see = lambda id: print("in the database: chip %s, %d pins" % (id, len(C.load("chips")[id]["pins"])))
    if w == "chip":
        c = here(a[0])
        if c: print("here already: %s (%d pins), as %s" % (c["part"], len(c["pins"]), c["id"])); return 0
        if not re.fullmatch(r"[\w/.-]{5,40}", a[0]): raise No("that is no name of a chip")
        id = from_gowin(a[0]) if a[0].lower().startswith("gw") else from_xray(a[0]) if a[0].lower().startswith("xc7") else None
        if not id and a[0].lower().startswith("gw"): raise No("%s is not in the open tools' tables. The name has to be whole, with package and speed, as printed on the chip" % a[0])
        if not id: print("the open tools have no table for %s" % a[0])
        see(id or blank(a[0]))
    elif w == "blank":
        if not re.fullmatch(r"[\w/.-]{5,40}", a[0]): raise No("that is no name of a chip")
        x = blank(a[0])
        if isinstance(x, bool): return x
        see(x)
    elif w == "file": see(from_file(a[0]))
    elif w == "size": size(a[0], a[1:]); print("noted")
    elif w == "compare": return compare(a[0])
    elif w == "card":
        L = []; o = {k: take(a, "--" + k, n) for k, n in (("chip", 1), ("pins", 1), ("clock", 2), ("reset", 1), ("serial", 2), ("volts", 1))}
        while "--led" in a: L.append(take(a, "--led", 2))
        if len(a) != 1 or not o["chip"]: raise No("not understood: %s" % " ".join(a[1:]) if len(a) > 1 else "--chip is wanted")
        try: v = float(o["volts"]) if o["volts"] else None
        except ValueError: raise No("--volts: a number is wanted")
        id = card(a[0], o["chip"], o["pins"], o["clock"], L, o["reset"], o["serial"], v); print("in the database: %s\n  look at it:   python3 man/chips_v1.py %s\n  try it first: python3 man/man_v1.py target %s blink     (pin file of a design that only blinks the lights)" % (a[0], id, id))
    elif w == "list": print("\n".join(own()) or "nothing of your own yet")
    else:
        p = [x for x in own() if x.split("/")[1] == slug(a[0])]
        if not p: raise No("nothing of your own is called that. There is: " + (", ".join(own()) or "nothing"))
        for x in p:
            u = [k for k, b in M.things().items() if b.get("chip", {}).get("file") == slug(a[0])] if x.startswith("chips/") else []
            if u: raise No("the chip is still used by: " + ", ".join(u))
            os.remove(M.OWN + "/%s.json" % x); x.startswith("boards/") and os.path.exists(M.OWN + "/nets/%s.json" % slug(a[0])) and os.remove(M.OWN + "/nets/%s.json" % slug(a[0])); print("taken out: " + x)
    return 0
if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except (No, R.Unread, OSError) as e: print("Not done: %s" % e); sys.exit(1)
