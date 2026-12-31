#!/usr/bin/env python3
"""chips_v1.py: the chips on our boards, pin by pin, and what each pin is joined to. No extra packages.
    python3 man/chips_v1.py                    the chips, and what each has
    python3 man/chips_v1.py kintex             a board: what its chip is joined to, in groups, and how much is left
    python3 man/chips_v1.py kintex AA28        one pin: what the chip says of it, what the board does with it
    python3 man/chips_v1.py kintex "PCIe"      one group of signals (or part of a signal's name)
    python3 man/chips_v1.py kintex unknown     signal pins that no file of ours says anything about, by bank
    python3 man/chips_v1.py kintex xdc GPIO_LED     the pin file lines for a group or signals (cst, xdc, qsf, pcf or lpf, as the board wants)
    python3 man/chips_v1.py check              holds boards, signals and chips against each other"""
import glob, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import man_v1 as M
def load(d): return {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(H + "/%s/*.json" % d)) + sorted(glob.glob(M.OWN + "/%s/*.json" % d))}
def bare(p): return p[4:] if p.startswith("PIN_") else p
class Board:
    """a board with its chip's pins and everything joined to them; .at[pin] = [(signal, group, level, how sure)]"""
    def __init__(s, b, C, N):
        s.b = b; s.id = b["id"]; f = b.get("chip", {}).get("file"); s.chip = C.get(f); s.pins = {p["pin"]: p for p in s.chip["pins"]} if s.chip else {}; s.nets = N.get(b["id"], {}); s.at = {}
        for n in s.nets.get("nets", []): s.at.setdefault(n["pin"], []).append((n["net"], n["group"], n.get("level", ""), n["trust"]))
        for r in b.get("roles", []):
            if bare(r["pin"]) not in s.at: s.at.setdefault(bare(r["pin"]), []).append((r["id"], "on the board", "%.1f V" % b["io"]["volts"] if b["io"]["volts"] else "", r["trust"]))
        for r in b.get("rows", []):
            for p in r["pins"]:
                if p["kind"] in M.GIVES + M.TAKES: s.at.setdefault(p["pin"], []).append((M.where(r, p) + (": " + p["also"] if p.get("also") else ""), "pins to wire", "%.1f V" % b["io"]["volts"] if b["io"]["volts"] else "", p.get("seen", b.get("trust", {}).get("rows", ""))[:60]))
    def unknown(s): return [p for p in s.pins.values() if p["kind"] in ("io", "clock-io") and p["pin"] not in s.at]
def boards(): C, N = load("chips"), load("nets"); return {k: Board(b, C, N) for k, b in M.things().items() if b["kind"] == "fpga board"}
def one(name):
    """a board by its name, ours, the user's own or a gathered one"""
    b = M.card(name, {k: v for k, v in M.things().items() if v["kind"] == "fpga board"}); return Board(b, load("chips"), {b["id"]: b["signals"]} if "signals" in b else load("nets"))
def pair_of(s, pin):
    """the other half of a pair, or None"""
    p = s.pins.get(pin, {}); q = p.get("pair")
    if not q: 
        m = re.fullmatch(r"(MGT\w*?)([PN])(\d*_\d+)", p.get("name", "")); return next((x["pin"] for x in s.pins.values() if m and x["name"] == m[1] + ("N" if m[2] == "P" else "P") + m[3]), None)
    if q in s.pins: return q
    o = q[:-1] + ("N" if q[-1] == "P" else "P"); return next((x["pin"] for x in s.pins.values() if x.get("pair") == o), None)
def check(B=None):
    """what does not fit together. Boards whose chip has no file are passed over, and that is said"""
    bad = []; note = []
    for k, s in (B or boards()).items():
        if not s.pins: note.append("%s: no pins of its chip here" % k); continue
        clock = next((bare(r["pin"]) for r in s.b.get("roles", []) if r["id"] == "clock"), None)
        for pin, L in s.at.items():
            if pin not in s.pins: bad.append("%s: %s is joined to pin %s, which the chip does not have" % (k, L[0][0], pin)); continue
            p = s.pins[pin]; gt = p["kind"] == "transceiver"
            for net, g, lev, t in L:
                if gt != bool(re.match(r"pcie_(mgt|tx|rx)", net)): bad.append("%s: %s on pin %s, which is a %s pin" % (k, net, pin, p["kind"]))
                if (g == "clocks" or net == "clock" or pin == clock) and p["kind"] != "clock-io": (bad if s.chip["maker"] == "AMD" else note).append("%s: the clock %s comes in on %s, which %s" % (k, net, pin, "can not take one" if s.chip["maker"] == "AMD" else "is no clock pin: it can be used, but the way in is slower and less even"))
            if len({n for n, g, *_ in L if g != "pins to wire"}) > 1: bad.append("%s: pin %s has two signals: %s" % (k, pin, ", ".join(x[0] for x in L)))
        W = {n["net"]: n["pin"] for n in s.nets.get("nets", [])}
        for n, pin in W.items():
            o = re.sub(r"_p(\[\d+\])?$", lambda m: "_n" + (m[1] or ""), n) if re.search(r"_p(\[\d+\])?$", n) else n[:-1] + "n" if n.endswith("clkp") else None
            if o in W and pin in s.pins and pair_of(s, pin) != W[o]: bad.append("%s: %s and %s are on %s and %s, which are no pair" % (k, n, o, pin, W[o]))
        v = {}
        for n in s.nets.get("nets", []):
            if n.get("level", "").startswith("LVCMOS") and n["pin"] in s.pins: v.setdefault(s.pins[n["pin"]]["bank"], set()).add(n["level"])
        for x, l in v.items():
            if len(l) > 1: bad.append("%s: bank %s has two levels: %s" % (k, x, ", ".join(sorted(l))))
    return bad, note
