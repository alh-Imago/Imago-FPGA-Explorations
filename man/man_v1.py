#!/usr/bin/env python3
"""man_v1.py: the MAN files: what our boards and modules are, where their pins are and how to count to them. No extra packages.
    python3 man_v1.py                     the boards, modules and wiring plans there are
    python3 man_v1.py show tang           a board: sizes, clock, every pin with its place
    python3 man_v1.py free tang           only the pins that nothing else on the board uses
    python3 man_v1.py find tang 72        where a pin is
    python3 man_v1.py wires rw4           the wiring of a plan, with places to count to, and what to look out for
    python3 man_v1.py pins rw4            the pin file of the build, whole
    python3 man_v1.py target kintex blink the pin file of a design for another board, in that maker's form
    python3 man_v1.py header kintex       what the Verilog of a design needs to know of the board (clock, lights, sizes)
    python3 man_v1.py cards [WORD]        the cards gathered from the net, all or those with WORD in name or chip
    python3 man_v1.py check               looks through everything
A plan that would do harm is refused. A name can be shortened as long as only one fits."""
import glob, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); OWN = os.environ.get("IMAGO_OWN", H + "/own")       # own: cards the user added (add_v1.py)
GIVES = ("io", "io, with care", "out only"); TAKES = ("io", "io, with care", "in only")
def load(p): return json.load(open(p))
def things(): return {d["id"]: d for d in map(load, sorted(glob.glob(H + "/boards/*.json")) + sorted(glob.glob(H + "/modules/*.json")) + sorted(glob.glob(OWN + "/boards/*.json")))}
def plans(): return {os.path.basename(p)[:-5]: load(p) for p in sorted(glob.glob(H + "/plans/*.json"))}
def library():
    """the gathered cards (man/cards, see its README): {id: path}. Read only when asked for: they are many, and none has been tried by us"""
    return {os.path.basename(p)[:-5]: p for p in sorted(glob.glob(H + "/cards/*.json"))}
def card(name, D=None):
    """a board by its name: ours and the user's own first, then the gathered ones"""
    D = things() if D is None else D; B = library(); n = name.lower().replace(" ", "-").replace("_", "-")
    try: return pick(name, D)
    except SystemExit as e:
        if "which one?" in str(e): raise
    m = [n] if n in B else [k for k in B if all(w in k for w in n.split("-"))]
    if len(m) == 1: return load(B[m[0]])
    raise SystemExit("'%s': %s" % (name, "which one? " + ", ".join(m) if m else "not there. Ours: %s. And %d gathered ones: python3 man/man_v1.py cards [WORD]. Or put it in: man/add_v1.py" % (", ".join(D), len(B))))
def pick(name, D):
    if name in D: return D[name]
    n = name.lower(); x = [k for k in D if str(D[k].get("short", "")).lower() == n]
    if len(x) == 1: return D[x[0]]
    m = [k for k in D if k.lower().startswith(n) or str(D[k].get("short", "")).lower().startswith(n)] or [k for k in D if n in k.lower() or n in str(D[k].get("short", "")).lower()]
    if len(m) != 1: raise SystemExit("'%s': %s" % (name, "which one? " + ", ".join(m) if m else "not there. There are: " + ", ".join(D)))
    return D[m[0]]
