#!/usr/bin/env python3
"""gen_blocks_v1.py DESIGN.json [--out FOLDER] [--check] | list : the second way in (bridges/docs/PLAN_BLOCK_ROUTE_v1.md): a design described by its blocks, how they are joined, and what is watched.

    python3 front/gen_blocks_v1.py list                                  the blocks there are, and what each asks
    python3 front/gen_blocks_v1.py front/blocks/two_lines_blocks.json    -> front/made/two_lines_blocks/, as gen_lines_v2.py makes it

  "blocks": [{"name": "meters", "block": "modbus", "readings": [...]},                       lines: the same words as in gen_lines_v2.py
             {"name": "in_bar", "block": "scale", "in": "meters", "of": {"unit_1": {"raw": [0, 255], "real": [0, 100], "unit": "bar", "show": "atm", "places": 1, "as": "unit_1_atm"}}},
             {"name": "again", "block": "split", "in": "in_bar", "copies": [{"from": "unit_2", "to": "unit_2_too"}]},
             {"name": "all", "block": "join", "in": ["again", "gps"]},
             {"name": "chart", "block": "nmea_out", "in": "all", "send": ["unit_1_atm", "gps_speed"], "baud": 9600}],       a line out: $PSNS,0,... is the first of them
  "watch":  [{"at": "all", "name": "all", "every_ms": 500, "only": ["unit_1_atm"], "names": {"unit_1_atm": "pressure"}}]
What comes in on a line is always on page 2 under its own name. A watch further on adds what passes there: NAME_WATCH, or the name given in "names"; "only" picks some of them.
An output may feed several blocks (a fork is put in). No circles: blocks that wait for each other could stand still for ever.
The lines, pins, build script, wiring, ESP32 sketch and load come from gen_lines_v2.py; only the inside is written here.
"""
import copy, json, math, os, re, sys
from fractions import Fraction as F
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H]; import units_v1 as U
R = H + "/.."; JOINT = R + "/wirefab-stack/builds/wfstk1/rtl/wf_joint_v1.v"; SPLIT = R + "/wirefab-stack/builds/wfstk4/rtl/wf_split_v1.v"; RW4 = R + "/bridges/builds/rw4/rtl/"
SHEETS = json.load(open(H + "/block_sheets.json")); LINES = ("modbus", "gps"); OUTS = ("nmea_out", "servo"); TURN = ("servo", "joint"); OUT_BAUDS = (4800, 9600, 19200, 38400, 57600, 115200); FULL = 8388607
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
        b.setdefault("name", "%s_%d" % (b["block"], i + 1)); [b.pop(k, 0) for k in ("sends", "room", "heard", "moves", "place", "alarm")]
        if not word(b["name"]): bad.append("block %d: a name of small letters, digits and _ is wanted" % (i + 1)); continue
        x = set(b) - set(SHEETS[b["block"]]["asks"]) - {"name", "block"}
        if x: bad.append("block '%s': not known here: %s (known: %s)" % (b["name"], ", ".join(sorted(map(str, x))), ", ".join(SHEETS[b["block"]]["asks"])))
    if bad: raise N("\n".join(bad))
    n = [b["name"] for b in B]; x = sorted({q for q in n if n.count(q) > 1})
    if x: raise N("two blocks with the name '%s'" % "', '".join(x))
    L = [b for b in B if b["block"] in LINES]
    if not 1 <= len(L) <= 2: raise N("blocks: one or two lines (modbus, gps) are wanted; here are %d" % len(L))
    return dict({k: d[k] for k in ("name", "what", "board") if k in d}, lines=[dict({k: v for k, v in b.items() if k != "block"}, protocol=b["block"]) for b in L]), d
def spare_pin(d):
    """a free pin for something that goes out, or None"""
    g = G(); free, seen = g.free_pins(g.man_v1.card(d["board"])); used = [v for l in d["lines"] for v in l["pins"].values()] + [str(x["pins"]["out"]) for x in d["_outs"] if isinstance(x.get("pins"), dict) and "out" in x["pins"]]
    free = [p for p in free if p not in used]; free.sort(key=lambda p: ("(out)" not in seen[p], seen[p] != "")); return free[0] if free else None
