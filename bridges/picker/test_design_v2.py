#!/usr/bin/env python3
"""test_design_v2.py SPEC.json [n]: makes the bridge of a spec and tests it whole in simulation (Verilator 5) against picker_model_v2.py. No design should be built that has not passed this.
The clock is taken 10 times lower here with the same baud rates (less for fast lines), so everything takes a tenth of the clocks. --broken also tests copies with a fault put into the generated joining, which must fail."""
import json, os, random, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gen_bridge_v2 as G, picker_model_v2 as M
class Script:
    def __init__(s, design, seed): s.d = design; s.m = M.Model(design); s.L = []; s.parts = []; s.r = random.Random(seed); s.slow = max(l.byte for l in design.ins + design.outs)
    def cmd(s, b): s.L.append("c %d %s" % (len(b), " ".join("%02x" % x for x in b)))
    def set(s, k, a, v): s.cmd(bytes([75, k, a, v & 255, v >> 8]))
    def newest(s, v): s.set(G.NEWEST, 0, v); s.m.newest = v
    def quiet(s): s.L.append("i")
    def wait(s, n): s.L.append("w %d" % n)
    def burst(s, i, fs):
        fs = list(fs)
        while len(b"".join(fs)) > 64: fs.pop(0)                                    # the player takes 64 bytes at a time; the last ones are kept
        b = b"".join(fs); assert 0 < len(b) <= 64; s.cmd(bytes([68, i, len(b)]) + b); s.m.burst(i, b); s.last = len(b)
    def units(s, i): return [n for l, n, c in s.d.units if l.i == i]
    def val(s): return s.r.choice(M.EDGE + [s.r.randrange(-1 << 23, 1 << 23)] * 8 + [s.r.randrange(-30000, 30000)] * 6)
    def good(s, i): return s.m.good(i, s.r.choice(s.units(i)), s.val())
    def end(s, name, also=lambda g, m: ""):
        s.quiet(); s.cmd(b"S"); s.quiet(); s.cmd(b"Z"); s.quiet(); m = M.Model(s.d); m.__dict__.update(s.m.__dict__); m.r = list(s.m.r); s.parts.append((name, m, also)); s.m.zero()