def pick(s, what):
    n = [x for x in s.nets.get("nets", [])]; L = [x for x in n if x["group"].lower() == what.lower()] or [x for x in n if what.lower() in x["group"].lower()] or [x for x in n if what.lower() in x["net"].lower()]
    if not L: raise SystemExit("nothing called '%s'. Groups: %s" % (what, ", ".join(dict.fromkeys(x["group"] for x in n)) or "none"))
    return L
def main(a):
    B = boards()
    if a == ["check"]: bad, note = check(B); print("\n".join(["  - " + x for x in bad] + ["  mind: " + x for x in note])); print("CHIPS AND BOARDS %s" % ("DO NOT FIT" if bad else "FIT")); return bool(bad)
    if not a:
        for k, c in load("chips").items():
            h = c["has"]; kinds = {}; [kinds.__setitem__(p["kind"], kinds.get(p["kind"], 0) + 1) for p in c["pins"]]; print("%s  (%s)" % (c["part"], ", ".join(s.b["name"] for s in B.values() if s.chip and s.chip["id"] == k) or "on none of our boards")); num = lambda x: format(h[x], ",") if x in h else "?"; print("    %s %s, %s registers, %s %s, %s multipliers%s" % (num("logic"), h.get("logic_unit", "cells"), num("registers"), num("block_ram"), h.get("block_ram_unit", "blocks of RAM"), num("multipliers"), "".join(", %d %s" % (h[x], x.replace("_", " ")) for x in ("clock_managers", "plls", "transceivers", "pcie_blocks") if x in h))); print("    pins: " + ", ".join("%d %s" % (n, x) for x, n in kinds.items()))
        for k, s in B.items():
            if not s.pins: print("%s  (%s): its pins are not here yet; %d signals known" % (s.b["chip"]["part"], s.b["name"], len(s.nets.get("nets", []))))
        return 0
    s = one(a[0])
    if len(a) == 1:
        print("%s, chip %s" % (s.b["name"], s.b["chip"]["part"])); n = s.nets.get("nets", []); G = list(dict.fromkeys(x["group"] for x in n)); say = s.nets.get("groups", {})
        for g in G: L = [x for x in n if x["group"] == g]; print("  %-32s %3d signals%s%s" % (g, len(L), "" if any(not x["trust"].startswith("seen") for x in L) else ", seen working", "   " + say[g] if g in say else ""))
        w = [p for p, L in s.at.items() if any(x[1] == "pins to wire" for x in L)]; r = [L[0][0] for L in s.at.values() if L[0][1] == "on the board"]
        if w: print("  %-32s %3d" % ("pins to wire", len(w)))
        if r and not n: print("  on the board: " + ", ".join(r))
        if s.pins: t = [p for p in s.pins.values() if p["kind"] in ("io", "clock-io")]; print("  Of the chip's %d signal pins %d are joined to nothing we know of (chips_v1.py %s unknown)" % (len(t), len(s.unknown()), a[0]))
        else: print("  The pins of this chip are not here: python3 man/add_v1.py chip %s" % s.b["chip"].get("vivado_part", s.b["chip"]["part"]))
        if s.nets.get("note"): print("  " + s.nets["note"])
        return 0
    w = bare(a[1].upper())
    if w in s.pins or w in s.at:
        p = s.pins.get(w); print("%s pin %s" % (s.b["short"], w)); print("  the chip:  " + ("%s, bank %s, %s%s%s" % (p["name"], p["bank"], p["kind"], "; can also be " + p["also"] if p.get("also") else "", "; pair with " + pair_of(s, w) if pair_of(s, w) else "") if p else "not here")); print("  the board: " + ("\n             ".join("%s [%s] %s (%s)" % x for x in s.at[w]) if w in s.at else "nothing we know of. That is not the same as free")); return 0
    if a[1] == "unknown":
        v = {}; [v.setdefault(p["bank"], []).append(p["pin"]) for p in s.unknown()]; print("Signal pins of %s that none of our files says anything about. NOT the same as free: the board may use them." % s.b["name"]); [print("  bank %-4s %3d: %s" % (k, len(L), " ".join(L))) for k, L in v.items()]; return 0
    if a[1] in ("xdc", "cst", "qsf", "pcf", "lpf") and len(a) > 2:
        f = s.b["pinfile"]; L = pick(s, a[2])
        if f["format"] != a[1]: raise SystemExit("%s wants a .%s file" % (s.b["name"], f["format"]))
        for x in L:
            q = "[get_ports {%s}]" % x["net"]; t = "# " + x["trust"] if a[1] != "cst" else "// " + x["trust"]
            print("\n".join([t] + (["set_property PACKAGE_PIN %s %s" % (x["pin"], q)] + (["set_property IOSTANDARD %s %s" % (x["level"], q)] if x.get("level") else []) if a[1] == "xdc" else ['IO_LOC "%s" %s;' % (x["net"], x["pin"])] if a[1] == "cst" else ["set_io %s %s" % (x["net"], x["pin"])] if a[1] == "pcf" else ['LOCATE COMP "%s" SITE "%s";' % (x["net"], x["pin"])] if a[1] == "lpf" else ["set_location_assignment PIN_%s -to %s" % (x["pin"], x["net"])])))
        return 0
    for x in pick(s, a[1]): p = s.pins.get(x["pin"], {}); print("  %-26s %-6s %-10s %-26s %s" % (x["net"], x["pin"], x.get("level", ""), p.get("name", ""), x["trust"]))
    return 0
if __name__ == "__main__":
    import signal; signal.signal(signal.SIGPIPE, signal.SIG_DFL); sys.exit(main(sys.argv[1:]))
