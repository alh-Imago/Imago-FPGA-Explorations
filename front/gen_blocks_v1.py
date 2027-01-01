#!/usr/bin/env python3
"""gen_blocks_v1.py DESIGN.json [--out FOLDER] [--check] | list : the second way in (bridges/docs/PLAN_BLOCK_ROUTE_v1.md): a design described by its blocks, how they are joined, and what is watched.

    python3 front/gen_blocks_v1.py list                                  the blocks there are, and what each asks
    python3 front/gen_blocks_v1.py front/blocks/two_lines_blocks.json    -> front/made/two_lines_blocks/, as gen_lines_v2.py makes it

  "blocks": [{"name": "meters", "block": "modbus", "readings": [...]},                       lines: the same words as in gen_lines_v2.py
             {"name": "in_bar", "block": "scale", "in": "meters", "of": {"unit_1": {"raw": [0, 255], "real": [0, 100], "unit": "bar", "show": "atm", "places": 1, "as": "unit_1_atm"}}},
             {"name": "again", "block": "split", "in": "in_bar", "copies": [{"from": "unit_2", "to": "unit_2_too"}]},
             {"name": "all", "block": "join", "in": ["again", "gps"]}],
  "watch":  [{"at": "all", "name": "all", "every_ms": 500, "only": ["unit_1_atm"], "names": {"unit_1_atm": "pressure"}}]
What comes in on a line is always on page 2 under its own name. A watch further on adds what passes there: NAME_WATCH, or the name given in "names"; "only" picks some of them.
An output may feed several blocks (a fork is put in). No circles: blocks that wait for each other could stand still for ever.
The lines, pins, build script, wiring, ESP32 sketch and load come from gen_lines_v2.py; only the inside is written here.
"""
import copy, json, os, re, sys
from fractions import Fraction as F
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H]; import units_v1 as U
R = H + "/.."; JOINT = R + "/wirefab-stack/builds/wfstk1/rtl/wf_joint_v1.v"; SPLIT = R + "/wirefab-stack/builds/wfstk4/rtl/wf_split_v1.v"; RW4 = R + "/bridges/builds/rw4/rtl/"
SHEETS = json.load(open(H + "/block_sheets.json")); LINES = ("modbus", "gps"); FULL = 8388607
GPS = [("latitude", 0, dict(times=0.00001, unit="°")), ("longitude", 1, dict(times=0.00001, unit="°")), ("speed", 2, dict(times=0.001, unit="kn")), ("height", 3, dict(times=0.1, unit="m")), ("satellites", 4, None), ("time", 5, None), ("date", 6, None), ("hdop", 7, dict(times=0.01))]
def G(): import gen_lines_v2; return gen_lines_v2
def places(m): return m["places"] if m.get("places") is not None else U.places_for(U.line_of(m)["shown"][0])
def constants(m):
    """what the scale needs for a meaning: K, NEG, SH, O, so that (raw*K + O) >> SH is the number shown times 10^places, rounded; U.No if it can not be done"""
    k, o = U.line_of(m)["shown"]; p = 10 ** places(m); k, o = k * p, o * p; s = 47
    while s and (round(abs(k) * 2 ** s) >= 2 ** 32 or abs(o) * 2 ** s >= 2 ** 61): s -= 1
    K = round(abs(k) * 2 ** s); O = round(o * 2 ** s) + (2 ** s >> 1)
    if K >= 2 ** 32 or abs(O) >= 2 ** 62: raise U.No("the numbers are too large for the scale; fewer decimal places, or a larger unit")
    if not K or abs(F(K, 2 ** s) / abs(k) - 1) > F(1, 2 ** 20): raise U.No("one count is worth too little to be worked out well; more decimal places, or a smaller unit")
    return dict(K=K, NEG=int(k < 0), SH=s, O=O)