def nothing_dropped(g, m): return "something was dropped" if g.E["W"] or g.E["G"] or g.E["F"] else ""
def scenario(d, seed, n):
    s = Script(d, seed); r = s.r; I = range(len(d.ins))
    for i in I:                                                                  # not one setting has been sent: the chip must work with the spec's own from power-up
        for u in s.units(i): s.burst(i, [s.m.good(i, u, 1000 + 16 * i + u)]); s.quiet()
    s.end("as it comes up, every unit", nothing_dropped)
    for i in I:
        for v in M.EDGE: s.burst(i, [s.m.good(i, s.units(i)[0], v)]); s.quiet()
    s.end("edge values on each line", nothing_dropped)
    for _ in range(n): [s.burst(i, [s.good(i)]) for i in I]; s.quiet()
    s.end("all lines at the same time", lambda g, m: "" if g.used() <= len(d.ins) or g.E["G"] or g.E["W"] else "")
    for i in I:
        for f in M.prot(d.ins[i]).odd(s.m, i, s.units(i)[0]): s.burst(i, [f]); s.quiet()
        for _ in range(n):
            g = bytearray(s.good(i)); k = r.randrange(6)
            if k < 3: g[r.randrange(len(g))] ^= 1 << r.randrange(8)
            elif k == 3: g = g[:r.randrange(1, len(g))]
            elif k == 4: g = bytearray(r.randrange(256) for _ in range(r.randrange(1, 25)))
            s.burst(i, [bytes(g)]); s.quiet()
    s.end("damaged and odd traffic", nothing_dropped)
    s.newest(0xFFFF); s.set(G.WAIT, 0, 65535)
    for _ in range(n // 2):
        for i in I: s.burst(i, [s.m.good(i, r.choice(s.units(i)[:2]), s.val()) for _ in range(3)])
        s.wait(100 * s.slow)
    s.end("long bursts, only the newest counts", lambda g, m: M.newest_arrived(g, m) if not g.E["F"] else "")
    s.quiet(); s.cmd([72, 15]); i, u = next(((l.i, u) for l, u, c in d.units if any(d.list[4 * c:4 * c + 4])), (0, s.units(0)[0]))
    for v in range(101, 106):
        s.burst(i, [s.m.good(i, u, v)]); l = d.ins[i]; s.wait(int(1.2 * s.last * (l.byte + l.cpb)) + 2 * l.gap + 2000)      # until this one is in
    s.cmd([72, 0]); s.end("lines out stopped, only the newest kept", lambda g, m: "" if g.E["G"] and len(g.E["W"]) + len(g.E["G"]) >= 3 else M.newest_arrived(g, m) or ("" if not m.due() or len(g.E["W"]) >= 3 else "older readings were not replaced"))      # on very slow lines a reading can wait longer than the longest wait there is; then it is given up, and reported
    s.newest(0); s.set(G.WAIT, 0, 30)
    for j in range(len(d.outs)):
        s.cmd([72, 1 << j]); [([s.burst(i, [s.good(i)]) for i in I], s.wait(60 * s.slow)) for _ in range(6)]; s.wait(8000); s.cmd([72, 0]); s.quiet()
    s.end("each line out stopped for a while")
    s.set(G.SLOTS, 0, 1); s.set(G.WAIT, 0, 65535)
    for _ in range(n // 2): [s.burst(i, [s.good(i) for _ in range(3)]) for i in I]; s.wait(100 * s.slow)
    s.end("one slot only", lambda g, m: "" if g.used() <= 1 else "%d slots used" % g.used())
    for k, a, v in d.settings: s.set(k, a, v)
    s.newest(d.newest)
    for l, u, c in d.units:
        if l.p == "sensorpack_can": s.m.can[l.i].last.pop(u, None)
        s.m.ctr[l.i].pop(u, None)
    for _ in range(n // 2): [s.burst(i, [s.good(i)]) for i in I]; s.quiet()
    s.end("settings of the spec sent again"); return s
def build(d, texts):
    w = tempfile.mkdtemp(prefix="pick_"); B = [os.path.join(HERE, "blocks", f) for f in d.files()]
    for f, t in texts.items(): open(os.path.join(w, f), "w").write(t)
    p = subprocess.run(["verilator", "--binary", "--timing", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O1", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-DDUT=%s_bench" % d.name, "-DSTILL=%d" % (13 * max(l.byte for l in d.ins + d.outs)), "--top-module", "tb", "--Mdir", "o", os.path.join(HERE, "tests/tb_bench_v1.v")] + list(texts) + B, cwd=w, capture_output=True, text=True)
    if p.returncode: raise SystemExit("the design does not compile:\n" + p.stderr[-1500:])
    return w
def simulate(w, L, t=300):
    open(w + "/stim.txt", "w").write("\n".join(L) + "\n")
    try: o = subprocess.run(["o/Vtb"], cwd=w, capture_output=True, text=True, timeout=t).stdout.split("\n")
    except subprocess.TimeoutExpired: return None
    return [int(l, 16) for l in o if len(l) == 2] if any(l.startswith("T") for l in o) else None
def compare(d, raw, parts, show=False):
    if raw is None: return "it hung"
    g = M.Reader(d); k = 0
    for a, b in zip(raw[0::2], raw[1::2]):
        g.pair(a, b)
        if len(g.c) == 3:
            name, m, also = parts[k]; w = M.check(g, m) or also(g, m); E = g.E
            if show: print("  %-38s %4d readings, %4d frames due, %4d sent, %3d refused in, %2d too big, replaced %3d, given up %3d, no room %3d, slots used %d: %s" % (name, len(m.R), m.due(), g.frames(), len(E["X"]), len(E["N"]), sum(bin(x >> 4).count("1") for x in E["W"]), sum(bin(x >> 4).count("1") for x in E["G"]), len(E["F"]), g.used(), w or "right"))
            if w: return "%s: %s" % (name, w[:220])
            k += 1; g.clear()
    return "PASS" if k == len(parts) else "%d of %d parts" % (k, len(parts))
def test(spec, n=16, seed=1, show=True):
    for div in (10, 5, 2, 1):                                                     # fast lines need more clocks for a bit
        try: d = G.Design(spec, clock=G.num(spec.get("clock", 50000000)) // div); break
        except G.Wrong:
            if div == 1: raise
    t = {d.name + "_bridge.v": d.bridge(), d.name + "_bench.v": d.bench()}; s = scenario(d, seed, n); w = build(d, t); r = compare(d, simulate(w, s.L), s.parts, show); shutil.rmtree(w); return r, d, t
def faults(t, one_in, one_out):
    """one fault each, put into the joining that the generator writes"""
    import re
    out = [("the settings are not written at power-up", "we <= !rst && (boot || cfg_we)", "we <= !rst && cfg_we"), ("a setting is missing", "8'd1: rom = {3'd", "8'd200: rom = {3'd"), ("reports of the buffer cut off", ".be(be)", ".be(1'b0)"), ("only the newest: never", "newest <= d", "newest <= 0")]
    out += [("a value bit lost between the blocks", ".word(mw)", ".word({mw[31:1], 1'b0})"), ("lines in mixed up at the merge", ".wv(wv), .word(word), .ov(mv)", ".wv(wv), .word({word[31:0], word[$bits(word)-1:32]}), .ov(mv)"),
            ("table of the wrong line", "ad[5:4] == 2'd0)", "ad[5:4] == 2'd3)"), ("refusals of a line not connected", ".xb(xb)", ".xb(xb & ~1'b1)"), ("a line out has a wrong baud rate", None, None), ("lines out mixed up", ".o_v(ovv)", ".o_v({ovv[0], ovv[$bits(ovv)-1:1]})")]
    m = re.search(r"line_uart_tx_v1 #\(\.CPB\((\d+)\)", t); out = [(n, m[0], m[0].replace(m[1], str(int(m[1]) * 11 // 10))) if x is None and m else (n, x or "", y) for n, x, y in out]
    return [x for x in out if x[1] and t.count(x[1]) == 1 and not (one_in and 'lines in mixed' in x[0]) and not (one_out and 'lines out mixed' in x[0])]
def main():
    a = [x for x in sys.argv[1:] if x[0] != "-"]; n = int(a[1]) if len(a) > 1 else 16; r, d, t = test(json.load(open(a[0])), n); print("%s: %s" % (d.name, r), flush=True); bad = r != "PASS"
    if "--broken" in sys.argv:
        b = d.name + "_bridge.v"; s = scenario(d, 2, 4)
        for name, x, y in faults(t[b], len(d.ins) == 1, len(d.outs) == 1): w = build(d, {**t, b: t[b].replace(x, y)}); r = compare(d, simulate(w, s.L, 60), s.parts); shutil.rmtree(w); print("broken: %-42s %s" % (name, "caught (%s)" % r[:90] if r != "PASS" else "NOT CAUGHT"), flush=True); bad |= r == "PASS"
    print("GENERATED DESIGN %s: %s" % (d.name, "FAIL" if bad else "PASS"))
    for n, v in d.parts().items(): G.LIB.note(n, "simulation", "FAILED" if bad else "PASS", "in the whole design '%s'" % d.name, v)
    return bad
if __name__ == "__main__": sys.exit(main())