def turn(d, b, f, names, no, say, hz):
    """a servo: its questions, its pin, the numbers for the card, and for the PC what pulse belongs to what came in. A joint asks some more"""
    w = "block '%s'" % b["name"]; have = {x["name"]: (k, x) for k, x in f.items()}; pair = lambda v: isinstance(v, list) and len(v) == 2 and all(isinstance(q, (int, float)) and not isinstance(q, bool) and abs(q) < 1e9 for q in v)
    if b.setdefault("of", next(iter(have)) if len(have) == 1 else None) not in have: return no("%s: of: which value turns it? There are: %s" % (w, ", ".join(have)))
    k, x = have[b["of"]]
    if x["base"] is None: return no("%s: a time, a date or a number of satellites turns no servo" % w)
    b.setdefault("range", [0, 180]); b.setdefault("pulse_us", [500, 2500]); b.setdefault("pins", {})
    if not pair(b["range"]) or b["range"][0] == b["range"][1]: return no("%s: range: the value at one end and at the other, two different numbers" % w)
    if not pair(b["pulse_us"]) or not all(400 <= q <= 2600 for q in b["pulse_us"]) or b["pulse_us"][1] - b["pulse_us"][0] < 100: return no("%s: pulse_us: two widths between 400 and 2600, the smaller first (500 and 2500 for most small servos)" % w)
    lo, hi = sorted(b["range"]); b.setdefault("stops", [round(lo + (hi - lo) / 18, 3), round(hi - (hi - lo) / 18, 3)])
    if not pair(b["stops"]) or not lo <= b["stops"][0] < b["stops"][1] <= hi: return no("%s: stops: how far it may turn, two numbers within %g and %g, the smaller first" % (w, lo, hi))
    need = 2.5 * 1000 / x["rate"]; b.setdefault("quiet_ms", max(1000, math.ceil(need / 100) * 100))
    if not isinstance(b["quiet_ms"], int) or isinstance(b["quiet_ms"], bool) or not 1 <= b["quiet_ms"] <= 60000: return no("%s: quiet_ms: after how long without a value, 1 to 60000" % w)
    if b["quiet_ms"] < need: return no("%s: quiet_ms: the value comes only every %.0f ms; %d would be taken for silence. %d or more" % (w, 1000 / x["rate"], b["quiet_ms"], math.ceil(need)))
    b.setdefault("quiet", (b["stops"][0] + b["stops"][1]) / 2); q = b["quiet"]
    if q not in ("hold", "loose") and not (isinstance(q, (int, float)) and not isinstance(q, bool) and b["stops"][0] <= q <= b["stops"][1]): return no("%s: quiet: what it does when no value comes: a place within its stops (%g to %g), \"hold\", or \"loose\"" % (w, *b["stops"]))
    if not isinstance(b["pins"], dict) or set(b["pins"]) - {"out"}: return no("%s: pins: only out" % w)
    b["pins"] = {"out": str(b["pins"]["out"]) if "out" in b["pins"] else spare_pin(d)}
    if b["pins"]["out"] is None: return no("%s: no free pin left for it" % w)
    N = lambda v: F(repr(v)); (r0, r1), (u0, u1) = map(N, b["range"]), map(N, b["pulse_us"]); s = (u1 - u0) / (r1 - r0); us = lambda v: u0 + (N(v) - r0) * s; mhz = F(round(hz), 10 ** 6)      # us: the width for a value
    def sums(k, x):
        """from a value to clocks: for the card; and from what came in on the line to us: for the PC"""
        one = F(1, 10 ** x["places"]) if x.get("scaled") else N(x["base"]["times"]); kc = one * s * mhz; oc = (u0 - r0 * s) * mhz; K, O = round(abs(kc) * 65536), round(oc * 65536) + 32768; ko = x.get("ko", (F(1), F(0)))
        if not 0 < K < 2 ** 32 or abs(O) >= 2 ** 62 or abs(F(K, 65536) / abs(kc) - 1) * max(abs(r0), abs(r1)) / one * abs(kc) > mhz * 2: no("%s: its range does not fit '%s'" % (w, x["name"]))
        return ("8'h%x%x" % k, "32'd%d" % (K & 0xFFFFFFFF), "1'b%d" % (kc < 0), "64'h%016X" % (O & (1 << 64) - 1)), dict(of=list(names[x["src"]]), signed=x["signed"] if not x.get("scaled") else x["raw_signed"], k=str(ko[0] * one * s), o=str((ko[1] * one - r0) * s + u0), src=x["src"])
    C, M = sums(k, x); a, z = sorted((us(b["stops"][0]), us(b["stops"][1]))); ck = lambda v: round(v * mhz); mode = {"hold": 0, "loose": 1}.get(q, 2); safe = us(q) if mode == 2 else (a + z) / 2
    b["_t"] = [k]; b["_p"] = dict(NAME=C[0], K=C[1], NEG=C[2], O=C[3], LO="20'd%d" % ck(a), HI="20'd%d" % ck(z), SAFE="20'd%d" % ck(safe), FRAME="20'd%d" % ck(20000), QUIET="32'd%d" % round(hz * b["quiet_ms"] / 1000), MODE="2'd%d" % mode)
    b["moves"] = dict({q: v for q, v in M.items() if q != "src"}, lo=round(float(a), 2), hi=round(float(z), 2), safe=round(float(safe), 2) if mode == 2 else None, src=x["src"])
    if b["block"] == "servo": return
    if b.get("sees") not in have or b["sees"] == b["of"]: return no("%s: sees: which value says where the arm really is? There are: %s" % (w, ", ".join(q for q in have if q != b["of"])))
    k2, x2 = have[b["sees"]]; good = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool); wide = hi - lo; unit = lambda x: (x["base"] or {}).get("unit", "")
    if x2["base"] is None or unit(x2) != unit(x): return no("%s: '%s' and '%s' must be in the same unit (%s and %s)" % (w, b["of"], b["sees"], unit(x) or "none", unit(x2) or "none"))
    if b["quiet_ms"] < 2.5 * 1000 / x2["rate"]: return no("%s: quiet_ms: '%s' comes only every %.0f ms; %d or more" % (w, b["sees"], 1000 / x2["rate"], math.ceil(2.5 * 1000 / x2["rate"])))
    b.setdefault("per_s", round(wide / 4, 3)); b.setdefault("within", round(wide / 12, 3)); b.setdefault("after_ms", 1500); b.setdefault("then", "loose")
    if not good(b["per_s"]) or not wide / 200 <= b["per_s"] <= wide * 20: return no("%s: per_s: how far it may go in a second, %g to %g" % (w, wide / 200, wide * 20))
    if not good(b["within"]) or not wide / 100 <= b["within"] <= wide / 2: return no("%s: within: how far off is still right, %g to %g" % (w, wide / 100, wide / 2))
    if not isinstance(b["after_ms"], int) or isinstance(b["after_ms"], bool) or not 100 <= b["after_ms"] <= 60000: return no("%s: after_ms: for how long it may be off, 100 to 60000" % w)
    if b["then"] not in ("loose", "tell"): return no("%s: then: what it does at an alarm: \"loose\" (it lets go) or \"tell\" (it only says so)" % w)
    C2, M2 = sums(k2, x2); step = max(1, round(N(b["per_s"]) * abs(s) * mhz / 50)); b["_p"].update(SEES=C2[0], K2=C2[1], NEG2=C2[2], O2=C2[3], STEP="20'd%d" % step, WITHIN="20'd%d" % ck(N(b["within"]) * abs(s)), AFTER="32'd%d" % round(hz * b["after_ms"] / 1000), TELL="32'd%d" % round(hz / 2), LOOSE="1'b%d" % (b["then"] == "loose"))
    b["place"] = dict(M2, within=round(float(N(b["within"]) * abs(s)), 2), step=round(float(step / mhz), 3))