def read(desc):
    """the lines of a description by blocks, as gen_lines_v2.py wants them; the rest is looked at in finish()"""
    N = G().No; d = copy.deepcopy(desc); bad = []
    for k in ("id", "report_baud", "usb", "card", "lines"): d.pop(k, 0)                # a folder's design.json can be made again
    x = set(d) - {"name", "what", "board", "blocks", "watch"}
    if x: bad.append("design: not known here: %s" % ", ".join(sorted(map(str, x))))
    B = d.get("blocks"); word = lambda s: isinstance(s, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", s)
    if not isinstance(B, list) or not B or not all(isinstance(b, dict) for b in B): raise N("blocks: a list of blocks is wanted")
    for i, b in enumerate(B):
        if b.get("block") not in SHEETS: bad.append("block %d: '%s' is not made yet. There are: %s" % (i + 1, b.get("block"), ", ".join(SHEETS))); continue
        b.setdefault("name", "%s_%d" % (b["block"], i + 1))
        if not word(b["name"]): bad.append("block %d: a name of small letters, digits and _ is wanted" % (i + 1)); continue
        x = set(b) - set(SHEETS[b["block"]]["asks"]) - {"name", "block"}
        if x: bad.append("block '%s': not known here: %s (known: %s)" % (b["name"], ", ".join(sorted(map(str, x))), ", ".join(SHEETS[b["block"]]["asks"])))
    if bad: raise N("\n".join(bad))
    n = [b["name"] for b in B]; x = sorted({q for q in n if n.count(q) > 1})
    if x: raise N("two blocks with the name '%s'" % "', '".join(x))
    L = [b for b in B if b["block"] in LINES]
    if not 1 <= len(L) <= 2: raise N("blocks: one or two lines (modbus, gps) are wanted; here are %d" % len(L))
    return dict({k: d[k] for k in ("name", "what", "board") if k in d}, lines=[dict({k: v for k, v in b.items() if k != "block"}, protocol=b["block"]) for b in L]), d
def finish(d, whole, hz):
    """d: the description with its lines completed. Adds blocks, watch and the graph; No with all that is wrong"""
    N = G().No; bad = []; no = bad.append; say = []; B = whole["blocks"]; by = {b["name"]: b for b in B}; word = lambda s: isinstance(s, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", s); num = lambda v, a, b: isinstance(v, int) and not isinstance(v, bool) and a <= v <= b
    for l in d["lines"]: by[l["name"]].clear(); by[l["name"]].update(dict(name=l["name"], block=l["protocol"]), **{k: v for k, v in l.items() if k not in ("name", "protocol")})
    ins = {}
    for b in B:
        if b["block"] in LINES: ins[b["name"]] = []; continue
        I = b.get("in"); w = "block '%s'" % b["name"]; many = b["block"] == "join"; I = I if many else [I]
        if not isinstance(I, list) or many and not 2 <= len(I) <= 8: no("%s: in: %s" % (w, "2 to 8 blocks are wanted")); I = []
        for q in I:
            if not isinstance(q, str) or q not in by: no("%s: in: there is no block '%s'" % (w, q))
        if len(set(map(str, I))) < len(I): no("%s: the same block twice at its inputs" % w)
        ins[b["name"]] = [q for q in I if isinstance(q, str) and q in by]
    if bad: raise N("\n".join(bad))
    order = []; left = list(by)                                                       # from the lines on; what is left over stands in a circle
    while left:
        ok = [n for n in left if all(q in order for q in ins[n])]
        if not ok: raise N("a circle: %s wait for each other, and could stand still for ever" % ", ".join("'%s'" % n for n in left))
        order += ok; left = [n for n in left if n not in ok]
    spare = [(g, c) for g in (15, 14, 13) for c in range(16)]; names = {}; flow = {}      # flow: what passes at the output of a block: {(group, channel): dict(name, of, base, lo, hi, text, rate)}
    def new(name, w):
        if not word(name): no("%s: '%s': a name of small letters, digits and _ is wanted" % (w, name))
        elif name in names or name in by: no("%s: the name '%s' is there already" % (w, name))
        if not spare: raise N("more than 48 further names")
        names[name] = spare.pop(0); return names[name]
    for l in d["lines"]:
        f = flow[l["name"]] = {}
        if l["protocol"] == "modbus":
            for r in l["readings"]:
                k = (4, r["channel"]); names[r["name"]] = k; lo, hi = ((-32768, 32767) if r["signed"] else (0, 65535)) if r["registers"] == 1 else (-FULL - 1, FULL)
                f[k] = dict(name=r["name"], src=r["name"], base=dict(times=float("1e-%d" % r["places"]) if r["places"] else 1, unit=U.unit(r["unit"])), lo=lo, hi=hi, signed=r["signed"] or r["registers"] == 2, text=None, fixed=False, rate=1000 / l["every_ms"] / len(l["readings"]))
        else:
            for n, c, b in GPS: n_ = "%s_%s" % (l["name"], n); names[n_] = (6, c); f[(6, c)] = dict(name=n_, src=n_, base=b, lo=-FULL - 1, hi=FULL, signed=True, text=n if b is None else None, fixed=True, rate=1, what=n)
    for n in order:
        b = by[n]; w = "block '%s'" % n
        if b["block"] in LINES: continue
        f = {}
        for q in ins[n]:
            for k, x in flow[q].items():
                if k in f: no("%s: '%s' comes in twice, from '%s' too; give one of them another name on its way (scale: \"as\", split: \"to\")" % (w, x["name"], q))
                f[k] = dict(x)
        have = {x["name"]: k for k, x in f.items()}
        if b["block"] == "split":
            C = b.get("copies")
            if not isinstance(C, list) or not 1 <= len(C) <= 16 or not all(isinstance(c, dict) and set(c) == {"from", "to"} for c in C): no("%s: copies: 1 to 16 times {\"from\": name, \"to\": further name}" % w); C = []
            b["_t"] = []
            for c in C:
                if c["from"] not in have: no("%s: no '%s' comes in here (there are: %s)" % (w, c["from"], ", ".join(have))); continue
                k = new(c["to"], w); f[k] = dict(f[have[c["from"]]], name=c["to"]); b["_t"].append((have[c["from"]], k))
        if b["block"] == "scale":
            O = b.get("of"); b["_t"] = []
            if not isinstance(O, dict) or not 1 <= len(O) <= 16 or not all(isinstance(m, dict) for m in O.values()): no("%s: of: {name: what it means}, 1 to 16 of them" % w); O = {}
            for q, m in O.items():
                if q not in have: no("%s: no '%s' comes in here (there are: %s)" % (w, q, ", ".join(have))); continue
                k = have[q]; x = f[k]; z = "%s: %s" % (w, q)
                if x["base"] is None: no("%s: this is a time, a date or a number of satellites; there is nothing to work out" % z); continue
                if x.get("scaled"): no("%s: it is scaled already; scale it once, to what is wanted in the end" % z); continue
                try:
                    c, _ = U.clean({a: v for a, v in m.items() if a != "as"}, None if x["fixed"] else x["lo"], x["hi"]); e = constants(c)
                except U.No as er: no("%s: %s" % (z, er)); continue
                p = places(c); K = lambda r: abs(((r * (-e["K"] if e["NEG"] else e["K"])) + e["O"]) >> e["SH"]) > FULL; ends = c.get("raw") or [x["lo"], x["hi"]]
                if any(K(round(r)) for r in ends):
                    (no if "raw" in c else say.append)("%s: at the end of its range the number does not fit the word of the card (24 bits: up to 8,388,607 steps of %s)%s" % (z, U.text(F(1, 10 ** p), p), "; fewer decimal places, or a larger unit" if "raw" in c else "; then it stays at that end"))
                to = new(m["as"], w) if "as" in m else k; y = dict(f.pop(k), name=m.get("as", x["name"]), scaled=True, fixed=True, signed=True, base=dict(times=float("1e-%d" % p) if p else 1, unit=c["show"]), places=p); f[to] = y; b["_t"].append((k, to, e))
        flow[n] = f
    used = {q for v in ins.values() for q in v}; W = whole.get("watch", [])
    if not isinstance(W, list) or not all(isinstance(x, dict) for x in W): no("watch: a list is wanted"); W = []
    said = set(names) - {n for n in names if names[n][0] >= 13}; V = []
    for i, x in enumerate(W):
        w = "watch %d" % (i + 1); z = set(x) - {"at", "name", "every_ms", "names", "words", "only"}
        if z: no("%s: not known here: %s" % (w, ", ".join(sorted(map(str, z)))))
        if not isinstance(x.get("at"), str) or x["at"] not in flow: no("%s: at: there is no block '%s'" % (w, x.get("at"))); continue
        x.setdefault("name", x["at"]); x.setdefault("every_ms", 0); x.setdefault("names", {}); x.pop("words", 0); f = flow[x["at"]]
        if not word(x["name"]): no("%s: a name of small letters, digits and _ is wanted" % w); continue
        if not num(x["every_ms"], 0, 60000): no("%s: every_ms: 0 (every word) to 60000" % w); continue
        if not isinstance(x["names"], dict): no("%s: names: {name there: name on page 2}" % w); continue
        for q in set(x["names"]) - {y["name"] for y in f.values()}: no("%s: no '%s' passes there (there are: %s)" % (w, q, ", ".join(y["name"] for y in f.values())))
        if "only" in x:
            if not isinstance(x["only"], list) or not x["only"] or not all(isinstance(q, str) for q in x["only"]): no("%s: only: a list of names is wanted" % w); continue
            for q in set(x["only"]) - {y["name"] for y in f.values()}: no("%s: no '%s' passes there (there are: %s)" % (w, q, ", ".join(y["name"] for y in f.values())))
            f = {k: y for k, y in f.items() if y["name"] in x["only"]}
        ch = [k[1] for k in f]
        if x["every_ms"] and len(set(ch)) < len(ch): no("%s: every_ms does not work here: two values there have the same channel (%s). Watch every word, or watch before they come together" % (w, ", ".join(y["name"] for k, y in f.items() if ch.count(k[1]) > 1)))
        line = by[x["at"]]["block"] in LINES
        if line:
            if x["names"]: no("%s: what comes in on a line has its names already, given there" % w)
            continue                                                                  # it is reported anyway
        x["words"] = []
        for k, y in f.items():
            n = x["names"].get(y["name"], "%s_%s" % (y["name"], x["name"]) if y["name"] in said or any(y["name"] == q["name"] for v in V for q in v["words"]) else y["name"])
            if not word(n): no("%s: '%s': a name of small letters, digits and _ is wanted" % (w, n))
            elif n in said: no("%s: the name '%s' is there already" % (w, n))
            said.add(n); rate = min(y["rate"], 1000 / x["every_ms"]) if x["every_ms"] else y["rate"]
            x["words"].append(dict(name=n, passes=y["name"], group=k[0], channel=k[1], comes_from="%s, at %s" % (y["src"], x["at"]), signed=y["signed"], fixed=y["fixed"], base=y["base"], places=y.get("places"), what=y.get("what") if not y.get("scaled") else None, place=y.get("what") in ("latitude", "longitude"), lo=y["lo"], hi=y["hi"], late=round(max(2, 3.5 / rate) if y["src"] not in [z["name"] for z in flow.get("gps", {}).values()] else max(5, 3.5 / rate), 1), rate=round(rate, 3)))
        V.append(x)
    if len(V) > 14: no("%d watches; 14 is the most" % len(V))
    for n in by:
        if n not in used and not any(x.get("at") == n for x in W) and by[n]["block"] not in LINES: say.append("what '%s' gives goes nowhere, and nobody watches it" % n)
    if bad: raise N("\n".join(dict.fromkeys(bad)))
    g = G(); more = sum(q["rate"] for x in V for q in x["words"]) * 11; rate = 160 + more + sum(l["baud"] / 10 * 5 if l["protocol"] == "gps" else 1000 / l["every_ms"] * 102 for l in d["lines"])
    if rate > 0.8 * g.USB / 10 and d["report_baud"] == g.USB: d["report_baud"] = g.FAST
    c = (int(hz) * 2 + d["report_baud"]) // (d["report_baud"] * 2)
    if rate > 0.8 * d["report_baud"] / 10 or c < 4 or abs(hz / c / d["report_baud"] - 1) > 0.02: raise N("too much to watch: %.0f characters a second for the USB line. Give the watches an every_ms" % rate)
    d["blocks"] = [{k: v for k, v in b.items() if k[0] != "_"} for b in B]; d["watch"] = W; d["_g"] = dict(by=by, ins=ins, order=order, flow=flow, V=V, say=say); return d
def cost(d):
    L = []
    for b in d["_g"]["by"].values(): n = len(b.get("_t", b.get("in", []))); L += [s.replace("_N", "_%d" % next((x for x in ((2, 3, 4, 5, 6, 7, 8) if b["block"] == "join" else (1, 2, 4, 8, 16) if b["block"] == "scale" else (4, 8, 16)) if x >= n), 16)) for s in SHEETS[b["block"]]["size"]]
    L += ["report", "taps_%d" % (2 if len(d["lines"]) + len(d["_g"]["V"]) <= 2 else 4 if len(d["lines"]) + len(d["_g"]["V"]) <= 4 else 8)]; return [("%dx%s" % (L.count(x), x) if L.count(x) > 1 else x) for x in dict.fromkeys(L)]
def joiner(b): return 1 if len(b["in"]) == 2 else 2                                  # version 1 has run on the board with 2 streams and stays as it is
def files(d):
    k = {b["block"] for b in d["_g"]["by"].values()}; f = [H + "/rtl/wf_report_v2.v", H + "/rtl/wf_taps_v1.v", JOINT] + [RW4 + x for x in ("board_uart_rx.v", "board_uart_tx.v")]
    return f + [H + "/rtl/wf_join_v%d.v" % v for v in sorted({joiner(b) for b in d["_g"]["by"].values() if b["block"] == "join"})] + [H + "/rtl/wf_scale_v1.v"] * ("scale" in k) + [SPLIT] * ("split" in k) + [H + "/rtl/wf_fork_v1.v"] * any(sum(n in v for v in d["_g"]["ins"].values()) > 1 for n in d["_g"]["by"])
def inside(d, whole, cpb, clk):
    """the Verilog between the lines (wv, w0, w1, wr) and the report; whole: clocks a second"""
    g = d["_g"]; by, ins, order, V = g["by"], g["ins"], g["order"], g["V"]; L = [l["name"] for l in d["lines"]]; o = ["    // ---- the blocks. Every join is: a word (NAME_w) is there (NAME_v) until it is taken (NAME_r)"]; to = {n: [m for m in order if n in ins[m]] for n in by}; c8 = lambda k: "8'h%x%x" % k; vec = lambda L: "{%s}" % ", ".join(reversed(L))
    for n in order: o.append("    wire %s_v, %s_r; wire [31:0] %s_w;" % (n, n, n))
    for i, n in enumerate(L): o.append("    assign %s_v = wv[%d], %s_w = w%d, wr[%d] = %s_r;" % (n, i, n, i, i, n))
    if len(L) == 1: o.append("    assign wr[1] = 1'b0;")
    pv, pr = {}, {}                                                                     # for each input: who says that a word is there, and where it is taken
    for n in order:
        T = to[n]
        if not T: o.append("    assign %s_r = 1'b1;" % n)
        elif len(T) == 1: pv[n, T[0]] = n + "_v"; pr[n, T[0]] = n + "_r"
        else:
            o += ["    wire [%d:0] %s_fv, %s_fr; wire [31:0] %s_fw;     // '%s' goes to %s" % (len(T) - 1, n, n, n, n, ", ".join(T)), "    wf_fork_v1 #(.N(%d)) %s_fork (.clk(clk), .rst(rst), .v(%s_v), .w(%s_w), .r(%s_r), .qv(%s_fv), .q(%s_fw), .qr(%s_fr));" % (len(T), n, n, n, n, n, n, n)]
            for i, m in enumerate(T): pv[n, m] = "%s_fv[%d]" % (n, i); pr[n, m] = "%s_fr[%d]" % (n, i)
    for n in order:
        b = by[n]; I = ins[n]; out = ".qv(%s_v), .q(%s_w), .qr(%s_r)" % (n, n, n)
        if b["block"] in LINES: continue
        v, r = [pv[q, n] for q in I], [pr[q, n] for q in I]; w = [q + ("_fw" if len(to[q]) > 1 else "_w") for q in I]; head = ".clk(clk), .rst(rst)"; o.append("    // %s: %s, from %s" % (n, b["block"], ", ".join(I)))
        if b["block"] == "join": o.append("    wf_join_v%d #(.N(%d)) %s_block (%s, .v(%s), .w(%s), .r(%s), %s);" % (joiner(b), len(I), n, head, vec(v), vec(w), vec(r), out))
        elif b["block"] == "scale":
            t = b["_t"]; o.append("    wf_scale_v1 #(.M(%d), .NAME(%s), .NEW(%s), .K(%s), .NEG(%s), .SH(%s), .O(%s)) %s_block (%s, .v(%s), .w(%s), .r(%s), %s, .clip());" % (len(t), vec([c8(x[0]) for x in t]), vec([c8(x[1]) for x in t]), vec(["32'd%d" % x[2]["K"] for x in t]), vec(["1'b%d" % x[2]["NEG"] for x in t]), vec(["6'd%d" % x[2]["SH"] for x in t]), vec(["64'h%016X" % (x[2]["O"] & (1 << 64) - 1) for x in t]), n, head, v[0], w[0], r[0], out))
        else:
            t = b["_t"]; o += ["    wire %s_room, %s_wr; wire [31:0] %s_wd;" % (n, n, n), "    wf_split_v1 #(.M(%d)) %s_block (%s, .tab(%s), .v(%s), .w(%s), .r(%s), .room(%s_room), .wr(%s_wr), .wd(%s_wd), .busy());" % (len(t), n, head, vec(["{1'b1, %s, %s}" % (c8(a), c8(z)) for a, z in t]), v[0], w[0], r[0], n, n, n),
                               "    wf_joint_v1 #(.AW(4)) %s_queue (%s, .wr(%s_wr), .wd(%s_wd), .room(%s_room), .v(%s_v), .q(%s_w), .rd(%s_r), .peak(), .over());" % (n, head, n, n, n, n, n, n)]
    P = L + [x["at"] for x in V]; E = [0] * len(L) + [clk(x["every_ms"]) for x in V]
    o += ["    // ---- what is heard of it: place %s; at most a word every 1024 clocks" % ", ".join("%d = %s" % (i, n) for i, n in enumerate(P)),
          "    wire qv; wire [3:0] qa; wire [31:0] q; wire [15:0] lost; reg [9:0] pace = 0; always @(posedge clk) pace <= pace + 1'b1; wire take = qv && (pace == 0) && (qa < 4'd%d), seen = qv && (pace == 0) && (qa >= 4'd%d); wire [3:0] qn = qa - 4'd%d;" % (len(L), len(L), len(L)),
          "    wf_taps_v1 #(.N(%d), .EVERY(%s)) taps (.clk(clk), .rst(rst), .p(%s), .w(%s), .qv(qv), .at(qa), .q(q), .qr(pace == 0), .n_lost(lost));" % (len(P), vec(["32'd%d" % e for e in E]), vec(["%s_v && %s_r" % (n, n) for n in L] + ["%s_v && %s_r%s" % (x["at"], x["at"], " && (%s)" % " || ".join("{%s_w[27:24], %s_w[31:28]} == %s" % (x["at"], x["at"], c8((q["group"], q["channel"]))) for q in x["words"]) if "only" in x else "") for x in V]), vec([n + "_w" for n in P])),
          "    wf_report_v2 #(.CPB(%d), .SEC(%d), .ID(ID)) report (.clk(clk), .rst(rst), .b(b), .b_d(b_d), .t(t), .t_d(t_d), .x(x), .x_d(x_d), .n(n), .n_d(n_d), .d(dv), .d_d(dq), .w(take), .w_d(q), .seen(seen), .seen_d({qn, q}), .c_d(c), .s_d(lost), .tx(UART_TX));" % (cpb(d["report_baud"]), whole)]
    return o
def main(a):
    if a == ["list"]:
        for k, s in SHEETS.items(): print("%-8s %s\n         asks: %s\n         in: %s   out: %s\n         %s" % (k, s["what"], ", ".join(s["asks"]), s["ins"], s["outs"], s["passed"]))
        return 0
    return G().main(a)
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
