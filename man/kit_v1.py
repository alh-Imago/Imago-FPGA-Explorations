#!/usr/bin/env python3
"""kit_v1.py CARD [--out FOLDER]: everything the database knows of a card, as one page to read, and a first project that builds for it. For our cards and for those you put in (add_v1.py). No extra packages.
    python3 man/kit_v1.py tang          -> man/kits/tang-nano-20k/
        SHEET.html      the card on one page: the chip and what it has, clocks, lights, supply and levels, every pin with its place, every signal, what fits in it, how to build and load, what to look out for, and how sure all of that is
        board.vh        clock, polarity and number of the lights, for your Verilog
        signals.*       the pin file lines of every signal known, each switched off: take what you need
        blink.v, blink.*, build.sh, load.sh     a first project: the lights count the seconds
What is not known is written as not known. The project is made only if the card has a clock and a light."""
import html, json, os, re, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import chips_v1 as C, costs_v1 as K, man_v1 as M
E = lambda s: html.escape(str(s)); n_ = lambda v: format(v, ",") if isinstance(v, int) else "not known"
CSS = """:root{--p:#fff;--i:#1c2126;--s:#5a646e;--l:#d9dee3;--k:#f3f5f7;--w:#8a4b00;--wb:#fff4e2}@media(prefers-color-scheme:dark){:root{--p:#15191d;--i:#e6eaee;--s:#9aa5b0;--l:#323a42;--k:#1e242a;--w:#ffc680;--wb:#33260f}}
*{box-sizing:border-box}body{margin:0 auto;max-width:980px;padding:28px 20px 60px;background:var(--p);color:var(--i);font:16px/1.5 system-ui,sans-serif}h1{font-size:28px;line-height:1.2;margin:0 0 4px}h2{font-size:19px;margin:34px 0 8px;padding-top:12px;border-top:1px solid var(--l)}p{margin:6px 0;max-width:75ch}.s{color:var(--s);font-size:14px}
.t{overflow-x:auto}table{border-collapse:collapse;font-size:14px;min-width:50%}td,th{text-align:left;padding:5px 14px 5px 0;border-bottom:1px solid var(--l);vertical-align:top}th{color:var(--s);font-weight:600}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}.rows{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px}
code,pre{font:13px/1.5 ui-monospace,Consolas,monospace;background:var(--k);border-radius:4px}code{padding:1px 5px}pre{padding:12px;overflow-x:auto}.w{background:var(--wb);color:var(--w);border-radius:6px;padding:10px 14px}.w ul{margin:0;padding-left:18px}summary{cursor:pointer;padding:6px 0;font-weight:600}td.supply{color:var(--w);font-weight:600}@media print{details>*{display:block}}"""
def table(head, rows, num=()): return '<div class="t"><table><tr>%s</tr>%s</table></div>' % ("".join('<th%s>%s</th>' % (' class="n"' if i in num else "", E(h)) for i, h in enumerate(head)), "".join("<tr>%s</tr>" % "".join('<td%s>%s</td>' % (' class="n"' if i in num else ' class="supply"' if isinstance(c, tuple) else "", E(c[0] if isinstance(c, tuple) else c)) for i, c in enumerate(r)) for r in rows))
def fits(b):
    """a few designs of ours, in percent of the chip"""
    if K.chip_of(b) is None or not b["chip"].get("logic") or b["chip"].get("maker") not in ("Gowin", "AMD") or b["chip"].get("logic_unit") not in ("LUT4", "LUT6"): return []
    L = [("two lines at once: Modbus and GPS in, report to the PC (build rw4)", ["modbus_in", "modbus_ask", "gps_in", "2xuart_rx", "two_in", "monitor_rw4"]), ("wirefab 4 x 4", ["wirefab:4x4k6"]), ("wirefab 8 x 8, 19 ends", ["wirefab:8x8"]), ("wirefab 16 x 16, 19 ends", ["wirefab:16x16"]), ("S-Core 2 x 8, two units", ["s-core:2x8x2"]), ("S-Core 4 x 16", ["s-core:4x16"])]; o = []
    for t, x in L:
        try: _, T, have, p, say = K.fit(b, x); o.append((t, n_(T["logic"]), "%.0f %%" % p["logic"] if p["logic"] >= 1 else "under 1 %", say))
        except SystemExit: pass
    return o
