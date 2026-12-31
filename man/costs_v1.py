#!/usr/bin/env python3
"""costs_v1.py: how much the building blocks take, and whether a list of them fits on a board. No extra packages.
    python3 costs_v1.py                                            every block, Tang and 7 series (Kintex)
    python3 costs_v1.py fit tang modbus_in gps_in 2xuart_rx two_in monitor_rw4
    python3 costs_v1.py fit kintex wirefab:16x16k19 s-core:4x16    a wirefab: width x height, k = ends (default 19), c = cells with a function; an S-Core: blocks x slices (x units a block)
What it says is an ESTIMATE from blocks measured alone, plus a share for what holds them together. Whether it fits and keeps its timing, only the build says."""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); D = json.load(open(H + "/costs/blocks.json"))["blocks"]; S = json.load(open(H + "/costs/s-core.json")); Q = ("logic", "registers", "block_ram", "multipliers")
GLUE = dict(tang=(400, 120), xc7=(150, 120))      # beat, lights, who is asked when: what builds rw1 to rw4 have beyond their blocks (test_costs_v1.py)
FULL = 80                                        # percent of the logic: the core project's ceiling for its builds. A choice, not a law of the chip
def chip_of(b): return "tang" if b["chip"]["maker"] == "Gowin" else "xc7" if b["chip"]["maker"] == "AMD" else None
def solve(A, y):
    n = len(A[0]); M = [[sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i: f = M[r][i] / M[i][i]; M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]
def grids(chip): return [(tuple(int(x or 0) for x in re.match(r"wirefab_(\d+)x(\d+)_k(\d+)(?:_c(\d+))?", n).groups()), b[chip]) for n, b in D.items() if n.startswith("wirefab_") and "logic" in b.get(chip, {})]
def row(w, h, k, c): return [1, w * h, k, c]
def grid(chip, w, h, k, c):
    """measured if there is one like it, else a straight line through the measured ones"""
    G = grids(chip); m = [q for s, q in G if s == (w, h, k, c)]
    if m: return dict(m[0]), "measured"
    r = {}
    for q in ("logic", "registers"): f = solve([[a / g[q] for a in row(*s)] for s, g in G], [1.0] * len(G)); r[q] = round(sum(a * b for a, b in zip(f, row(w, h, k, c))))
    big = max(s[0] * s[1] for s, _ in G); return dict(r, block_ram=G[0][1]["block_ram"], multipliers=0), "worked out from %d measured ones" % len(G) + ("; larger than any measured (%d cells)" % big if w * h > big else "")
def score(b, s, n=1):
    for x in reversed(S["builds"]):
        if (x["blocks"], x["slices"], x["units"]) == (b, s, n): return {q: x[q] or 0 for q in Q}, "built: " + x["build"] + ("" if x["block_ram"] else "; its RAM was not noted")
    R = S["rule"]; r = {q: round(v["base"] + b * (v["block"] + s * v["slice"] + (n - 1) * (v["more_unit"] + s * v["more_unit_slice"]))) for q, v in R.items()}
    return dict(r, multipliers=b * (4 if s <= 8 else 5), block_ram=0), "by the rule of %d builds (worst %.1f %% off)" % (len(S["builds"]), R["logic"]["worst_percent"]) + ("" if 8 <= s <= 32 and 2 <= b <= 8 else "; outside what was built") + "; its RAM is not known"
def block(name, chip):
    m = re.fullmatch(r"(?:(\d+)x)?([a-z].*)", name)
    if not m: raise SystemExit("'%s': not understood" % name)
    n, x = int(m[1] or 1), m[2]
    if g := re.fullmatch(r"wirefab:(\d+)x(\d+)(?:k(\d+))?(?:c(\d+))?", x):
        w, h, k, c = int(g[1]), int(g[2]), int(g[3] or 19), int(g[4] or 0)
        if w * h > 256: raise SystemExit("%s: one wirefab has at most 256 cells (16x16), a cell's number is one byte. Take several and join them, e.g. 4xwirefab:16x16 3xqueue_16" % x)
        if 4 + k + c > w * h: raise SystemExit("%s: %d cells are not enough for 4 sources, %d ends and %d functions" % (x, w * h, k, c))
        q, how = grid(chip, w, h, k, c)
    elif g := re.fullmatch(r"s-core:(\d+)x(\d+)(?:x(\d))?", x):
        if chip != "xc7": raise SystemExit("s-core: the present one has never been built for the Tang. Its dispatcher alone, one block of 4 slices, takes about 10,500 of 20,736 there (synthesis, core project, PICKER_SCOPE_v1)")
        q, how = score(int(g[1]), int(g[2]), int(g[3] or 1))
    else:
        if x not in D: raise SystemExit("'%s': no such block. There are: %s; and wirefab:WxHkKcC, s-core:BLOCKSxSLICES" % (x, ", ".join(D)))
        if "logic" not in D[x].get(chip, {}): raise SystemExit("%s: not measured for this chip (%s)" % (x, D[x].get(chip, {}).get("failed", "")[:100].strip()))
        q, how = D[x][chip], "measured"
    return n, x, {k: n * (q.get(k) or 0) for k in Q}, how
def fit(board, names):
    chip = chip_of(board); L = [block(n, chip) for n in names]; T = {q: sum(l[2][q] for l in L) for q in Q}; T["logic"] += GLUE[chip][0]; T["registers"] += GLUE[chip][1]; have = {q: board["chip"].get(q) for q in Q}
    p = {q: 100 * T[q] / have[q] for q in Q if have[q]}; worst = max(p.values()); return L, T, have, p, "does not fit" if worst > 100 else "over %d %% full: may not place, or miss its timing" % FULL if p["logic"] > FULL else "should fit"
def main(a):
    if not a:
        print("%-22s %8s %8s %6s   %8s %8s %6s   %s" % ("", "Tang", "regist.", "RAM", "7 series", "regist.", "RAM", "what"))
        g0 = None
        for n, b in D.items():
            if b["group"] != g0: g0 = b["group"]; print("--", g0)
            c = lambda k: "%8s %8s %6s" % (tuple("{:,}".format(b[k][q]) for q in Q[:3]) if "logic" in b.get(k, {}) else ("not", "done", "")); print("%-22s %s   %s   %s" % (n, c("tang"), c("xc7"), b["what"]))
        print("-- s-core, Vivado, Kintex: blocks x slices x units a block")
        for x in sorted(S["builds"], key=lambda x: x["logic"]): print("  %d x %2d x %d  %8s logic %8s registers  %3d min to build  %s" % (x["blocks"], x["slices"], x["units"], "{:,}".format(x["logic"]), "{:,}".format(x["registers"]), x["minutes"], x["build"]))
        return
    if a[0] != "fit" or len(a) < 3: raise SystemExit(__doc__)
    sys.path.insert(0, H); import man_v1; b = man_v1.pick(a[1], man_v1.things())
    if "logic" not in b.get("chip", {}) or not chip_of(b): raise SystemExit("%s: nothing measured for this chip" % b["name"])
    L, T, have, p, say = fit(b, a[2:]); print(b["name"]); line = lambda n, q, how="": print("  %-28s %9s %9s %7s %6s   %s" % ((n,) + tuple("{:,}".format(q[k]) if q.get(k) is not None else "?" for k in Q) + (how,))); print("  %-28s %9s %9s %7s %6s" % ("", "logic", "registers", "RAM", "mult."))
    for n, x, q, how in L: line(("%d x " % n if n > 1 else "") + x, q, how)
    g = GLUE[chip_of(b)]; line("to hold it together", dict(logic=g[0], registers=g[1], block_ram=0, multipliers=0), "as in rw1 to rw4"); line("in all", T); line("the chip has", have); print("  %-28s" % "used" + "".join(" %*s" % (w, "%.0f %%" % p[q] if q in p else "?") for q, w in zip(Q, (9, 9, 7, 6)))); print("  -> %s. Timing is not looked at; only the build decides." % say)
if __name__ == "__main__": main(sys.argv[1:])
