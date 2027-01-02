#!/usr/bin/env python3
"""gen_lines_v2.py DESIGN.json [--out FOLDER]: from a description of real lines to a folder that can be built and loaded: Verilog, pin file, build script, wiring, a sketch for an ESP32 that plays the devices, and the program that watches.
    python3 front/gen_lines_v2.py front/designs/two_lines.json          -> front/made/two_lines/
    python3 front/gen_lines_v2.py front/designs/two_lines.json --check  only says whether it can be done
Version 1 could do it for the Tang only; this one for every card of the MAN files that has a clock, a serial line to the PC, a light, 3.3 V pins to wire, and a chip we can write a pin file for. Tried on the board: the Tang.
What it can do now: one or two lines, each a Modbus RTU line (the board asks, 1 to 16 readings in all) or a GPS (one, standard NMEA text). The description is explained in front/README.md.
It refuses what can not work and says why. Everything left out of the description gets a value, which is written into the folder's design.json."""
import copy, json, math, os, re, shutil, sys, zlib
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(H + "/.."); sys.path.insert(0, R + "/man"); import costs_v1, kit_v1, man_v1
RW4 = R + "/bridges/builds/rw4/"; ALWAYS = [H + "/rtl/wf_report_v1.v", RW4 + "rtl/wf_two_in_v1.v", RW4 + "rtl/board_uart_rx.v", RW4 + "rtl/board_uart_tx.v"]
BLOCKS = dict(modbus=[H + "/rtl/wf_modbus_poll_v1.v", H + "/rtl/wf_modbus_rx_v3.v", RW4 + "rtl/wf_modbus_ask_v1.v"], gps=[RW4 + "rtl/wf_gps_rx_v1.v"])
BAUDS = dict(modbus=(2400, 4800, 9600, 19200, 38400, 57600, 115200), gps=(4800, 9600, 19200, 38400, 57600, 115200)); USB, FAST = 115200, 1000000        # the report to the PC: 115200 has run (rw1 to rw4). The other is taken only when a design needs it, and has not been tried on the board
PLAYER = "esp32-38pin-cp2102"; PLAY = [dict(tx="IO17", rx="IO16", talk="IO21"), dict(tx="IO19", rx="IO18", talk="IO22")]; PLAY_GPS = "IO4"; PLAY_HEAR = "IO23"; PLAY_SERVO = ["IO27", "IO26"]; ANALOG = ("IO32", "IO33", "IO34", "IO35", "IO36", "IO39")
KEYS = dict(design={"name", "what", "board", "lines"}, modbus={"name", "protocol", "baud", "every_ms", "late_ms", "pins", "through", "readings"}, gps={"name", "protocol", "baud", "pins", "through"}, reading={"name", "address", "function", "register", "registers", "channel", "places", "unit", "signed", "esp"})
class No(Exception): pass
def lead_ms(baud): return max(57.6 / baud * 1000, 2.25)              # the line held at rest before a request: 3 ms at 19200, as in rw2 and rw4
def gap_ms(baud): return max(35 / baud * 1000, 1.75)                 # silence that ends a frame: 3.5 characters, and never below 1.75 ms (Modbus)
def design_hz(b, lines=1):
    """the clock of the design: the card's, halved until it is slow enough. The slowest of our blocks reach 48 MHz on a small Gowin chip; on the iCE40 UltraPlus only 14 MHz with one line, and just under 12 with two"""
    hz = man_v1.role(b, "clock")["hz"]; n = 0; most = 30e6 if "up5k" not in (b["chip"].get("part") or "").lower() else 13e6 if lines == 1 else 10e6
    while hz / 2 ** n > most: n += 1
    return hz / 2 ** n, n
def why_not(b):
    """why this card can not take such a design, or None"""
    if not b.get("pinfile"): return "no way to write a pin file for its chip yet"
    c = man_v1.role(b, "clock")
    if not c: return "its clock comes in as a pair, or is not known"
    if str(b["tools"].get("device")).startswith("GW5AST"): return "the open tools do not get its clock right yet"
    if not man_v1.role(b, "uart_tx"): return "no serial line to the PC is known on it"
    if not man_v1.role(b, "led0") or man_v1.role(b, "led0")["trust"].startswith("NOT"): return "no light is known on it"
    if not lights(b): return "its light sits on the serial line to the PC"
    if b["io"]["volts"] != 3.3: return "its signals are not at 3.3 V, which the devices and modules want" if b["io"]["volts"] else "the level of its signals is not known"
    if c["hz"] < 10e6: return "its clock is too slow (%g MHz)" % (c["hz"] / 1e6)
    if len(free_pins(b)[0]) < 1: return "no free pins to wire are known on it"
def taken(b): return {n["pin"]: n["net"] for n in b.get("signals", {}).get("nets", [])}
def free_pins(b):
    """pins for signals that nothing else on the board uses: first those that have worked, last those the board's file wants kept"""
    keep = set(re.findall(r"\d+", " ".join(c for c in b.get("cautions", []) if "use them last" in c).split(" are ")[0].replace("73 to 76", "73 74 75 76"))); L = [p for r in b["rows"] for p in r["pins"] if p["kind"] == "io" and not p.get("also")]; T = taken(b); L = [p for p in {p["pin"]: p for p in L}.values() if p["pin"] not in T]
    return [p["pin"] for p in sorted(L, key=lambda p: ("seen" not in p, p["pin"] in keep))], {p["pin"]: p.get("seen", "") for p in L}