def sheet(s, files):
    b = s.b; c = b["chip"]; h = s.chip["has"] if s.chip else {k: c[k] for k in c if k in ("logic", "logic_unit", "registers", "block_ram", "block_ram_unit", "multipliers") and c[k] is not None}; T = b["tools"]; o = []; add = o.append
    own = b.get("own"); add("<h1>%s</h1><p class=\"s\">%s, %s. Written by man/kit_v1.py on %s from the MAN database.</p>" % (E(b["name"]), E(c["part"]), E(c["maker"]), time.strftime("%d %B %Y")))
    if b.get("gathered"): add('<div class="w">Gathered from a published description. We have not tried this card: compare it with the card and its papers before you wire or load anything.</div><p></p>')
    if b.get("cautions"): add('<div class="w"><ul>%s</ul></div>' % "".join("<li>%s</li>" % E(x) for x in b["cautions"]))
    names = dict(logic="logic cells (%s)" % h.get("logic_unit", "?"), registers="registers", block_ram="block RAM (%s)" % h.get("block_ram_unit", "blocks"), multipliers="multipliers", clock_managers="clock managers", plls="PLLs", transceivers="fast transceivers", pcie_blocks="PCIe blocks", slices="slices", slices_with_ram="of these can be small RAM", jtag_chains="JTAG chains for the design", clock_nets="clock nets")
    add("<h2>What the chip has</h2>" + table(("", "how many"), [(v, n_(h.get(k))) for k, v in names.items() if k in h or k in ("logic", "registers", "block_ram", "multipliers")], (1,)))
    if c.get("ram_on_board"): add("<p>Also on the card: %s.</p>" % E(c["ram_on_board"]))
    if s.pins: q = {}; [q.__setitem__(p["kind"], q.get(p["kind"], 0) + 1) for p in s.pins.values()]; add('<p class="s">Pins in the database: %s. %s.</p>' % (", ".join("%d %s" % (v, {"io": "for signals", "clock-io": "for signals or clocks"}.get(k, k)) for k, v in q.items()), E((lambda x: x[:1].upper() + x[1:])(s.chip.get("missing", "")))))
    f = fits(b)
    if f: add("<h2>What fits</h2>" + table(("", "logic cells", "of the chip", ""), f, (1, 2)) + '<p class="s">Estimates from blocks measured alone; see man/README.md. Another list: <code>python3 man/costs_v1.py fit %s ...</code></p>' % E(b["id"]))
    add("<h2>On the card</h2>" + table(("", "pin", "", "how sure"), [(r["id"], r["pin"] + (" (%s)" % M.where(*M.places(b, r["pin"])[0]) if M.places(b, r["pin"]) else ""), "%g MHz" % (r["hz"] / 1e6) if "hz" in r else "; ".join(x for x in (("lit = " + r["lit"]) if "lit" in r else "", {"in": "into the chip", "out": "out of the chip", "both": "both ways"}.get(r["dir"], r["dir"]), r.get("also", "")) if x), r["trust"]) for r in b.get("roles", [])]))
    add("<p>Signals work at <b>%s</b>; a pin stands up to %s. <span class=\"s\">(%s)</span></p>" % (tuple("%s V" % x if x else "a level that is not known" for x in (b["io"]["volts"], b["io"]["stands"])) + (E(b["io"]["trust"]),)))
    if b.get("usb"): add("<p>USB: %s.</p>" % "; ".join("%s, %s" % (E(u["id"]), E(u["what"])) for u in b["usb"]))
    if b["rows"]:
        add("<h2>Pins to wire</h2><p>Hold it: %s. Numbers printed on the card: %s.</p><div class=\"rows\">" % (E(b["hold"]), {True: "yes", False: "no, count"}.get(b.get("numbers_printed"), E(b.get("numbers_printed")))))
        for r in b["rows"]: add("<div><p><b>%s</b>, %s</p>%s</div>" % (E(r["name"]), E(r["count"]), table(("place", "pin", ""), [(p["n"], ("%s: %.1f V" % (p["pin"], p["volts"]),) if "volts" in p else p["pin"], "; ".join(x for x in ({"io": "", "ground": ""}.get(p["kind"], p["kind"]), p.get("also", ""), "worked in " + p["seen"] if "seen" in p else "") if x)) for p in r["pins"]], (0,)))) 
        add("</div>")
    N = s.nets.get("nets", [])
    if N:
        add("<h2>Every signal the card's files name</h2><p>%s</p>" % E(s.nets.get("note", "")))
        for g in dict.fromkeys(x["group"] for x in N): L = [x for x in N if x["group"] == g]; add("<details%s><summary>%s (%d)</summary>%s%s</details>" % (" open" if len(L) < 9 else "", E(g), len(L), "<p>%s</p>" % E(s.nets["groups"][g]) if g in s.nets.get("groups", {}) else "", table(("signal", "pin", "level", "the chip calls it", "how sure"), [(" / ".join([x["net"]] + x.get("also_called", [])), x["pin"], x.get("level", ""), s.pins.get(x["pin"], {}).get("name", ""), x["trust"]) for x in L])))
    if s.pins and s.unknown():
        v = {}; [v.setdefault(p["bank"], []).append(p["pin"]) for p in s.unknown()]; add("<h2>Signal pins nothing is known of</h2><p>Not the same as free: the card may use them.</p><details><summary>%d pins</summary>%s</details>" % (len(s.unknown()), table(("bank", "pins"), [(k, " ".join(L)) for k, L in v.items()])))
    add("<h2>How to build and load</h2>" + table(("", ""), [("build", T["build"]), ("load", T["load"])] + ([("", T["note"])] if "note" in T else []))); add("<p>In this folder: %s</p>" % ", ".join("<code>%s</code>" % E(x) for x in files))
    if "build.sh" in files: add("<pre>bash build.sh        # builds the first project: the lights count the seconds\n%s</pre>" % ("bash load.sh         # loads it into the card" if "load.sh" in files else "# loading: with the maker's tool; how, is not known here"))
    add("<h2>How sure</h2>" + table(("", ""), [(k.replace("_", " "), v) for k, v in b.get("trust", {}).items()] + [("the chip", c.get("trust", "") + (". " + s.chip["source"] if s.chip else ""))]) + "<p class=\"s\">From: %s</p>" % "; ".join(E(x) for x in b.get("sources", []) + s.nets.get("sources", [])))
    return '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head><body>%s</body></html>\n' % (E(b["name"]), CSS, "\n".join(o))