def places(d, pin): return [(r, p) for r in d["rows"] for p in r["pins"] if p["pin"] == str(pin)]
def nth(n): return "%d%s" % (n, "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))
def where(r, p): return p["pin"] if r["count"].startswith("by name") else "%s, %s %s" % (r["name"], nth(p["n"]), r["count"]) if r["count"].split()[0] in ("up", "down") else "%s, pin %d" % (r["name"], p["n"])
class Plan:
    """a plan with every wire end found; .bad = why it must not be wired, .mind = what to look out for"""
    def __init__(s, plan, T=None):
        T = T or things(); s.plan = plan; s.bad = []; s.mind = []; s.B = {}; s.W = []
        for k, i in plan["boards"].items():
            if i in T: s.B[k] = T[i]
            else: s.bad.append("no file for '%s'" % i)
        s.names = {k: plan.get("names", {}).get(k, d["short"]) for k, d in s.B.items()}
        if s.bad: return
        at = lambda e: (e.partition(":")[0], e.partition(":")[2]); used = {}
        for w in plan["wires"]:                                                    # signals first: a ground or supply is then taken where 'first' says, else next to them
            for e in (w["from"], w["to"]): used.setdefault(at(e)[0], []).append(at(e)[1])
        def end(e):
            k, pin = at(e)
            if k not in s.B: s.bad.append("%s: no such board in the plan" % e); return None
            L = places(s.B[k], pin)
            if not L: s.bad.append("%s has no pin '%s'" % (s.names[k], pin)); return None
            near = [(r["name"], p["n"]) for q in used[k] for r, p in places(s.B[k], q) if p["kind"] not in ("ground", "supply out")]
            return (k,) + min(L, key=lambda x: (x[1].get("take") != "first", min([abs(x[1]["n"] - n) + 100 * (x[0]["name"] != a) for a, n in near] or [0])))
        for w in plan["wires"]:
            a, b = end(w["from"]), end(w["to"])
            if a and b: s.W.append((w["id"], a, b)); s.wire(w["id"], a, b)
        if len(s.W) != len(plan["wires"]): return
        seen = {}
        for n, a, b in s.W:
            for k, r, p in (a, b):
                if p["kind"] in GIVES + TAKES + ("line",): seen.setdefault((k, p["pin"]), []).append(n)
        for (k, pin), L in seen.items():
            if len(L) > 1: s.bad.append("%s pin %s is used %d times: %s" % (s.names[k], pin, len(L), ", ".join(L)))
        g = {k: k for k in s.B}                                                    # all grounds must hang together
        def root(k): return k if g[k] == k else root(g[k])
        for n, a, b in s.W:
            if a[2]["kind"] == b[2]["kind"] == "ground": g[root(a[0])] = root(b[0])
        if len({root(k) for k in g}) > 1: s.bad.append("the grounds of the boards are not all joined")
        for k, d in s.B.items():                                                   # a module without power
            for r in d["rows"]:
                for p in r["pins"]:
                    if p["kind"] == "supply in" and not any(e[0] == k and e[2] is p for n, a, b in s.W for e in (a, b)): s.bad.append("%s gets no power on %s" % (s.names[k], p["pin"]))
        taken = {}
        for sig, e in [x[:2] for x in plan.get("ports", []) if ":" in x[1]]:
            k, pin = at(e); L = places(s.B[k], pin) if k in s.B else []
            if not L or L[0][1]["kind"] not in GIVES: s.bad.append("signal %s: %s is no pin for signals" % (sig, e))
            elif e in taken: s.bad.append("signals %s and %s on the same pin %s" % (taken[e], sig, e))
            taken[e] = sig
        for n, a, b in s.W:
            for k, r, p in (a, b):
                if s.B[k]["kind"] == "fpga board" and p["kind"] in GIVES and "%s:%s" % (k, p["pin"]) not in taken: s.bad.append("wire '%s' goes to %s pin %s, but no signal of the design is there" % (n, s.names[k], p["pin"]))
    def wire(s, n, a, b):
        (ka, ra, pa), (kb, rb, pb) = a, b; x, y = pa["kind"], pb["kind"]; A, B = "%s %s" % (s.names[ka], pa["pin"]), "%s %s" % (s.names[kb], pb["pin"]); no = lambda t: s.bad.append("'%s', %s to %s: %s" % (n, A, B, t)); power = ("supply out", "supply in", "bank supply")
        if ka == kb: no("both ends on the same board")
        elif "ground" in (x, y):
            if x != y: no("ground to something that is not ground")
        elif x in power or y in power:
            if x == "supply out" and y == "supply in":
                if pa["volts"] != pb["volts"]: no("%.1f V where %.1f V are wanted" % (pa["volts"], pb["volts"]))
            else: no("a supply to a pin for signals, or two supplies together")
        elif x == y == "line": pass
        elif "not free" in (x, y): no("that pin is not free: " + (pa if x == "not free" else pb).get("also", ""))
        elif x not in GIVES: no("%s can not give a signal (%s)" % (A, x))
        elif y not in TAKES: no("%s can not take a signal (%s)" % (B, y))
        elif s.B[ka]["io"]["volts"] > s.B[kb]["io"]["stands"]: no("it gives %.1f V, the other stands %.1f V" % (s.B[ka]["io"]["volts"], s.B[kb]["io"]["stands"]))
        elif s.B[ka]["io"]["volts"] < 0.7 * s.B[kb]["io"]["volts"]: no("it gives only %.1f V to a board of %.1f V" % (s.B[ka]["io"]["volts"], s.B[kb]["io"]["volts"]))
        for (k, r, p), q in ((a, b), (b, a)):
            if p["kind"] in GIVES and p.get("also") and not r["count"].startswith("by name"): s.mind.append("%s %s is also used on its board: %s" % (s.names[k], p["pin"], p["also"]))
            if p["kind"] in GIVES + TAKES and not r["count"].startswith("by name"):
                for z in r["pins"]:
                    if abs(z["n"] - p["n"]) == (2 if "pin" in where(r, z)[-7:] else 1) and z["kind"] == "supply out": s.mind.append("%s: right beside %s stands %.1f V (%s)" % (s.names[k], p["pin"], z["volts"], where(r, z)))
    def text(s):
        """the wiring as a table: how to hold and count once for each board, then short places"""
        short = lambda r, p: "" if r["count"].startswith("by name") else "%s %s" % (r["name"].replace("-hand row", ""), nth(p["n"]))
        o = ["%s: %s" % (s.plan["name"], s.plan["what"]), ""]
        for k, d in s.B.items():
            c = {r["count"] for r in d["rows"]}; o.append("  %s: hold it with the %s; %s" % (s.names[k], d["hold"], "count %s" % c.pop() if len(c) == 1 and list(c)[0].split()[0] in ("up", "down") else "go by the names") if not d["hold"].startswith("names") else "  %s: %s" % (s.names[k], d["hold"]))
        R = [("WIRE", "FROM", "PIN", "PLACE", "", "TO", "PIN", "PLACE")] + [(n, s.names[a[0]], a[2]["pin"], short(*a[1:]), "->", s.names[b[0]], b[2]["pin"], short(*b[1:])) for n, a, b in s.W]; w = [max(len(x[i]) for x in R) for i in range(8)]
        o += [""] + [("  " + "  ".join(x[i].ljust(w[i]) for i in range(8))).rstrip() for x in R] + ["", "  Look out:"] + ["  - " + x for x in dict.fromkeys(s.mind)]
        o += list(dict.fromkeys("  - %s: %s" % (d["short"], x) for d in s.B.values() for x in d.get("cautions", []))) + ["  DO NOT WIRE THIS: " + x for x in s.bad]; return "\n".join(o)
    def board(s):
        F = [k for k, d in s.B.items() if d["kind"] == "fpga board"]
        if len(F) != 1: raise SystemExit("the plan has %d FPGA boards; one is wanted" % len(F))
        return s.B[F[0]]
def role(d, n): return next((r for r in d.get("roles", []) if r["id"] == n), None)
def pinfile(d, ports, name):
    """the pin file for board d. A port is [name in the Verilog, role of the board or 'board:pin', direction, pull]. The design names what it wants; which pin that is stands in the MAN file"""
    f = d.get("pinfile")
    if not f: raise SystemExit("%s is no board to build for" % d["name"])
    o = []; bad = []; seen = {}; unsure = []; head = {"cst": "//"}.get(f["format"], "#"); end = []
    for p in ports:
        n, at, way, pull = (list(p) + [None, None])[:4]; r = None
        if ":" in at:
            pin = at.partition(":")[2]
            if not places(d, pin): bad.append("%s: no pin '%s' on the rows" % (n, pin)); continue
        else:
            r = role(d, at)
            if not r: bad.append("%s: this board has no '%s'" % (n, at)); continue
            pin, way = r["pin"], r["dir"]
            if r["trust"].startswith("NOT"): unsure.append("%s (%s): %s" % (n, pin, r["trust"]))
        if pin in seen: bad.append("%s and %s on the same pin %s" % (seen[pin], n, pin))
        seen[pin] = n; clk = bool(r and "hz" in r)
        io = (r or {}).get("level") or f.get("io")
        if f["format"] == "cst": o += ['IO_LOC "%s" %s;' % (n, pin), 'IO_PORT "%s" %s;' % (n, " ".join(["IO_TYPE=" + io] + ([f["clock"]] if clk else [f["out"]] if way == "out" else []) + ([f[pull]] if pull else [])))]
        elif f["format"] == "pcf": o.append(" ".join(["set_io"] + ([f[pull]] if pull and pull in f else []) + [n, pin])); clk and end.append("set_frequency %s %g" % (n, r["hz"] / 1e6))
        elif f["format"] == "lpf": o += ['LOCATE COMP "%s" SITE "%s";' % (n, pin), 'IOBUF PORT "%s" %s;' % (n, " ".join(["IO_TYPE=" + io] + ([f[pull]] if pull else [])))]; clk and end.append('FREQUENCY PORT "%s" %g MHZ;' % (n, r["hz"] / 1e6))
        elif f["format"] == "xdc":
            q = "[get_ports {%s}]" % n; o += ["set_property PACKAGE_PIN %s %s" % (pin, q), "set_property IOSTANDARD %s %s" % (io, q)] + (["set_property %s %s" % (f[pull], q)] if pull else [])
            if clk: end.append("create_clock -period %.3f -name %s %s" % (1e9 / r["hz"], n, q))
        else:
            o.append("set_location_assignment %s -to %s" % (pin, n))
            if io: o.append('set_instance_assignment -name IO_STANDARD "%s" -to %s' % (io, n))
            if pull == "up": o.append("set_instance_assignment -name %s -to %s" % (f["up"], n))
            if clk: end.append("# for the .sdc file: create_clock -period %.3f -name %s [get_ports %s]" % (1e9 / r["hz"], n, n))
    if f["format"] == "qsf": o = ['set_global_assignment -name FAMILY "%s"' % f["family"]] * (f.get("family", "?") != "?") + ["set_global_assignment -name DEVICE " + d["tools"]["device"]] + o
    return "\n".join(["%s %s for %s, written by man_v1.py from man/boards/%s.json" % (head, name, d["name"], d["id"])] + ["%s NOT SURE: %s" % (head, x) for x in unsure] + o + end), bad
def header(d):
    k = role(d, "clock"); L = [r for r in d.get("roles", []) if r["id"].startswith("led")]
    return "\n".join(["// board.vh for %s, written by man_v1.py" % d["name"], "`define CLOCK_HZ %d" % k["hz"], "`define LED_ON 1'b%d" % (L[0]["lit"] == "high"), "`define LED_COUNT %d" % len(L), "// logic: %s %s" % (d["chip"].get("logic", "not known"), d["chip"].get("logic_unit", ""))])
def show(d, only=False):
    c = d.get("chip"); o = ["%s   (have it: %s)" % (d["name"], d["have"])] + (["  WHICH ONE: " + d["variant"]] if "variant" in d else [])
    if c: o.append("  chip %s: %s %s%s%s" % (c["part"], format(c.get("logic", 0), ",") if c.get("logic") else "", c.get("logic_unit", ""), ", %s registers" % format(c["registers"], ",") if "registers" in c else "", ", block RAM %s %s" % (c["block_ram"], c["block_ram_unit"]) if "block_ram" in c else ""))
    o += ["  clock on pin %s: %g MHz" % (x["pin"], x["hz"] / 1e6) for x in d.get("roles", []) if "hz" in x] + ["  inside: " + ", ".join("%s %s" % (x["id"], x["pin"]) + ("?" if x["trust"].startswith("NOT") else "") for x in d.get("roles", []) if "hz" not in x)] * (len(d.get("roles", [])) > 1) + [("  signals: %.1f V, stands %.1f V   (%s)" % (d["io"]["volts"], d["io"]["stands"], d["io"]["trust"]) if d["io"]["volts"] else "  signals: level not known")] + ["  USB %s: %s" % (u["id"], u["what"]) for u in d.get("usb", [])] + ["  hold it: " + d["hold"]]
    for r in d["rows"]:
        o.append("  %s, %s" % (r["name"], r["count"]))
        for p in r["pins"]:
            if only and (p["kind"] != "io" or "also" in p): continue
            o.append("    %3d  %-6s %-14s %s" % (p["n"], p["pin"], p["kind"] + (" %.1f V" % p["volts"] if "volts" in p else ""), "; ".join(x for x in (p.get("chip") and "%s, bank %s%s" % (p["chip"], p["bank"], ", " + p["special"] if p.get("special") else ""), p.get("also"), "worked in " + p["seen"] if p.get("seen") else None) if x)))
    return "\n".join(o + ["  mind: " + x for x in d["cautions"]] + ["  how sure, pins: " + d["trust"]["rows"]])
def check():
    """every file whole, every plan sound. Returns the list of what is wrong"""
    r = []; T = things(); ids = {}
    for i, d in T.items():
        for k in ("man", "id", "short", "name", "kind", "have", "io", "hold", "rows", "cautions", "trust", "sources"):
            if k not in d: r.append("%s: '%s' is missing" % (i, k))
        n = [p["n"] for x in d["rows"] for p in x["pins"]]; names = [p["pin"] for x in d["rows"] for p in x["pins"] if p["kind"] not in ("ground", "supply out", "bank supply")]
        for x in d["rows"]:
            m = [p["n"] for p in x["pins"]]
            if x["count"].split()[0] in ("up", "down") and m != list(range(1, len(m) + 1)): r.append("%s, %s: the places are not 1 to %d" % (i, x["name"], len(m)))
            for p in x["pins"]:
                if p["kind"].startswith("supply") and "volts" not in p: r.append("%s %s: a supply without volts" % (i, p["pin"]))
        for x in set(names):
            if names.count(x) > 1: r.append("%s: pin %s stands there twice" % (i, x))
        for u in d.get("usb", []):
            if u["id"] in ids and u.get("says") == ids[u["id"]][1]: r.append("USB %s: %s and %s, and nothing tells them apart" % (u["id"], ids[u["id"]][0], i))
            ids[u["id"]] = (i, u.get("says"))
    for n, p in plans().items():
        q = Plan(p, T); r += ["plan %s: %s" % (n, x) for x in q.bad]
        if p["boards"] and not q.bad: r += ["plan %s: %s" % (n, x) for x in pinfile(q.board(), p["ports"], n)[1]]
    return r
def main(a):
    T = things(); L = plans()
    if not a:
        for i, d in T.items(): print("  %-20s %-62s have it: %s" % (i, d["name"], d["have"]))
        print("plans: " + ", ".join(L)); return 0
    if a[0] == "check": r = check(); print("\n".join(r + ["%d boards and modules, %d plans: %s" % (len(T), len(L), "NOT RIGHT" if r else "right")])); return bool(r)
    if a[0] == "cards" and len(a) <= 2:
        w = a[1].lower() if len(a) == 2 else ""; n = 0
        for k, p in library().items():
            d = load(p); c = d["chip"]; t = "%-34s %-34s %-24s %12s" % (k, d["name"][:34], c["part"][:24], format(c["logic"], ",") + " " + c.get("logic_unit", "")[:4] if "logic" in c else "size ?")
            if w in (t + " " + c["maker"]).lower(): n += 1; print(t + ("" if d.get("pinfile") and role(d, "clock") and role(d, "led0") else "   description only"))
        print("%d gathered cards%s. Published by others, not tried by us. One of them: python3 man/kit_v1.py NAME" % (n, " with '%s'" % w if w else "")); return 0
    if a[0] in ("show", "free") and len(a) == 2: print(show(card(a[1], T), a[0] == "free")); return 0
    if a[0] == "find" and len(a) == 3:
        d = card(a[1], T); P = places(d, a[2]) or places(d, a[2].upper()); print("\n".join("%s %s: %s   (%s)" % (d["short"], p["pin"], where(r, p), p["kind"] + (", " + p["also"] if "also" in p else "")) for r, p in P) or "no pin '%s' on the rows of %s" % (a[2], d["name"])); return not P
    plan = lambda n: load(n) if n.endswith(".json") else L[n] if n in L else pick(n, L)
    if a[0] == "wires" and len(a) == 2: p = Plan(plan(a[1])); print(p.text()); return bool(p.bad)
    if a[0] == "header" and len(a) == 2: print(header(card(a[1], T))); return 0
    if a[0] == "pins" and len(a) == 2 or a[0] == "target" and len(a) == 3:
        q = plan(a[-1])
        if a[0] == "target": d = card(a[1], T); away = [x[0] for x in q["ports"] if ":" in x[1]]; b = ["these ports hang on wires of the plan: " + ", ".join(away)] if away else []
        else: p = Plan(q); b = p.bad; d = p.board()
        t, c = pinfile(d, q["ports"], q["name"]); b = b + c; print("\n".join("NOT WRITTEN: " + x for x in b) if b else t); return bool(b)
    print(__doc__); return 2
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