def pages(d):
    """a page for each joint: where it shall be, where it is, and whether that is right. {file: text}"""
    o = {}
    for b in d["blocks"]:
        if b["block"] != "joint" or not b.get("alarm"): continue
        n = {q["passes"]: q["name"] for x in d["watch"] for q in x.get("words", [])}; W = [n.get(b["of"]), n.get(b["sees"]), n.get(b["name"] + "_alarm")]
        if None in W: continue
        t = open(H + "/joint_page_v1.html").read()
        for a, v in (("%NAME%", b["name"]), ("%DESIGN%", d["name"]), ("%WANT%", W[0]), ("%IS%", W[1]), ("%ALARM%", W[2]), ("%LO%", "%g" % min(b["range"])), ("%HI%", "%g" % max(b["range"])), ("%STOPLO%", "%g" % b["stops"][0]), ("%STOPHI%", "%g" % b["stops"][1]), ("%WITHIN%", "%g" % b["within"])): t = t.replace(a, v)
        o[b["name"] + ".html"] = t
    return o
def send_out(d, b, f, names, no, say, hz):
    """a line out: its questions, its pin, and for the PC what each number in its sentences is"""
    w = "block '%s'" % b["name"]; have = {x["name"]: (k, x) for k, x in f.items()}; g = G(); hidden = [x["name"] for x in f.values() if x.get("what") in ("latitude", "longitude")]
    if "send" not in b:
        b["send"] = [n for n in have if n not in hidden][:16]
        if set(hidden) & set(have): say.append("what '%s' sends was not picked: everything that comes in, but not the position" % b["name"])
    S = b["send"]; b.setdefault("baud", 9600); b.setdefault("every_ms", 0); b.setdefault("pins", {})
    if not isinstance(S, list) or not 1 <= len(S) <= 16 or not all(isinstance(q, str) for q in S): return no("%s: send: 1 to 16 names are wanted" % w)
    for q in S:
        if q not in have: no("%s: no '%s' comes in here (there are: %s)" % (w, q, ", ".join(have)))
    if len(set(S)) < len(S): no("%s: send: the same name twice" % w)
    if b["baud"] not in OUT_BAUDS or isinstance(b["baud"], bool): return no("%s: %s baud can not be done; %s" % (w, b["baud"], ", ".join(map(str, OUT_BAUDS))))
    c = (int(hz) * 2 + b["baud"]) // (b["baud"] * 2)
    if c < 4 or c > 65535 or abs(hz / c / b["baud"] - 1) > 0.02: no("%s: %d baud can not be made well enough out of this card's %g MHz" % (w, b["baud"], hz / 1e6))
    if not isinstance(b["every_ms"], int) or isinstance(b["every_ms"], bool) or not 0 <= b["every_ms"] <= 60000: return no("%s: every_ms: 0 (every value) to 60000" % w)
    if not isinstance(b["pins"], dict) or set(b["pins"]) - {"out"}: return no("%s: pins: only out" % w)
    if "out" in b["pins"]: b["pins"]["out"] = str(b["pins"]["out"])
    else:
        p = spare_pin(d)
        if not p: return no("%s: no free pin left for it" % w)
        b["pins"]["out"] = p
    if any(q not in have for q in S): return
    b["_t"] = [have[q][0] for q in S]; b["sends"] = []; need = 0
    for i, q in enumerate(S):
        k, x = have[q]; ko = x.get("ko", (F(1), F(0))); p = x["places"] if x.get("places") is not None else 0; u = x["base"]
        if not x.get("scaled") and u: p = max(0, round(-math.log10(u["times"])))
        b["sends"].append(dict(number=i, name=q, unit=u["unit"] if u and "unit" in u else "", places=p, of=list(names[x["src"]]), signed=x["signed"] if not x.get("scaled") else x["raw_signed"], k=str(F(ko[0])), o=str(F(ko[1])), rate=round(min(x["rate"], 1000 / b["every_ms"]) if b["every_ms"] else x["rate"], 3))); need += b["sends"][-1]["rate"] * 22
    b["room"] = need <= 0.9 * b["baud"] / 10; b["heard"] = g.listens(dict(d, blocks=[b]))
    if not b["room"]: say.append("'%s': %d baud does not carry every value (up to %.0f characters a second, and there is room for %.0f). Each time it has room it sends the newest. To choose yourself: every_ms, or a higher speed" % (b["name"], b["baud"], need, b["baud"] / 10))
    if set(S) & set(hidden): say.append("'%s' sends your position out on a wire" % b["name"])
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
            if isinstance(q, str) and q in by and by[q]["block"] in OUTS: no("%s: in: '%s' sends out of the card and gives nothing on; take from what comes before it" % (w, q))
            if not isinstance(q, str) or q not in by: no("%s: in: there is no block '%s'" % (w, q))
        if len(set(map(str, I))) < len(I): no("%s: the same block twice at its inputs" % w)
        ins[b["name"]] = [q for q in I if isinstance(q, str) and q in by]
    if sum(b["block"] in TURN for b in B) > 2: no("more than two servos: two are made so far")
    if sum(b["block"] == "nmea_out" for b in B) > 1: no("two lines out: one is made so far")
    if bad: raise N("\n".join(bad))
    d["_outs"] = [b for b in B if b["block"] in OUTS + ("joint",)]; order = []; left = list(by)                                                       # from the lines on; what is left over stands in a circle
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
        if b["block"] in OUTS: (send_out if b["block"] == "nmea_out" else turn)(d, b, f, names, no, say, hz); flow[n] = {}; continue
        if b["block"] == "joint":
            turn(d, b, f, names, no, say, hz); k = new(n + "_alarm", w)
            if "_p" in b: b["_p"]["OUT"] = "8'h%x%x" % k
            flow[n] = {k: dict(name=n + "_alarm", src=n + "_alarm", base=None, lo=0, hi=3, signed=False, text="joint", fixed=True, rate=2, what="joint")}; continue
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
                to = new(m["as"], w) if "as" in m else k; y = dict(f.pop(k), name=m.get("as", x["name"]), scaled=True, fixed=True, signed=True, raw_signed=x["signed"], base=dict(times=float("1e-%d" % p) if p else 1, unit=c["show"]), places=p, ko=[z * 10 ** p for z in U.line_of(c)["shown"]]); f[to] = y; b["_t"].append((k, to, e))
        flow[n] = f
    used = {q for v in ins.values() for q in v}; W = whole.get("watch", [])
    if not isinstance(W, list) or not all(isinstance(x, dict) for x in W): no("watch: a list is wanted"); W = []
    said = set(names) - {n for n in names if names[n][0] >= 13}; V = []
    for i, x in enumerate(W):
        w = "watch %d" % (i + 1); z = set(x) - {"at", "name", "every_ms", "names", "words", "only"}
        if z: no("%s: not known here: %s" % (w, ", ".join(sorted(map(str, z)))))
        if not isinstance(x.get("at"), str) or x["at"] not in flow: no("%s: at: there is no block '%s'" % (w, x.get("at"))); continue
        if by[x["at"]]["block"] in OUTS: no("%s: at: '%s' sends out of the card; watch what comes before it" % (w, x["at"])); continue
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
    for b in B:
        if b["block"] == "joint": b["alarm"] = next(([i, q["group"], q["channel"]] for i, x in enumerate(V) for q in x["words"] if q["passes"] == b["name"] + "_alarm" and not x["every_ms"]), None)
        if b["block"] == "joint" and not b["alarm"]: say.append("nobody watches the alarm of '%s': put a watch at it, then page 2 shows it and the test compares it" % b["name"])
    if len(V) > 14: no("%d watches; 14 is the most" % len(V))
    for n in by:
        if n not in used and not any(x.get("at") == n for x in W) and by[n]["block"] not in LINES + OUTS: say.append("what '%s' gives goes nowhere, and nobody watches it" % n)
    if bad: raise N("\n".join(dict.fromkeys(bad)))
    g = G(); more = sum(q["rate"] for x in V for q in x["words"]) * 11; rate = 160 + more + sum(l["baud"] / 10 * 5 if l["protocol"] == "gps" else 1000 / l["every_ms"] * 102 for l in d["lines"])
    if rate > 0.8 * g.USB / 10 and d["report_baud"] == g.USB: d["report_baud"] = g.FAST
    c = (int(hz) * 2 + d["report_baud"]) // (d["report_baud"] * 2)
    if rate > 0.8 * d["report_baud"] / 10 or c < 4 or abs(hz / c / d["report_baud"] - 1) > 0.02: raise N("too much to watch: %.0f characters a second for the USB line. Give the watches an every_ms" % rate)
    d.pop("_outs"); d["blocks"] = [{k: v for k, v in b.items() if k[0] != "_"} for b in B]; d["watch"] = W; d["_g"] = dict(by=by, ins=ins, order=order, flow=flow, V=V, say=say); return d