BLINK = """// blink.v: a first project for %s: the lights count the seconds. Clock and polarity come from board.vh, the pins from %s.
`include "board.vh"
module blink #(parameter N = %d) (input wire CLK, output wire [N-1:0] LED);
    reg [31:0] t = 0; reg [N-1:0] n = 0;
    always @(posedge CLK) if (t == `CLOCK_HZ - 1) begin t <= 0; n <= n + 1'b1; end else t <= t + 1'b1;
    assign LED = `LED_ON ? n : ~n;
endmodule
"""
HEAD = "#!/bin/bash\n# %s: written by man/kit_v1.py for %s\ncd \"$(dirname \"$0\")\" || exit 1\n"
OPEN = "find_() { for x in \"$@\"; do command -v \"$x\" >/dev/null && { echo \"$x\"; return; }; done; echo \"not found: $1\" >&2; exit 1; }\nmkdir -p out; rm -f %s\n"
VIV = """# build.tcl: the .bit is written ONLY if everything is routed and the timing is met
set_param general.maxThreads 4
read_verilog blink.v
read_xdc blink.xdc
synth_design -top blink -part %s -include_dirs [list .]
opt_design
place_design
route_design
report_utilization -file out/utilization.txt
report_timing_summary -file out/timing.txt
set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]; set whs [get_property SLACK [get_timing_paths -max_paths 1 -hold]]
set un [llength [get_nets -hier -filter {ROUTE_STATUS == UNROUTED}]]
puts "WNS $wns  WHS $whs  not routed $un"
if {$wns eq "" || $whs eq "" || $wns < 0 || $whs < 0 || $un > 0} { puts "TIMING NOT MET: no bitstream. Do not load anything."; exit 2 }
write_bitstream -force out/blink.bit
puts "timing met: out/blink.bit"
"""
QUA = """# build.tcl for quartus_sh -t
cd [file dirname [file normalize [info script]]]
load_package flow
project_new blink -overwrite
source blink.qsf
set_global_assignment -name TOP_LEVEL_ENTITY blink
set_global_assignment -name VERILOG_FILE blink.v
set_global_assignment -name SDC_FILE blink.sdc
set_global_assignment -name PROJECT_OUTPUT_DIRECTORY out
execute_flow -compile
project_close
"""
def no_small_ram(b):
    """Gowin chips on which the open tools have no RAM made of logic cells (GW1N-1/2/4: the chip has none; GW5A-25: the tools do not know it): such memories become registers, which takes much more"""
    return bool(re.match(r"GW1N(S|R|SR)?-[LU]V(1|1P5|2|4)C?[A-Z]|GW5A-LV25", b["tools"].get("device") or ""))