def complete(d):
    """the description with everything in it, or No with all that is wrong with it"""
    d = copy.deepcopy(d); bad = []; no = bad.append; isint = lambda v, a, b: isinstance(v, int) and not isinstance(v, bool) and a <= v <= b
    def keys(o, k, w): [no("%s: '%s' is not known here (known: %s)" % (w, x, ", ".join(sorted(KEYS[k])))) for x in o if x not in KEYS[k]]
    if not isinstance(d, dict): raise No("the description is not a list of named things ({...})")
    [d.pop(k, 0) for k in ("id", "report_baud", "usb", "card")]                                              # a folder's design.json can be changed and made again
    keys(d, "design", "design"); word = lambda s: isinstance(s, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", s)
    if not word(d.get("name")): no("design: a name of small letters, digits and _ is wanted, beginning with a letter")
    d.setdefault("what", "")
    if not isinstance(d["what"], str) or "\n" in d["what"]: no("design: 'what' is one line of text")
    try: b = man_v1.card(str(d.get("board") or "-"), {k: v for k, v in man_v1.things().items() if v["kind"] == "fpga board"})
    except SystemExit as e: raise No("board %s" % e)
    d["board"] = b["id"]
    if not any(p["kind"] == "io" for r in b.get("rows", []) for p in r["pins"]): raise No("%s: no pins for wires on it" % b["name"])
    if why_not(b): raise No("%s: %s" % (b["name"], why_not(b)))
    L = d.get("lines"); hz = design_hz(b, len(L) if isinstance(L, list) else 1)[0]
    if not isinstance(L, list) or not 1 <= len(L) <= 2 or not all(isinstance(l, dict) for l in L): raise No("lines: one or two are wanted")
    for i, l in enumerate(L):
        p = l.get("protocol"); w = "line %d" % (i + 1)
        if p not in BLOCKS: raise No("%s: protocol '%s' is not made for real lines yet. There are: modbus, gps" % (w, p))
    L.sort(key=lambda l: l["protocol"] != "modbus")                                      # Modbus first: it goes first where the lines join, the GPS waits
    if sum(l["protocol"] == "gps" for l in L) > 1: no("two GPS lines: their readings could not be told apart")
    names = []; chans = []; ways = dict(modbus=("in", "out", "talk"), gps=("in",))
    for i, l in enumerate(L):
        p = l["protocol"]; l.setdefault("name", p + ("_%d" % (i + 1) if i else "")); w = "line '%s'" % l["name"]; keys(l, p, w)
        if not word(l["name"]): no("%s: a name of small letters, digits and _ is wanted" % w)
        l.setdefault("baud", 9600 if p == "gps" else 19200); names.append(l["name"])
        if l["baud"] not in BAUDS[p]: no("%s: %s baud can not be done; %s" % (w, l["baud"], ", ".join(map(str, BAUDS[p])))); continue
        l.setdefault("through", "module"); 
        if l["through"] not in ("module", "straight"): no("%s: through: 'module' (an RS-485 or GPS module) or 'straight' (wires to a 3.3 V device)" % w)
        l.setdefault("pins", {})
        if not isinstance(l["pins"], dict) or set(l["pins"]) - set(ways[p]): no("%s: pins: only %s" % (w, ", ".join(ways[p]))); l["pins"] = {}
        if p == "gps": continue
        G = l.get("readings")
        if not isinstance(G, list) or not G or not all(isinstance(g, dict) for g in G): no("%s: no readings" % w); l["readings"] = []; continue
        for j, g in enumerate(G):
            g.setdefault("name", "%s_%d" % (l["name"], j + 1)); x = "reading '%s'" % g["name"]; keys(g, "reading", x); names.append(g["name"])
            for k, v in (("function", 3), ("registers", 1), ("places", 0), ("unit", ""), ("signed", True)): g.setdefault(k, v)
            if not word(g["name"]): no("%s: a name of small letters, digits and _ is wanted" % x)
            for k, lo, hi, t in (("address", 1, 16, "the unit's address, 1 to 16 (what the reader can tell apart)"), ("function", 3, 4, "3 (holding registers) or 4 (input registers)"), ("register", 0, 65535, "0 to 65535, counted from 0 as on the wire"), ("registers", 1, 2, "1 or 2"), ("places", 0, 6, "decimal places, 0 to 6")):
                if not isint(g.get(k), lo, hi): no("%s: %s: %s" % (x, k, t))
            if isint(g.get("register"), 65535, 65535) and g["registers"] == 2: no("%s: there is no register after 65535" % x)
            if not isinstance(g["signed"], bool) or not isinstance(g["unit"], str): no("%s: signed is true or false, unit is a word" % x)
            elif g["registers"] == 2 and not g["signed"]: no("%s: unsigned is only for one register; two registers are read as a signed number of up to 24 bits" % x)
            if "esp" in g and (g["esp"] not in ANALOG or [q.get("esp") for l_ in L for q in (l_.get("readings") if isinstance(l_.get("readings"), list) else []) if isinstance(q, dict)].count(g["esp"]) > 1): no("%s: esp: the pin of the ESP32 whose voltage it sends when it plays the device, one of %s, and each only once" % (x, ", ".join(ANALOG)))
            if "channel" in g:
                if not isint(g["channel"], 0, 15): no("%s: channel 0 to 15" % x)
                chans.append(g["channel"])
        a = [tuple(g.get(k) for k in ("address", "function", "register", "registers")) for g in G]
        for q in sorted({str(q) for q in a if a.count(q) > 1}): no("%s: the same reading twice: %s" % (w, q))
        n = max((g["registers"] for g in G if g["registers"] in (1, 2)), default=1); ch = 11000 / l["baud"]; ask = lead_ms(l["baud"]) + 9 * ch; ans = (5 + 2 * n) * ch
        l.setdefault("late_ms", max(60, math.ceil(ans + gap_ms(l["baud"]) + 40))); l.setdefault("every_ms", max(100, math.ceil((ask + l["late_ms"] + 5) / 10) * 10) if isint(l["late_ms"], 1, 10 ** 6) else 100)
        if not isint(l["late_ms"], 1, 5000) or not isint(l["every_ms"], 1, 60000): no("%s: late_ms 1 to 5000, every_ms 1 to 60000, whole numbers" % w)
        elif l["late_ms"] < ans + 5: no("%s: an answer alone takes %.0f ms at %d baud; late_ms %d is too short" % (w, ans, l["baud"], l["late_ms"]))
        elif l["every_ms"] < ask + l["late_ms"] + 1: no("%s: a request takes %.0f ms and the answer may take %d: every_ms has to be %d or more" % (w, ask, l["late_ms"], math.ceil(ask + l["late_ms"] + 1)))
    for n in sorted({str(n) for n in names if names.count(n) > 1}): no("the name '%s' is there more than once" % n)
    for c in sorted({c for c in chans if chans.count(c) > 1}): no("channel %d is there more than once" % c)
    G = [g for l in L for g in l.get("readings", [])]
    if len(G) > 16: no("%d Modbus readings; 16 is the most (four bits say whose a reading is)" % len(G))
    elif not bad:
        left = [c for c in range(16) if c not in chans]
        for g in G:
            if "channel" not in g: g["channel"] = left.pop(0)
    if not bad:                                                                         # pins
        free, seen = free_pins(b); used = [str(v) for l in L for v in l["pins"].values()]
        for l in L:
            l["pins"] = {k: str(v) for k, v in l["pins"].items()}
            for k in ways[l["protocol"]]:
                if k in l["pins"] or k == "talk" and l["through"] == "straight": continue
                L2 = [q for q in free if q not in used]; L2.sort(key=lambda q: (("(in)" if k == "in" else "(out)") not in seen[q] and seen[q] != "", -len(seen[q])))   # first those that worked most often this way round
                if not L2: no("line '%s': no free pin left for '%s'" % (l["name"], k)); break
                l["pins"][k] = L2[0]; used.append(L2[0])
    if not bad:                                                                         # five signs for each byte on a line; a GPS sends its second's text in one go, Modbus little at a time
        rate = 160 + sum(l["baud"] / 10 * 5 if l["protocol"] == "gps" else 1000 / l["every_ms"] * 102 for l in L); d["report_baud"] = USB if rate < 0.8 * USB / 10 else FAST
        for w, r in [("line '%s'" % l["name"], l["baud"]) for l in L] + [("the report to the PC", d["report_baud"])]:
            n = (int(hz) * 2 + r) // (r * 2)
            if n < 4 or abs(hz / n / r - 1) > 0.02: no("%s: %d baud can not be made well enough out of this card's %g MHz" % (w, r, hz / 1e6))
            if n > 65535: no("%s: %d baud is too slow for this card's clock" % (w, r))
    if bad: raise No("\n".join(bad))
    return d, b, hz
def outs(d):
    """the lines out (block route only)"""
    return [b for b in d.get("blocks", []) if b["block"] == "nmea_out"]
def servos(d): return [b for b in d.get("blocks", []) if b["block"] in ("servo", "joint")]
def sensed(d): return [(l, r) for l in d["lines"] for r in l.get("readings", []) if "esp" in r]
def listens(d):
    """whether the ESP32 that plays the devices has a serial port left to hear the line out: two Modbus lines take both, and the GPS shares its port and so its speed"""
    o = outs(d); m = sum(l["protocol"] == "modbus" for l in d["lines"]); g = next((l for l in d["lines"] if l["protocol"] == "gps"), None); return bool(o) and m < 2 and (not g or g["baud"] == o[0]["baud"])
def ports_of(d, b=None):
    o = [["BOARD_CLK", "clock"], ["UART_TX", "uart_tx"]]
    for i, l in enumerate(d["lines"]):
        o.append(["LINE%d_IN" % i, "T:" + l["pins"]["in"], "in", "up"])
        if "out" in l["pins"]: o.append(["LINE%d_OUT" % i, "T:" + l["pins"]["out"], "out"])
        if "talk" in l["pins"]: o.append(["LINE%d_TALK" % i, "T:" + l["pins"]["talk"], "out", "down"])
    o += [["OUT%d_TX" % i, "T:" + x["pins"]["out"], "out"] for i, x in enumerate(outs(d))] + [["SERVO%d" % i, "T:" + x["pins"]["out"], "out", "down"] for i, x in enumerate(servos(d))]
    return o + [["LED%d" % i, "led%d" % i] for i in range(lights(b))]
def lights(b):
    """how many of the card's lights are used, 0 to 5: those lit alike, and not on a pin the design needs"""
    if not b: return 5
    on = [man_v1.role(b, "led%d" % i) for i in range(5)]; busy = [man_v1.role(b, k)["pin"] for k in ("clock", "uart_tx")]; return next((i for i, r in enumerate(on) if not r or r["lit"] != on[0]["lit"] or r["pin"] in busy), 5)
def verilog(d, b, hz):
    P = ports_of(d, b); N = d["name"]; slow, half = design_hz(b, len(d["lines"])); whole = int(round(hz)); clk = lambda ms: round(hz * ms / 1000); cpb = lambda baud: (whole * 2 + baud) // (baud * 2); on = "1'b%d" % (man_v1.role(b, "led0")["lit"] == "high"); vec = lambda G, k, w: "{%s}" % ", ".join("%d'd%d" % (w, g[k]) for g in reversed(G)); flag = lambda G, f: "%d'b%s" % (len(G), "".join(str(int(f(g))) for g in reversed(G)))
    way = {"clock": "input", "uart_tx": "output"}; o = ["// %s_top.v: %s" % (N, d["what"]), "// Written by front/gen_lines_v2.py from design.json: do not edit this, edit the description and make it again. For %s, %g MHz%s." % (b["name"], man_v1.role(b, "clock")["hz"] / 1e6, ", halved %s to %g" % ({1: "once", 2: "twice"}.get(half, "%d times" % half), hz / 1e6) if half else "")]
    for i, l in enumerate(d["lines"]):
        o.append("//   line %d '%s': %s, %d baud, pins %s" % (i, l["name"], l["protocol"], l["baud"], ", ".join("%s %s" % x for x in l["pins"].items())))
        for j, g in enumerate(l.get("readings", [])): o.append("//     %2d  %-20s unit %d, function %d, register %d%s -> channel %d" % (j, g["name"], g["address"], g["function"], g["register"], " and the next" if g["registers"] == 2 else "", g["channel"]))
    o += ["//   lights: 0 blinks once a second (loaded); 1 and 2 a good reading of line 0 and 1; 3 the GPS has a fix; 4 something refused, or no answer", "`default_nettype none", "module %s_top #(parameter [31:0] ID = 32'h%%ID%%) (" % N]
    o.append(",\n".join("    %s wire %s" % (way.get(p[1]) or ("output" if p[1].startswith("led") else p[2] + "put"), p[0]) for p in P) + ");")
    if not half: o += ["    wire clk; BUFG clock_net (.I(BOARD_CLK), .O(clk));" if b["pinfile"]["format"] == "cst" and (b.get("gathered") or b.get("own")) else "    wire clk = BOARD_CLK;"]     # on Gowin a clock from an ordinary pin does not get to the clock net by itself
    else:
        o += ["    reg [%d:0] halve = 0; always @(posedge BOARD_CLK) halve <= halve + 1'b1;     // the card's clock is faster than our blocks: the design runs on a slower one" % (half - 1)]
        o += ["    wire clk; BUFG slow_clock (.I(halve[%d]), .O(clk));" % (half - 1)] if b["pinfile"]["format"] in ("xdc", "cst") else ["    wire clk = halve[%d];" % (half - 1)]
    o[-1] += " reg [7:0] rc = 0; wire rst = !rc[7]; always @(posedge clk) if (rst) rc <= rc + 1'b1;"
    o += ["    wire [1:0] b, t, x, n, dv, ok, off, wv, wr; wire [15:0] b_d, t_d; wire [5:0] x_d; wire [7:0] n_d; wire [31:0] dq; wire [127:0] c; wire [31:0] w0, w1;"]
    for i in range(2):
        l = d["lines"][i] if i < len(d["lines"]) else None; s = lambda n, w: "%s[%d:%d]" % (n, w * i + w - 1, w * i)
        if l is None: o.append("    assign b[1] = 0, t[1] = 0, x[1] = 0, n[1] = 0, dv[1] = 0, ok[1] = 0, off[1] = 0, wv[1] = 0, w1 = 0, b_d[15:8] = 0, t_d[15:8] = 0, x_d[5:3] = 0, n_d[7:4] = 0, dq[31:16] = 0, c[127:64] = 0;"); continue
        o.append("    // line %d: %s" % (i, l["name"]))
        if l["protocol"] == "modbus":
            G = l["readings"]; k = len(G); talk = "LINE%d_TALK" % i if "talk" in l["pins"] else ""
            o += ["    wire none%d, whole%d;" % (i, i), "    wf_modbus_poll_v1 #(.N(%d), .UNIT(%s), .FN4(%s), .FIRST(%s), .TWO(%s), .CHAN(%s)," % (k, vec(G, "address", 8), flag(G, lambda g: g["function"] == 4), vec(G, "register", 16), flag(G, lambda g: g["registers"] == 2), vec(G, "channel", 4)),
                  "        .CPB(%d), .LEAD(%d), .GAP(24'd%d), .SLOT(%d), .LATE(%d), .USEC(%d)) line%d (.clk(clk), .rst(rst), .rx(LINE%d_IN), .tx(LINE%d_OUT), .de(%s), .wv(wv[%d]), .word(w%d), .wr(wr[%d])," % (cpb(l["baud"]), clk(lead_ms(l["baud"])), clk(gap_ms(l["baud"])), clk(l["every_ms"]), clk(l["late_ms"]), whole // 1000000, i, i, i, talk, i, i, i),
                  "        .bi(b[%d]), .bi_d(%s), .bo(t[%d]), .bo_d(%s), .bad(x[%d]), .why(%s), .none(none%d), .none_d(%s), .dv(dv[%d]), .dq(%s), .good(ok[%d]), .whole(whole%d)," % (i, s("b_d", 8), i, s("t_d", 8), i, s("x_d", 3), i, s("n_d", 4), i, s("dq", 16), i, i),
                  "        .n_ok(c[%d:%d]), .n_bad(c[%d:%d]), .n_none(c[%d:%d]), .n_drop(c[%d:%d])); assign n[%d] = none%d, off[%d] = whole%d || none%d;" % (tuple(z for q in (3, 2, 1, 0) for z in (64 * i + 16 * q + 15, 64 * i + 16 * q)) + (i, i, i, i, i))]
        else:
            o += ["    board_uart_rx #(.CPB(%d)) rx%d (.clk(clk), .rx(LINE%d_IN), .valid(b[%d]), .data(%s));" % (cpb(l["baud"]), i, i, i, s("b_d", 8)),
                  "    wf_gps_rx_v1 #(.GAP(24'd%d)) line%d (.clk(clk), .rst(rst), .b(%s), .bv(b[%d]), .wv(wv[%d]), .word(w%d), .wr(wr[%d]), .ev_ok(ok[%d]), .ev_bad(x[%d]), .ev_why(%s), .n_ok(c[%d:%d]), .n_bad(c[%d:%d]), .n_drop(c[%d:%d]));" % ((clk(50), i, s("b_d", 8), i, i, i, i, i, i, s("x_d", 3)) + tuple(z for q in (3, 2, 0) for z in (64 * i + 16 * q + 15, 64 * i + 16 * q))),
                  "    assign t[%d] = 0, %s = 0, n[%d] = 0, %s = 0, dv[%d] = 0, %s = 0, c[%d:%d] = 0, off[%d] = x[%d];" % (i, s("t_d", 8), i, s("n_d", 4), i, s("dq", 16), 64 * i + 31, 64 * i + 16, i, i)]
    if "_g" in d: import gen_blocks_v1 as K; o += K.inside(d, whole, cpb, clk); cut = len(o)
    o += ["    // the lines become one stream; it is taken at the pace of joined wirefabs, a word every 1024 clocks at most",
          "    wire qv; wire [31:0] q; wire [15:0] lost; reg [9:0] pace = 0; always @(posedge clk) pace <= pace + 1'b1; wire take = qv && (pace == 0); assign wr[0] = 1'b1;",
          "    wf_two_in_v1 join_ (.clk(clk), .rst(rst), .a_v(wv[0]), .a(w0), .b_v(wv[1]), .b(w1), .b_r(wr[1]), .q_v(qv), .q(q), .q_r(pace == 0), .n_lost(lost));",
          "    wf_report_v1 #(.CPB(%d), .SEC(%d), .ID(ID)) report (.clk(clk), .rst(rst), .b(b), .b_d(b_d), .t(t), .t_d(t_d), .x(x), .x_d(x_d), .n(n), .n_d(n_d), .d(dv), .d_d(dq), .w(take), .w_d(q), .c_d(c), .s_d(lost), .tx(UART_TX));" % (cpb(d["report_baud"]), whole),
          "    // lights, long enough to see", "    reg [24:0] sc = 0; reg [21:0] l0 = 0, l1 = 0, l4 = 0; reg fix = 0; always @(posedge clk) begin sc <= (sc == 25'd%d) ? 25'd0 : sc + 1'b1; l0 <= ok[0] ? ~22'd0 : l0 - (l0 != 0); l1 <= ok[1] ? ~22'd0 : l1 - (l1 != 0); l4 <= (off != 0) ? ~22'd0 : l4 - (l4 != 0);" % (whole - 1),
          "        if (rst) fix <= 0; else if (take && q[31:25] == {4'd4, 3'b011}) fix <= (q[23:0] >= 24'd100); end", "    localparam ON = %s;" % on,
          "    assign LED0 = (sc < 25'd%d) ? ON : !ON; assign LED1 = (l0 != 0) ? ON : !ON; assign LED2 = (l1 != 0) ? ON : !ON; assign LED3 = fix ? ON : !ON; assign LED4 = (l4 != 0) ? ON : !ON;" % (whole // 9), "endmodule", "`default_nettype wire", ""]; n = lights(b); o[-4 + 0] = re.sub(r" assign LED([%d-9]) = [^;]*;" % n, "", o[-4]) if n < 5 else o[-4]
    if "_g" in d: del o[cut:cut + 4]                                                     # join and report of two plain lines: the blocks have their own
    return "\n".join(o)
def sketch(d):
    """the ESP32 plays the devices: after rw4_units_and_gps_v1.ino, with the units and pins of this design"""
    h = listens(d); n = servos(d); v3 = bool(n or sensed(d)); t = open(H + "/player_v%d.ino.txt" % (4 if v3 else 2 if h else 1)).read(); L = d["lines"]; M = [(i, l) for i, l in enumerate(L) if l["protocol"] == "modbus"]; g = next((l for l in L if l["protocol"] == "gps"), None)
    rd = ["  {%d, %d, %d, %d, %d%s}," % (i, r["address"], r["function"], r["register"], r["registers"], ", " + r.get("esp", "IO-1")[2:] if v3 else "") for i, l in M for r in l["readings"]]
    ln = ["  {%d, %s, %s, %s, %d}," % ((l["baud"],) + tuple(PLAY[i][k][2:] for k in ("rx", "tx", "talk")) + (max(3, math.ceil(lead_ms(l["baud"]))),)) for i, l in M]
    for a, v in (("%NAME%", d["name"]), ("%READINGS%", "\n".join(rd) or "  {9, 0, 0, 0, 0%s}," % (", -1" if v3 else "")), ("%NREAD%", str(len(rd))), ("%LINES%", "\n".join(ln) or "  {9600, -1, -1, -1, 3},"), ("%NLINE%", str(len(M))), ("%GPS%", "1" if g else "0"), ("%GPSBAUD%", str(g["baud"] if g else 9600)), ("%GPSPIN%", PLAY_GPS[2:]), ("%HEARPIN%", PLAY_HEAR[2:] if h else "-1"), ("%NSERVO%", str(len(n))), ("%SERVOPINS%", ", ".join([p[2:] for p in PLAY_SERVO][:len(n)] + ["-1"] * (2 - len(n)))), ("%HEARBAUD%", str(outs(d)[0]["baud"] if h else 9600)), ("%WIRES%", "\n".join("//   " + x for x in wires_text(d)))): t = t.replace(a, v)
    assert "%" + "NAME" not in t; return t
def wires_text(d): return ["%s: %s" % (l["name"], ", ".join((["IO%s <- board pin %s (requests)" % (PLAY[i]["rx"][2:], l["pins"]["out"])] if l["protocol"] == "modbus" else []) + ["%s -> board pin %s" % (PLAY[i]["tx"] if l["protocol"] == "modbus" else PLAY_GPS, l["pins"]["in"])])) for i, l in enumerate(d["lines"])] + (["%s: %s <- board pin %s (what the card sends out)" % (x["name"], PLAY_HEAR, x["pins"]["out"]) for x in outs(d)] if listens(d) else []) + ["%s: %s <- board pin %s (the servo's pulse, measured)" % (x["name"], PLAY_SERVO[i], x["pins"]["out"]) for i, x in enumerate(servos(d))] + ["%s: %s <- the voltage it reads, 0 to 3.3 V: the middle of a joystick or potentiometer whose ends are at 3V3 and GND of the ESP32" % (r["name"], r["esp"]) for l, r in sensed(d)] + ["GND -- GND"]
def table(x):
    """what the numbers in the sentences of a line out are"""
    return ", ".join("$PSNS,%d is %s%s" % (q["number"], q["name"], " in " + " ".join(z for z in (["1/%s" % format(10 ** q["places"], ",")] if q["places"] else []) + [q["unit"]] if z) if q["places"] or q["unit"] else "") for q in x["sends"])
def plans(d, T=None, B0=None):
    """two wirings: the ESP32 plays the devices, wired straight; and the real devices through their modules"""
    name = d["name"]; A = dict(name=name + ", the ESP32 plays the devices", what="straight wires, 3.3 V, no modules", boards=dict(E=PLAYER, T=d["board"]), wires=[], ports=ports_of(d, B0)); B = dict(name=name + ", real devices", what="through their modules", boards=dict(T=d["board"]), names={}, wires=[], ports=ports_of(d, B0)); say = []
    for i, l in enumerate(d["lines"]):
        p, n = l["pins"], l["name"]; W = lambda id, a, c: B["wires"].append({"id": id, "from": a, "to": c})
        if l["protocol"] == "modbus": A["wires"] += [{"id": n + " answers", "from": "E:" + PLAY[i]["tx"], "to": "T:" + p["in"]}, {"id": n + " requests", "from": "T:" + p["out"], "to": "E:" + PLAY[i]["rx"]}]
        else: A["wires"].append({"id": n + " text", "from": "E:" + PLAY_GPS, "to": "T:" + p["in"]})
        if l["through"] == "straight": say.append("'%s' has no module: its wires go straight to a device of 3.3 V: board pin %s listens%s. Its ground to the board's GND." % (n, p["in"], ", board pin %s asks" % p["out"] if "out" in p else "")); continue
        k = "M%d" % i; B["names"][k] = "%s module" % n
        if l["protocol"] == "modbus":
            B["boards"][k] = "sp3485-breakout"; W("talk", "T:" + p["talk"], k + ":RTS"); W("came in", k + ":TX-O", "T:" + p["in"]); W("to go out", "T:" + p["out"], k + ":RX-I"); W("supply", "T:3V3", k + ":3-5V"); W("ground", "T:GND", k + ":GND"); say.append("'%s': A, B and G of the module go to A, B and ground of the Modbus line." % n)
        else: B["boards"][k] = "gy-neo6mv2"; W("GPS text", k + ":TX", "T:" + p["in"]); W("supply", "T:3V3", k + ":VCC"); W("ground", "T:GND", k + ":GND"); say.append("'%s': RX of the module stays free." % n)
    for x in outs(d):
        if listens(d): A["wires"].append({"id": x["name"] + " text", "from": "T:" + x["pins"]["out"], "to": "E:" + PLAY_HEAR})
        say.append("'%s' goes out on board pin %s, %d baud, 3.3 V, to RX of what shall read it: %s.%s" % (x["name"], x["pins"]["out"], x["baud"], table(x), "" if listens(d) else " The ESP32 can not listen to it in this design (%s), so the test does not cover it." % ("the GPS has another speed, and they share a port" if any(l["protocol"] == "gps" for l in d["lines"]) else "its ports are taken by the two Modbus lines")))
    for i, x in enumerate(servos(d)):
        A["wires"].append({"id": x["name"] + " pulse", "from": "T:" + x["pins"]["out"], "to": "E:" + PLAY_SERVO[i]})
        say.append("'%s' is a servo on board pin %s. Its signal wire (orange) to that pin, beside the wire to the ESP32; red to 5 V of a supply of its own (not the ESP32's 5V pin: a servo there made the ESP32 start anew again and again), never to 3.3 V or a signal pin; brown to GND, joined with the GND of both boards. Test without the servo first. It turns only between %g and %g of %s." % (x["name"], x["pins"]["out"], x["stops"][0], x["stops"][1], x["of"]))
        if x["block"] == "joint": say.append("Where the arm of '%s' really is comes as '%s'. A potentiometer on its shaft gives it, or one that is turned by hand for a trial. If the two are more than %g apart for %g s, that is an alarm%s." % (x["name"], x["sees"], x["within"], x["after_ms"] / 1000, ", and the servo lets go until the place asked for and the arm meet again" if x["then"] == "loose" else ""))
    for l, r in sensed(d): say.append("'%s', with the ESP32 as the device, is the voltage on its %s: of a joystick, VRx to %s, + to 3V3 of the ESP32 (NOT 5 V: the pin takes no more than 3.3), GND to GND." % (r["name"], r["esp"], r["esp"]))
    A["wires"].append({"id": "ground", "from": "E:GND", "to": "T:GND"})
    if len(B["boards"]) > 2: say.append("Both modules need 3.3 V and ground: join them on a breadboard, or take a second pair of the board.")
    return man_v1.Plan(A, T), man_v1.Plan(B, T) if len(B["boards"]) > 1 else None, say
def cost(d):
    n = [x for l in d["lines"] for x in (["modbus_line"] if l["protocol"] == "modbus" else ["gps_in", "uart_rx"])] + ["two_in", "report"]
    return [x for x in dict.fromkeys(("%dx%s" % (n.count(x), x) if n.count(x) > 1 else x) for x in n)]
RUN = r'''#!/bin/bash
# run.sh [SECONDS]: loads the design into %BOARD% and watches for 30 s or SECONDS
cd "$(dirname "$0")" || exit 1; bash load.sh || exit 1
echo "loaded; waiting 4 s for the serial port"; sleep 4
python3 watch_v2.py test "$@"
'''
LOAD = r'''#!/bin/bash
# load.sh: loads %MADE% into %BOARD%%NOTE%
cd "$(dirname "$0")" || exit 1
[ -f %MADE% ] || { echo "nothing built yet: bash build.sh"; exit 1; }
%CMD% || { echo "load failed"; exit 1; }
'''
def loose(d, b):
    """the wiring in words, for a card whose file has no ground or supply among its pins"""
    at = lambda p: next((man_v1.where(r, x) for r in b["rows"] for x in r["pins"] if x["pin"] == p), p); o = ["%s, wires at 3.3 V. Pin names are those of the chip; which hole of a connector that is, the card's own papers say." % d["name"], ""]
    for i, l in enumerate(d["lines"]):
        o.append("%s (%s, %d baud)" % (l["name"], "Modbus" if l["protocol"] == "modbus" else "GPS", l["baud"]))
        for k, t in (("in", "listens: from TX-O of an RS-485 module, or TX of the device"), ("out", "asks: to RX-I of an RS-485 module, or RX of the device"), ("talk", "talk line: to RTS of the RS-485 module")):
            if k in l["pins"]: o.append("  pin %-6s %-30s %s" % (l["pins"][k], at(l["pins"][k]), t if l["protocol"] == "modbus" else "listens: from TX of the GPS module"))
        o.append("  with the ESP32 as the device: %s" % wires_text(dict(lines=d["lines"]))[i].split(": ", 1)[1])
    o += ["%s (text out, %d baud): pin %s, %s, to RX of what shall read it: %s" % (x["name"], x["baud"], x["pins"]["out"], at(x["pins"]["out"]), table(x)) for x in outs(d)] + ["%s (servo): pin %s, %s, to its signal wire; its supply is 5 V from elsewhere, grounds joined" % (x["name"], x["pins"]["out"], at(x["pins"]["out"])) for x in servos(d)]
    return "\n".join(o + ["", "Ground of every device to ground of the card, before any signal. Supply the modules with 3.3 V."])
def size_of(d, b, K=None):
    """(text, percent or None)"""
    c = b["chip"]; f = b["pinfile"]["format"]; seen = json.load(open(H + "/lattice_sizes.json")) if f in ("pcf", "lpf") else {}; k = f + ("_one" if len(d["lines"]) == 1 else "_two")
    if k in seen and "logic" in c and not K: return "not worked out for this design. For comparison: %s took %s to %s logic cells on such chips when placed; this one has %s" % ("a line with three readings" if k.endswith("one") else "a Modbus line with four readings and a GPS", format(seen[k]["least"], ","), format(seen[k]["most"], ","), format(c["logic"], ",")), None
    if costs_v1.chip_of(b) is None or c.get("maker") not in ("Gowin", "AMD"): return "how much of this chip it takes is not known here (%s logic cells): the build says" % (format(c["logic"], ",") if "logic" in c else "size not known, in"), None
    if kit_v1.no_small_ram(b): return "not known, but much more than on other chips, because the tools have no small memories on this one: a line with three readings took 4,600 logic cells of its %s" % (format(c["logic"], ",") if "logic" in c else "own"), None
    if "logic" not in c: return "how much the chip has is not known here: the build says", None
    L, T, have, p, fits = costs_v1.fit(b, (K.cost if K else cost)(d)); return "%s of the %s logic cells by the estimate (%s): %s" % (format(T["logic"], ","), format(have["logic"], ","), "%.0f %%" % p["logic"] if p["logic"] >= 1 else "under 1 %", fits), p["logic"]
def prepare(desc):
    K = None; whole = None
    if isinstance(desc, dict) and "blocks" in desc: import gen_blocks_v1 as K; desc, whole = K.read(desc)          # the other way in: only the inside differs
    """everything that can be said and made without writing a file: dict(d, b, hz, files {name: text}, copies [path], size, percent, wiring)"""
    d, b, hz = complete(desc); K and K.finish(d, whole, hz); T = dict(man_v1.things(), **{b["id"]: b}); ground = any(p["kind"] == "ground" for r in b["rows"] for p in r["pins"]); say = []; plan = []
    e = b["pinfile"]["format"]; N = d["name"]; pf, wrong = man_v1.pinfile(b, ports_of(d, b), N)
    if ground:
        A, B, say = plans(d, T, b); plan = [p for p in (A, B) if p]; wrong += [x for p in plan for x in p.bad]
    if wrong: raise No("\n".join(dict.fromkeys(wrong)))
    half = design_hz(b, len(d["lines"]))[1]
    if half and e == "xdc": pf += "\ncreate_generated_clock -name design_clock -source [get_ports BOARD_CLK] -divide_by %d [get_pins {halve_reg[%d]/Q}]" % (2 ** half, half - 1)
    F = list(dict.fromkeys(f for l in d["lines"] for f in BLOCKS[l["protocol"]])) + (K.files(d) if K else ALWAYS); top = verilog(d, b, hz); id_ = "%08X" % zlib.crc32((re.sub(r"\s*//.*", "", top) + pf + "".join(open(f).read() for f in F)).encode()); top = top.replace("%ID%", id_); d["id"] = id_
    size, pc = size_of(d, b, K); g = d.pop("_g", None); say = say + g["say"] if g else say; chip = next((c for c in kit_v1.C.load("chips").values() if c["id"] == b["chip"].get("file")), None) or b["chip"]
    script, made, more = kit_v1.build_for(b, chip, N, [N + "_top.v"] + ["rtl/" + os.path.basename(f) for f in F], hz if half else None); script = script.replace("written by man/kit_v1.py for", "builds %s for" % N)
    if half and "blink.sdc" not in more and N + ".sdc" in more: more[N + ".sdc"] = more[N + ".sdc"].replace("CLK", "BOARD_CLK") + "create_generated_clock -name design_clock -source [get_ports BOARD_CLK] -divide_by %d [get_registers {halve[%d]}]\n" % (2 ** half, half - 1)
    elif N + ".sdc" in more: more[N + ".sdc"] = more[N + ".sdc"].replace("CLK", "BOARD_CLK")
    t = b["tools"]; load = t.get("load", ""); files = {N + "_top.v": top, "%s.%s" % (N, e): pf + "\n", "build.sh": script, **more}
    if re.search(r"\bFILE\.\w+$", load):
        cmd = re.sub(r"FILE\.\w+$", made, load); w = t.get("load_with"); cmd = "if command -v %s >/dev/null; then %s %s; else %s; fi" % (w.split()[0], w, cmd, cmd) if w else cmd
        files["load.sh"] = LOAD.replace("%MADE%", made).replace("%BOARD%", b["name"]).replace("%NOTE%", "\n# " + t["note"] if "note" in t else "").replace("%CMD%", cmd); files["run.sh"] = RUN.replace("%BOARD%", b["name"])
    d["usb"] = [{k: u[k] for k in ("id", "says") if k in u} for u in b.get("usb", [])][:1]; d["card"] = b["name"]
    wiring = ("\n\n" + "=" * 78 + "\n\n").join(p.text() for p in plan) + "\n\n" + "\n".join("  - " + x for x in say) if ground else loose(d, b)
    if b.get("gathered"): wiring += "\n\nThis card's description was gathered from the net. Compare every pin with the card's own papers before you wire it."
    return dict(d=d, b=b, hz=hz, files=files, copies=F, size=size, percent=pc, wiring=wiring + "\n", made=made, plans=plan, say=say)
def make(desc, out=None, check=False):
    X = prepare(desc); d, b, size = X["d"], X["b"], X["size"]
    if check: return d, size, None
    out = out or H + "/made/" + d["name"]
    if os.path.isdir(out) and os.listdir(out) and not os.path.exists(out + "/design.json"): raise No("%s is there and was not made by this program: not touched" % out)
    old = json.load(open(out + "/design.json")).get("id") if os.path.exists(out + "/design.json") else None
    if os.path.isdir(out):                                                               # what an earlier version of the design left: pin files, scripts, tops
        for f in os.listdir(out):
            if os.path.isfile(out + "/" + f) and f not in ("design.json", "result.txt", "meaning.json", "meaning_unread.json", "seen.json"): os.remove(out + "/" + f)
    for x in ("rtl", "esp32") + (("out",) if old != d["id"] else ()): shutil.rmtree(out + "/" + x, ignore_errors=True)       # a bitstream of another design must not stay
    ino = "%s_player" % d["name"]; os.makedirs(out + "/rtl", exist_ok=True); os.makedirs(out + "/esp32/" + ino)
    for f in X["copies"]: shutil.copy(f, out + "/rtl")
    for f in [H + "/" + x for x in ("watch_v2.py", "use_v1.py", "use_v1.html", "list_v1.html", "pagecheck_v1.py", "pair_v1.py", "units_v1.py", "imago_v1.js")] + [RW4 + "card/rw3_monitor_v1.py", RW4 + "card/gps_nmea_v1.py"]: shutil.copy(f, out)
    L = "load.sh" in X["files"]
    readme = "# %s\n\n%s\n\nFor %s. Made by `front/gen_lines_v2.py`; the description with all its values is `design.json`. Size: %s.\n\n    bash build.sh        builds it; stops if it does not fit or misses its timing\n%s    python3 watch_v2.py  live view\n    python3 use_v1.py    page 2 in the browser: what the values mean, the log, pages of your own\n\nWiring: `WIRING.txt`. **Order with an ESP32:** its sketch first, with no wire to the card; unplug both and wire; plug in the card alone and load it; then plug in the ESP32 and test. Sketch that plays the devices: `esp32/%s/%s.ino` (Arduino IDE, \"ESP32 Dev Module\").\n" % (d["name"], d["what"], b["name"], size, "    bash run.sh          loads it and tests for 30 seconds\n" if L else "    load %s with the maker's tool, then:  python3 watch_v2.py test\n" % X["made"], ino, ino)
    for f, t in dict(X["files"], **{"WIRING.txt": X["wiring"], "README.md": readme, "esp32/%s/%s.ino" % (ino, ino): sketch(d), "design.json": json.dumps(d, indent=1) + "\n"}).items(): open(out + "/" + f, "w").write(t)
    if any(b["block"] == "joint" for b in d.get("blocks", [])):                            # a page that goes with it; one that is there is the user's and stays
        import gen_blocks_v1 as K; os.makedirs(out + "/pages", exist_ok=True)
        for f, t in K.pages(d).items():
            if not os.path.exists(out + "/pages/" + f): open(out + "/pages/" + f, "w").write(t)
    return d, size, out
def main(a):
    out = None; check = "--check" in a; a = [x for x in a if x != "--check"]
    if "--out" in a: i = a.index("--out"); out = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: print(__doc__); return 2
    try: d, size, out = make(json.load(open(a[0])), out, check)
    except (OSError, json.JSONDecodeError) as e: print("%s: %s" % (a[0], e)); return 1
    except No as e: print("This can not be made:"); print("\n".join("  - " + x for x in str(e).split("\n"))); return 1
    print("%s: %s" % (d["name"], size)); [print("  line '%s': %s, %d baud, board pins %s" % (l["name"], l["protocol"], l["baud"], ", ".join("%s %s" % x for x in l["pins"].items()))) for l in d["lines"]]
    if d["report_baud"] != USB: print("  NOT TRIED YET on this board: the report to the PC runs at %d baud, because %d would not carry it" % (d["report_baud"], USB))
    if out: q = os.path.relpath(out); print("  made: %s\n  wiring: %s/WIRING.txt\n  next:  bash %s/build.sh%s" % (q, q, q, "  and then  bash %s/run.sh" % q if os.path.exists(out + "/run.sh") else ""))
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