def cost(d):
    L = []
    for b in d["_g"]["by"].values(): n = max(1, len(b.get("_t", b.get("in", [])))); L += [s.replace("_N", "_%d" % next((x for x in ((2, 3, 4, 5, 6, 7, 8) if b["block"] == "join" else (1, 2, 4, 8, 16) if b["block"] == "scale" else (2, 4, 8, 16) if b["block"] in OUTS else (4, 8, 16)) if x >= n), 16)) for s in SHEETS[b["block"]]["size"]]
    L += ["report", "taps_%d" % (2 if len(d["lines"]) + len(d["_g"]["V"]) <= 2 else 4 if len(d["lines"]) + len(d["_g"]["V"]) <= 4 else 8)]; return [("%dx%s" % (L.count(x), x) if L.count(x) > 1 else x) for x in dict.fromkeys(L)]
def joiner(b): return 1 if len(b["in"]) == 2 else 2                                  # version 1 has run on the board with 2 streams and stays as it is
def files(d):
    k = {b["block"] for b in d["_g"]["by"].values()}; f = [H + "/rtl/wf_report_v2.v", H + "/rtl/wf_taps_v1.v", JOINT] + [RW4 + x for x in ("board_uart_rx.v", "board_uart_tx.v")]
    return f + [H + "/rtl/wf_join_v%d.v" % v for v in sorted({joiner(b) for b in d["_g"]["by"].values() if b["block"] == "join"})] + [H + "/rtl/wf_scale_v1.v"] * ("scale" in k) + [SPLIT] * ("split" in k) + ([H + "/rtl/wf_newest_v1.v", R + "/bridges/builds/rw1/rtl/wf_nmea_tx_v1.v"] if "nmea_out" in k else []) + [H + "/rtl/wf_servo_v1.v"] * ("servo" in k) + [H + "/rtl/wf_servo_v2.v"] * ("joint" in k) + [H + "/rtl/wf_fork_v1.v"] * any(sum(n in v for v in d["_g"]["ins"].values()) > 1 for n in d["_g"]["by"])