def build_for(b, chip, name, files, hz=None):
    """build() for a project of another name with several files; hz: the clock of the design, if it is not the card's"""
    s, made, more = build(b, chip, hz); top = name + "_top"
    def f(t): return t.replace("read_verilog -I. blink.v;", "read_verilog -sv -I. %s; hierarchy -top %s;" % (" ".join(files), top)).replace("read_verilog blink.v", "read_verilog -sv {%s}" % " ".join(files)).replace("set_global_assignment -name VERILOG_FILE blink.v", "\n".join("set_global_assignment -name SYSTEMVERILOG_FILE " + x for x in files)).replace("-top blink", "-top " + top).replace("TOP_LEVEL_ENTITY blink", "TOP_LEVEL_ENTITY " + top).replace("blink", name)
    return f(s), f(made), {f(k): f(t) for k, t in more.items()}
def build(b, chip, slower=None):
    """(build script, name of what comes out, other files)"""
    f = b["pinfile"]["format"]; hz = M.role(b, "clock")["hz"]; mhz = "%g" % ((slower or hz) / 1e6); name = b["name"]; h = HEAD % ("build.sh", name)
    fam = (chip or {}).get("tool_family"); five = (fam or "").startswith("GW5")                 # on these chips the lights often sit on loading pins, which have to be let go
    if f == "cst": return h + OPEN % "out/blink.fs" + "yosys -q -p 'read_verilog -I. blink.v; synth_gowin -top blink -nowidelut%s -json out/blink.json' || exit 1\nPNR=$(find_ nextpnr-himbaechel nextpnr-himbaechel-gowin yowasp-nextpnr-himbaechel-gowin) || exit 1\n\"$PNR\" --device '%s' %s--vopt cst=blink.cst --json out/blink.json --write out/pnr.json --freq %s > out/pnr.log 2>&1 || { grep ERROR out/pnr.log; exit 1; }\ngrep -E '(LUT4|DFF|BSRAM|ICESTORM_LC|ICESTORM_RAM|TRELLIS_COMB|TRELLIS_FF|DP16KD):' out/pnr.log | head -3 | sed 's/^Info: *//'\nW=$(grep -n '' out/pnr.log | grep 'Max frequency' | tail -$(grep 'Max frequency' out/pnr.log | sed 's/:.*//;s/.*clock//' | sort -u | grep -c .) | sed 's/^[0-9]*:Info: *//'); echo \"$W\"; case \"$W\" in *FAIL*) echo 'timing not met: nothing to load'; exit 1;; *PASS*) ;; *) echo 'no timing in the log: nothing to load'; exit 1;; esac\ngowin_pack %s-d '%s' -o out/blink.fs out/pnr.json && echo 'made: out/blink.fs'\n" % (" -nolutram" if no_small_ram(b) else "", b["tools"]["device"], ("--vopt family=%s " % fam if fam else "") + ("--vopt sspi_as_gpio " if five else ""), mhz, "--sspi_as_gpio " if five else "", fam or b["tools"]["device"]), "out/blink.fs", {}
    if f in ("pcf", "lpf"):
        ice = f == "pcf"; x = dict(s="ice40" if ice else "ecp5", d=chip["tool_device"], k=chip["tool_package"], f=f, m=mhz, o="asc" if ice else "config", w="--asc" if ice else "--textcfg", p="icepack out/blink.asc out/blink.bin" if ice else "ecppack out/blink.config out/blink.bit", e="bin" if ice else "bit", c="--pcf" if ice else "--lpf")
        return h + (OPEN % "out/blink.%(e)s") % x + ("yosys -q -p 'read_verilog -I. blink.v; synth_%(s)s -top blink -json out/blink.json' || exit 1\nPNR=$(find_ nextpnr-%(s)s yowasp-nextpnr-%(s)s) || exit 1\n\"$PNR\" --%(d)s --package %(k)s %(c)s blink.%(f)s --json out/blink.json %(w)s out/blink.%(o)s --freq %(m)s > out/pnr.log 2>&1 || { grep ERROR out/pnr.log; exit 1; }\ngrep -E '(LUT4|DFF|BSRAM|ICESTORM_LC|ICESTORM_RAM|TRELLIS_COMB|TRELLIS_FF|DP16KD):' out/pnr.log | head -3 | sed 's/^Info: *//'\nW=$(grep -n '' out/pnr.log | grep 'Max frequency' | tail -$(grep 'Max frequency' out/pnr.log | sed 's/:.*//;s/.*clock//' | sort -u | grep -c .) | sed 's/^[0-9]*:Info: *//'); echo \"$W\"; case \"$W\" in *FAIL*) echo 'timing not met: nothing to load'; exit 1;; *PASS*) ;; *) echo 'no timing in the log: nothing to load'; exit 1;; esac\n%(p)s && echo 'made: out/blink.%(e)s'\n") % x, "out/blink." + x["e"], {}
    if f == "xdc": return h + "mkdir -p out; rm -f out/blink.bit\ncommand -v vivado >/dev/null || for s in ${VIVADO:+\"$VIVADO/settings64.sh\"} /media/*/*/Xilinx/*/Vivado/settings64.sh /opt/Xilinx/*/Vivado/settings64.sh /tools/Xilinx/*/Vivado/settings64.sh /opt/Xilinx/Vivado/*/settings64.sh /tools/Xilinx/Vivado/*/settings64.sh; do [ -f \"$s\" ] && source \"$s\"; done\ncommand -v vivado >/dev/null || { echo 'Vivado was not found. Is its drive mounted? Or say where: VIVADO=/.../Vivado bash build.sh'; exit 1; }\nvivado -mode batch -nojournal -log out/vivado.log -source build.tcl > /dev/null; grep -E '^ERROR|^WNS|^TIMING|^timing' out/vivado.log\n[ -f out/blink.bit ]\n", "out/blink.bit", {"build.tcl": VIV % (chip or {}).get("vivado_part", b["tools"]["build"].split("part ")[-1])}
    return h + "mkdir -p out\ncommand -v quartus_sh >/dev/null || { echo 'quartus_sh was not found: put .../quartus/bin into the path'; exit 1; }\nquartus_sh -t build.tcl\n", "out/blink.sof", {"build.tcl": QUA, "blink.sdc": "create_clock -period %.3f -name CLK [get_ports CLK]\n" % (1e9 / hz)}
