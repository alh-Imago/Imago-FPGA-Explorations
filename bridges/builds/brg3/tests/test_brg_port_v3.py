#!/usr/bin/env python3
"""test_brg_port_v3.py: Modbus in, buffer, two CAN buses out: brg_port_v3 against the model (Verilator 5), the depth of the buffer measured, then copies broken on purpose, which must fail.
Times are 1/12 of the real ones: a Modbus byte 400 clocks, a CAN byte 84 (about 500 kbit/s)."""
import os, random, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, os.path.join(B, "model"))
import bridge_model_v3 as M, sp_protocols_v1 as P
EDGE = [0, 1, -1, 127, -128, 32767, 32768, -32769, (1 << 23) - 1, -1 << 23]; V = ("wf_modbus_rx_v2.v", "wf_can_tx_v1.v", "brg_obuf_v1.v", "brg_port_v3.v")
class Script:
    """what the PC sends; parts() are checked one by one, each with its own extra condition"""
    def __init__(s, seed): s.L = []; s.m = M.Bridge(); s.parts = []; s.r = random.Random(seed); s.name = ""
    def cmd(s, b): s.L.append("c %d %s" % (len(b), " ".join("%02x" % x for x in b)))
    def two(s, k, v): s.cmd(bytes([ord(k), v & 255, v >> 8]))
    def tab(s, ch, e=1): s.cmd([84, ch, e]); s.m.tin[ch] = e
    def out(s, ch, k, x): s.cmd([82, 4 * ch + k, x & 255, x >> 8]); s.m.r[4 * ch + k] = x
    def newest(s, m): s.two("M", m); s.m.newest = m
    def quiet(s): s.L.append("i")
    def wait(s, n): s.L.append("w %d" % n)
    def burst(s, fs): b = b"".join(fs); s.cmd(bytes([68, len(b)]) + b); s.m.burst(b)
    def end(s, name, also=lambda g, m: ""):
        s.quiet(); s.cmd(b"S"); s.quiet(); s.cmd(b"Z"); s.quiet(); m = M.Bridge(); m.__dict__.update(s.m.__dict__); m.r = list(s.m.r); s.parts.append((name, m, also)); s.m.zero()
    def val(s): return s.r.choice(EDGE + [s.r.randrange(-1 << 23, 1 << 23)] * 5)
def nothing_dropped(g, m): return "something was dropped" if g.E["W"] or g.E["G"] or g.E["F"] else ""
def last_sent(g, m):
    last = {c: (q, v) for c, q, v, o in m.R}
    for c, q, v, o in m.R:
        if (q, v) == last[c]:
            for k, b, i in o:
                if M.can_frame(i, v, q) not in g.L[b]: return "the newest reading of channel %d did not reach bus %d" % (c, b)
    return "" if g.E["W"] else "nothing was replaced, so nothing was tested"