def inside(d, whole, cpb, clk):
    """the Verilog between the lines (wv, w0, w1, wr) and the report; whole: clocks a second"""
    g = d["_g"]; by, ins, order, V = g["by"], g["ins"], g["order"], g["V"]; L = [l["name"] for l in d["lines"]]; o = ["    // ---- the blocks. Every join is: a word (NAME_w) is there (NAME_v) until it is taken (NAME_r)"]; to = {n: [m for m in order if n in ins[m]] for n in by}; c8 = lambda k: "8'h%x%x" % k; vec = lambda L: "{%s}" % ", ".join(reversed(L))
    for n in order:
        if by[n]["block"] not in OUTS: o.append("    wire %s_v, %s_r; wire [31:0] %s_w;" % (n, n, n))
    for i, n in enumerate(L):
        u = [r["channel"] for r in d["lines"][i].get("readings", []) if r["registers"] == 1 and not r["signed"]]; x = "w%d" % i       # the line gives 16 bits with sign; for a register that is never below 0 the blocks get them without
        if u: x = "{w%d[31:24], (%s) ? 8'd0 : w%d[23:16], w%d[15:0]}" % (i, " || ".join("w%d[31:28] == 4'd%d" % (i, c) for c in u), i, i)
        o.append("    assign %s_v = wv[%d], %s_w = %s, wr[%d] = %s_r;" % (n, i, n, x, i, n))
    if len(L) == 1: o.append("    assign wr[1] = 1'b0;")
    pv, pr = {}, {}                                                                     # for each input: who says that a word is there, and where it is taken
    for n in order:
        T = to[n]
        if by[n]["block"] in OUTS: continue
        if not T: o.append("    assign %s_r = 1'b1;" % n)
        elif len(T) == 1: pv[n, T[0]] = n + "_v"; pr[n, T[0]] = n + "_r"
        else:
            o += ["    wire [%d:0] %s_fv, %s_fr; wire [31:0] %s_fw;     // '%s' goes to %s" % (len(T) - 1, n, n, n, n, ", ".join(T)), "    wf_fork_v1 #(.N(%d)) %s_fork (.clk(clk), .rst(rst), .v(%s_v), .w(%s_w), .r(%s_r), .qv(%s_fv), .q(%s_fw), .qr(%s_fr));" % (len(T), n, n, n, n, n, n, n)]
            for i, m in enumerate(T): pv[n, m] = "%s_fv[%d]" % (n, i); pr[n, m] = "%s_fr[%d]" % (n, i)
    for n in order:
        b = by[n]; I = ins[n]; out = ".qv(%s_v), .q(%s_w), .qr(%s_r)" % (n, n, n)
        if b["block"] in LINES: continue
        v, r = [pv[q, n] for q in I], [pr[q, n] for q in I]; w = [q + ("_fw" if len(to[q]) > 1 else "_w") for q in I]; head = ".clk(clk), .rst(rst)"; o.append("    // %s: %s, from %s" % (n, b["block"], ", ".join(I)))
        if b["block"] in TURN:
            i = [x["name"] for x in g["by"].values() if x["block"] in TURN].index(n); J = b["block"] == "joint"
            o += ["    //   '%s' from %g to %g: %g to %g us; stops at %g and %g; after %d ms without a value: %s" % (b["of"], *b["range"], *b["pulse_us"], *b["stops"], b["quiet_ms"], {"hold": "stays", "loose": "no more pulses"}.get(b["quiet"], "to %s" % b["quiet"])), "    assign %s = 1'b1;" % r[0]] + ([
                  "    //   it glides, %g a second; '%s' says where it is; more than %g off for %d ms is an alarm%s" % (b["per_s"], b["sees"], b["within"], b["after_ms"], ": it lets go" if b["then"] == "loose" else "")] if J else []) + [
                  ("    wf_servo_v2 #(%s) %s_block (%s, .v(%s), .w(%s), .pwm(SERVO%d), .ov(" + n + "_v), .ow(" + n + "_w), .ord(" + n + "_r));" if J else "    wf_servo_v1 #(%s) %s_block (%s, .v(%s), .w(%s), .pwm(SERVO%d), .live());") % (", ".join(".%s(%s)" % z for z in b["_p"].items()), n, head, v[0], w[0], i)]
            continue
        if b["block"] in OUTS:
            i = [x["name"] for x in g["by"].values() if x["block"] == "nmea_out"].index(n)
            o += ["    //   %s" % ", ".join("$PSNS,%d = %s" % (q["number"], q["name"]) for q in b["sends"]), "    wire %s_nv, %s_nr, %s_tv, %s_busy; wire [31:0] %s_nw; wire [7:0] %s_tb; assign %s = 1'b1;     // never holds anything up" % (n, n, n, n, n, n, r[0]),
                  "    wf_newest_v1 #(.M(%d), .NAME(%s), .EVERY(32'd%d)) %s_block (%s, .v(%s), .w(%s), .qv(%s_nv), .q(%s_nw), .qr(%s_nr), .n_over());" % (len(b["_t"]), vec([c8(k) for k in b["_t"]]), clk(b["every_ms"]), n, head, v[0], w[0], n, n, n),
                  "    wf_nmea_tx_v1 %s_text (%s, .word(%s_nw), .wv(%s_nv), .wr(%s_nr), .t_id(), .t_entry(3'd1), .b(%s_tb), .bv(%s_tv), .blast(), .br(!%s_busy), .ev_no(), .ev_why(), .ev_id(), .n_ok(), .n_none(), .n_fit());" % (n, head, n, n, n, n, n, n),
                  "    board_uart_tx #(.CPB(%d)) %s_line (.clk(clk), .start(%s_tv), .data(%s_tb), .tx(OUT%d_TX), .busy(%s_busy));" % (cpb(b["baud"]), n, n, n, i, n)]
            continue
        if b["block"] == "join": o.append("    wf_join_v%d #(.N(%d)) %s_block (%s, .v(%s), .w(%s), .r(%s), %s);" % (joiner(b), len(I), n, head, vec(v), vec(w), vec(r), out))
        elif b["block"] == "scale":
            t = b["_t"]; o.append("    wf_scale_v1 #(.M(%d), .NAME(%s), .NEW(%s), .K(%s), .NEG(%s), .SH(%s), .O(%s)) %s_block (%s, .v(%s), .w(%s), .r(%s), %s, .clip());" % (len(t), vec([c8(x[0]) for x in t]), vec([c8(x[1]) for x in t]), vec(["32'd%d" % x[2]["K"] for x in t]), vec(["1'b%d" % x[2]["NEG"] for x in t]), vec(["6'd%d" % x[2]["SH"] for x in t]), vec(["64'h%016X" % (x[2]["O"] & (1 << 64) - 1) for x in t]), n, head, v[0], w[0], r[0], out))
        else:
            t = b["_t"]; o += ["    wire %s_room, %s_wr; wire [31:0] %s_wd;" % (n, n, n), "    wf_split_v1 #(.M(%d)) %s_block (%s, .tab(%s), .v(%s), .w(%s), .r(%s), .room(%s_room), .wr(%s_wr), .wd(%s_wd), .busy());" % (len(t), n, head, vec(["{1'b1, %s, %s}" % (c8(a), c8(z)) for a, z in t]), v[0], w[0], r[0], n, n, n),
                               "    wf_joint_v1 #(.AW(4)) %s_queue (%s, .wr(%s_wr), .wd(%s_wd), .room(%s_room), .v(%s_v), .q(%s_w), .rd(%s_r), .peak(), .over());" % (n, head, n, n, n, n, n, n)]
    P = L + [x["at"] for x in V]; E = [0] * len(L) + [clk(x["every_ms"]) for x in V]
    o += ["    // ---- what is heard of it: place %s; at most a word every 1024 clocks" % ", ".join("%d = %s" % (i, n) for i, n in enumerate(P)),
          "    wire qv; wire [3:0] qa; wire [31:0] q; wire [15:0] lost; reg [9:0] pace = 0; always @(posedge clk) pace <= pace + 1'b1; wire take = qv && (pace == 0) && (qa < 4'd%d), seen = qv && (pace == 0) && (qa >= 4'd%d); wire [3:0] qn = qa - 4'd%d;" % (len(L), len(L), len(L)),
          "    wf_taps_v1 #(.N(%d), .EVERY(%s)) taps (.clk(clk), .rst(rst), .p(%s), .w(%s), .qv(qv), .at(qa), .q(q), .qr(pace == 0), .n_lost(lost));" % (len(P), vec(["32'd%d" % e for e in E]), vec(["%s_v && %s_r" % (n, n) for n in L] + ["%s_v && %s_r%s" % (x["at"], x["at"], " && (%s)" % " || ".join("{%s_w[27:24], %s_w[31:28]} == %s" % (x["at"], x["at"], c8((q["group"], q["channel"]))) for q in x["words"]) if "only" in x else "") for x in V]), vec(["w%d" % i if any(r["registers"] == 1 and not r["signed"] for r in d["lines"][i].get("readings", [])) else n + "_w" for i, n in enumerate(L)] + [x["at"] + "_w" for x in V])),
          "    wf_report_v2 #(.CPB(%d), .SEC(%d), .ID(ID)) report (.clk(clk), .rst(rst), .b(b), .b_d(b_d), .t(t), .t_d(t_d), .x(x), .x_d(x_d), .n(n), .n_d(n_d), .d(dv), .d_d(dq), .w(take), .w_d(q), .seen(seen), .seen_d({qn, q}), .c_d(c), .s_d(lost), .tx(UART_TX));" % (cpb(d["report_baud"]), whole)]
    return o
def main(a):
    if a == ["list"]:
        for k, s in SHEETS.items(): print("%-8s %s\n         asks: %s\n         in: %s   out: %s\n         %s" % (k, s["what"], ", ".join(s["asks"]), s["ins"], s["outs"], s["passed"]))
        return 0
    return G().main(a)
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