def signals(s):
    f = s.b["pinfile"]["format"]; h = "//" if f == "cst" else "#"; o = ["%s Every signal the database knows of on %s, each switched off with %s: take what you need." % (h, s.b["name"], h)]
    for g in dict.fromkeys(x["group"] for x in s.nets.get("nets", [])):
        o += ["", "%s ---- %s%s" % (h, g, ": " + s.nets["groups"][g] if g in s.nets.get("groups", {}) else "")]
        for x in s.nets["nets"]:
            if x["group"] == g: n, p, l = x["net"], x["pin"], x.get("level"); o.append("%s " % h + {"cst": 'IO_LOC "%s" %s;' % (n, p), "pcf": "set_io %s %s" % (n, p), "lpf": 'LOCATE COMP "%s" SITE "%s";%s' % (n, p, ' IOBUF PORT "%s" IO_TYPE=%s;' % (n, l) if l else ""), "xdc": "set_property -dict {PACKAGE_PIN %s%s} [get_ports {%s}]" % (p, " IOSTANDARD " + l if l else "", n), "qsf": "set_location_assignment PIN_%s -to %s" % (p, n)}[f])
    return "\n".join(o) + "\n"
def make(name, out=None):
    s = C.one(name); b = s.b; out = out or H + "/kits/" + b["id"]; F = {}; e = (b.get("pinfile") or {}).get("format"); why = None
    if os.path.isdir(out) and os.listdir(out) and not os.path.exists(out + "/SHEET.html"): raise SystemExit("%s is there and was not made by this program: not touched" % out)
    leds = [r for r in b.get("roles", []) if r["id"].startswith("led") and not r["trust"].startswith("NOT")]; clock = M.role(b, "clock")
    if not e: why = "no way to write a pin file for %s chips from here yet" % b["chip"]["maker"]
    elif clock and leds:
        leds = [r for r in leds if r["lit"] == leds[0]["lit"]][:8]
        n = len(leds); F["board.vh"] = M.header(b) + "\n"; t, bad = M.pinfile(b, [["CLK", "clock"]] + [["LED[%d]" % i if n > 1 or e not in ("pcf", "cst") else "LED", r["id"]] for i, r in enumerate(leds)], "blink")
        if bad: raise SystemExit("\n".join(bad))
        if len({r["lit"] for r in leds}) > 1: why = "its lights are not all lit by the same level"
        else:
            F["blink.v"] = BLINK % (b["name"], "blink." + e, n); F["blink." + e] = t + "\n"; F["build.sh"], made, more = build(b, s.chip or b["chip"]); F.update(more); load = b["tools"].get("load", "")
            if re.search(r"\bFILE\.\w+$", load):
                w = b["tools"].get("load_with"); cmd = re.sub(r"FILE\.\w+$", made, load); F["load.sh"] = HEAD % ("load.sh", b["name"]) + ("# %s\n" % b["tools"]["note"] if "note" in b["tools"] else "") + "[ -f %s ] || { echo 'nothing built yet: bash build.sh'; exit 1; }\n" % made + ("command -v %s >/dev/null && exec %s %s\n" % (w.split()[0], w, cmd) if w else "") + cmd + "\n"
    else: why = "no %s of it is known for sure" % ("clock" if not clock else "light")
    if s.nets.get("nets") and e: F["signals." + e] = signals(s)
    F["SHEET.html"] = sheet(s, sorted(list(F) + ["SHEET.html"])); os.makedirs(out, exist_ok=True)
    for f, t in F.items(): open(out + "/" + f, "w").write(t)
    return s, out, F, why
def main(a):
    out = None
    if "--out" in a: i = a.index("--out"); out = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: print(__doc__); return 2
    s, out, F, why = make(a[0], out); q = os.path.relpath(out); print("%s: %s\n  read:   %s/SHEET.html" % (s.b["name"], ", ".join(sorted(F)), q)); print("  build:  bash %s/build.sh%s" % (q, "    then  bash %s/load.sh" % q if "load.sh" in F else "") if "build.sh" in F else "  no first project: " + why); return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