def bus0_whole(g, m): return "bus 0 was held up by bus 1" if len(g.L[0]) != sum(b == 0 for *_, o in m.R for _, b, _ in o) else "" if g.E["G"] and not g.E["F"] else "nothing given up, or the buffer was full: %r" % g.E
def scenario(seed, n):
    s = Script(seed); r = s.r
    for ch in range(16): s.tab(ch); s.out(ch, 0, M.out(0, 0x100 + ch))
    vs = [(ch, v) for ch in range(16) for v in EDGE]; r.shuffle(vs)
    for i in range(0, len(vs), 4): s.burst([M.frame(c, 1, v) for c, v in vs[i:i + 4]]); s.quiet()
    def same(g, m): return nothing_dropped(g, m) or ("" if g.L[0] == [P.CAN([c]).encode([(c, v)], q, 0) for c, q, v, _ in m.R] and all(P.CAN([c]).decode(f) == [(c, v)] for f, (c, q, v, _) in zip(g.L[0], m.R)) else "sensorpack would send or read it differently")
    s.end("one bus, sensorpack's identifiers", same)
    for ch in range(16):
        for k in range(4): s.out(ch, k, 0 if ch == 5 or (ch == 6 and k < 3) or (ch != 6 and r.random() < .25) else M.out(r.randrange(2), r.randrange(2048)))
    for _ in range(n):
        fs = [M.frame(r.randrange(16), 1, s.val()) for _ in range(r.randrange(1, 4))]
        if r.random() < .2: g = bytearray(fs[-1]); g[r.randrange(9)] ^= 1 << r.randrange(8); fs[-1] = bytes(g)
        s.burst(fs); s.quiet()
    s.end("up to four outs on two buses", nothing_dropped)
    s.two("P", 700); s.newest(0xFFFF)
    for _ in range(n // 2): s.burst([M.frame(r.randrange(7, 11), 1, s.val()) for _ in range(6)]); s.wait(26000)
    s.end("slow buses, only the newest counts", last_sent)
    s.newest(0); s.two("P", 84); s.two("O", 40)
    for ch in range(16):
        for k in range(4): s.out(ch, k, M.out(k & 1, 16 * ch + k) if k < 2 else 0)
    s.cmd([72, 2])
    for _ in range(n // 2): s.burst([M.frame(r.randrange(16), 1, s.val()) for _ in range(6)]); s.wait(26000)
    s.wait(15000); s.cmd([72, 0]); s.end("bus 1 stopped", bus0_whole)
    for _ in range(4): s.burst([M.frame(r.randrange(16), 1, s.val()) for _ in range(6)]); s.quiet()
    s.end("bus 1 running again", nothing_dropped)
    s.cmd([76, 2]); s.two("P", 500); s.two("O", 60000)
    for ch in range(16):
        for k in range(4): s.out(ch, k, M.out(0, 16 * ch + k))
    for _ in range(3): s.burst([M.frame(r.randrange(16), 1, s.val()) for _ in range(6)]); s.wait(26000)
    s.end("only two slots allowed, slow bus", lambda g, m: "" if g.counters()[13] == 2 and g.E["F"] and not g.E["G"] else "%d slots used, %d readings refused" % (g.counters()[13], len(g.E["F"])))
    for _ in range(3):                                                        # everything at once: only the account must be right
        s.newest(r.randrange(65536)); s.cmd([76, r.randrange(1, 9)]); s.two("P", r.choice([84, 200, 500])); s.two("O", r.choice([20, 100, 400]))
        for ch in range(16):
            for k in range(4): s.out(ch, k, 0 if r.random() < .3 else M.out(r.randrange(2), r.randrange(2048)))
        for _ in range(n): s.burst([M.frame(r.randrange(r.choice([3, 16])), 1, s.val()) for _ in range(6)]); s.cmd([72, r.choice([0, 0, 0, 1, 2])]); s.wait(r.randrange(24500, 40000))
        s.cmd([72, 0]); s.end("overload, limits, stopped buses mixed")
    return s
def build(files):
    d = tempfile.mkdtemp(prefix="brg3t_")
    for f, x in files.items(): open(os.path.join(d, f), "w").write(x)
    subprocess.run(["verilator", "--binary", "--timing", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O1", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "tb", "--Mdir", "o"] + ["tb.v"] + [f for f in files if f != "tb.v"], cwd=d, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return d
def simulate(d, L):
    open(d + "/stim.txt", "w").write("\n".join(L) + "\n")
    try: out = subprocess.run(["o/Vtb"], cwd=d, capture_output=True, text=True, timeout=100).stdout.split("\n")
    except subprocess.TimeoutExpired: return None, None
    T = [l for l in out if l.startswith("T")]; return [int(l, 16) for l in out if len(l) == 2], [int(x) for x in T[0].split()[1:]] if T else None
def compare(raw, T, parts, show=False):
    if raw is None or T is None: return "it hung"
    k = M.Reader(); i = 0
    for a, b in zip(raw[0::2], raw[1::2]):
        k.pair(a, b)
        if len(k.c) == 30:
            name, m, also = parts[i]; w = M.check(k, m) or also(k, m); c = dict(zip(M.NAMES, k.counters()))
            if show: print("  %-40s %4d readings, %4d frames due, sent %d and %d, replaced %d, given up %d, refused for lack of room %d, slots used %d: %s" % (name, len(m.R), m.due(), c["sent0"], c["sent1"], c["replaced"], c["gave_up"], c["buffer_full"], c["peak"], w or "right"))
            if w: return "%s: %s" % (name, w[:200])
            i += 1; k.clear()
    return "%d of %d parts" % (i, len(parts)) if i != len(parts) else "a bus sent too fast or while stopped, %d times" % T[0] if T[0] else "PASS"
def depth(d0):
    """slots needed by a burst of readings, each to N units on one bus, for some bus speeds"""
    print("slots needed: readings in a row, each to N units on ONE bus"); rows = []; bad = 0
    for kbit, pace in ((500, 84), (250, 168), (125, 336)):
        for N in (1, 2, 3, 4):
            line = []
            for k in (3, 7, 14, 28):
                s = Script(9); s.two("P", pace); s.two("O", 60000)
                for ch in range(16):
                    s.tab(ch)
                    for e in range(4): s.out(ch, e, M.out(0, 16 * ch + e) if e < N else 0)
                fs = [M.frame(j % 16, 1, j) for j in range(k)]
                for j in range(0, k, 7): s.burst(fs[j:j + 7])
                s.end("depth"); raw, T = simulate(d0, s.L); g = M.Reader(); [g.pair(a, b) for a, b in zip(raw[0::2], raw[1::2]) if not g.c or len(g.c) < 30]; c = dict(zip(M.NAMES, g.counters())); w = M.check(g, s.parts[0][1]); bad += bool(w)
                line.append(">8" if c["buffer_full"] else str(c["peak"]))
            rows.append((kbit, N, line)); print("  %d kbit/s, N = %d:  %s" % (kbit, N, "  ".join("%2d in a row: %2s" % (k, x) for k, x in zip((3, 7, 14, 28), line))))
    return bad
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40; files = {f: open(os.path.join(B, "rtl", f)).read() for f in V}; files["tb.v"] = open(os.path.join(H, "tb_brg_port_v3.v")).read(); bad = 0
    d0 = build(files); s = scenario(1, n); raw, T = simulate(d0, s.L); r = compare(raw, T, s.parts, True); print("as it is: %s" % r, flush=True); bad += r != "PASS"
    if "--quick" in sys.argv: return bad != 0
    bad += depth(d0); s = scenario(2, 14); ca, bu, po = V[1:]
    for name, fn, a, b in [("CRC without the start bit's zeros", ca, "{1'b0, ident, 3'd0, 4'd6,", "{1'b1, ident, 3'd0, 4'd6,"), ("sign not extended", ca, "ident, 8'd6, {8{value[23]}}", "ident, 8'd6, 8'd0"), ("identifier cut to 8 bits", bu, "o_ident <= list[{sw[is][27:24], es}][10:0]", "o_ident <= list[{sw[is][27:24], es}][7:0]"),
            ("a mark is not taken off", bu, "sm[is][es] <= 0;", "if (es != 3) sm[is][es] <= 0;"), ("all marks taken off at once", bu, "sm[is][es] <= 0;", "sm[is] <= 0;"), ("newest slot first", bu, "for (i = NS - 1; i >= 0; i = i - 1) if (i < n && (sm[i] &", "for (i = 0; i < NS; i = i + 1) if (i < n && (sm[i] &"),
            ("never gives up", bu, "if (sa[i] >= tmax)", "if (0)"), ("given up without a report", bu, 'n_gave <= n_gave + ones(sm[ig]); ev <= 1;', 'n_gave <= n_gave + ones(sm[ig]);'), ("newest not kept to its channels", bu, "newest[ch] && fn", "(newest != 0) && fn"), ("limit not kept", bu, "n >= limit", "n >= NS"),
            ("full: the reading is lost quietly", bu, 'sq[ch] <= sq[ch] + 16\'d1; ev <= 1; ev_kind <= (cu == 0)', 'sq[ch] <= sq[ch] + 16\'d1; ev <= (cu == 0); ev_kind <= (cu == 0)'), ("sequence number stands still when full", bu, "hw <= 0; sq[ch] <= sq[ch] + 16'd1; ev <= 1;", "hw <= 0; ev <= 1;"),
            ("slots not closed up right", bu, "ss[i] <= ss[i+1];", "ss[i] <= ss[i];"), ("buses mixed up", bu, "sb[n] <= bus_[{ch, 2'd0} +: 4]", "sb[n] <= ~bus_[{ch, 2'd0} +: 4]"), ("a stopped bus goes on", po, "ot[1] == 0 && !hold[1]", "ot[1] == 0")]:
        assert files[fn].count(a) == 1, name
        d = build({**files, fn: files[fn].replace(a, b)}); raw, T = simulate(d, s.L); shutil.rmtree(d); r = compare(raw, T, s.parts); print("broken: %-40s %s" % (name, "caught (%s)" % r[:90] if r != "PASS" else "NOT CAUGHT"), flush=True); bad += r == "PASS"
    print("BRIDGE SIMULATION %s" % ("PASS" if not bad else "FAIL")); return bad != 0
if __name__ == "__main__": sys.exit(main())
