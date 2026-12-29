#!/usr/bin/env python3
"""test_brg_port_v4.py: Modbus, CAN and NMEA in at the same time, one buffered serial line of NMEA text out: brg_port_v4 against the model (Verilator 5), the slots needed when several lines speak at once,
then copies broken on purpose, which must fail. Times are about 1/11 of the real ones (40 clocks a bit instead of 434)."""
import os, random, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path[:0] = [os.path.join(B, "model"), os.path.join(B, "../../../sensorpack")]
import bridge_model_v4 as M, sp_protocols_v1 as P
EDGE = [0, 1, -1, 9, 10, -10, 999999, 1000000, 32768, -32769, (1 << 23) - 1, -1 << 23]; V = sorted(f for f in os.listdir(os.path.join(B, "rtl")) if f.endswith(".v"))
class Script:
    def __init__(s, seed): s.L = []; s.m = M.Bridge(); s.parts = []; s.r = random.Random(seed); s.seq = {}
    def cmd(s, b): s.L.append("c %d %s" % (len(b), " ".join("%02x" % x for x in b)))
    def two(s, k, v): s.cmd(bytes([ord(k), v & 255, v >> 8]))
    def tab(s, line, n, e):
        s.cmd([84, line << 4 | n, e & 255, e >> 8]); s.m.t[line][n] = e
        if line == M.CAN: s.m.last.pop(n, None)
    def map(s, line, n, ch): e = 0 if ch is None else 16 | ch; s.cmd([67, line << 4 | n, e]); s.m.map[line << 4 | n] = e
    def out(s, ch, k, x): s.cmd([82, 4 * ch + k, x & 255, x >> 8]); s.m.r[4 * ch + k] = x
    def newest(s, m): s.two("M", m); s.m.newest = m
    def quiet(s): s.L.append("i")
    def wait(s, n): s.L.append("w %d" % n)
    def burst(s, line, fs): b = b"".join(fs); assert len(b) <= 64; s.cmd(bytes([68, line, len(b)]) + b); s.m.burst(line, b)
    def fr(s, line, n, v):
        """a good frame for the line's own number n"""
        if line == M.MODBUS: return M.frame(n, s.m.t[0][n], v)
        if line == M.NMEA: return M.sentence(n, v)
        s.seq[n] = s.seq.get(n, s.r.randrange(65536)) + 1 & 0xFFFF; return M.can_frame(s.m.t[1][n] & 2047, v, s.seq[n])
    def end(s, name, also=lambda g, m: ""):
        s.quiet(); s.cmd(b"S"); s.quiet(); s.cmd(b"Z"); s.quiet(); m = M.Bridge(); m.__dict__.update(s.m.__dict__); m.r = list(s.m.r); s.parts.append((name, m, also)); s.m.zero()
    def val(s): return s.r.choice(EDGE + [s.r.randrange(-1 << 23, 1 << 23)] * 6)
def nothing_dropped(g, m): return "something was dropped" if g.E["W"] or g.E["G"] or g.E["F"] else ""
def setup(s):
    """own numbers 0 to 4 on each line; all three lines have a number 1, each with a channel of its own; channel = number sent out"""
    for n in range(16): s.tab(0, n, 1 if n != 3 else 5); s.tab(1, n, 1 << 11 | (0x100 + n if n < 3 else 0x7F0 + n if n < 5 else 0)); [s.map(l, n, 5 * l + n if n < 5 else None) for l in range(3)]
    for n in range(5, 16): s.tab(1, n, 0)
    for ch in range(16):
        for k in range(4): s.out(ch, k, M.out(ch) if k == 0 and ch < 15 else 0)
def good(s, line, n): v = s.val(); return s.fr(line, n, v if not (line == 0 and s.m.t[0][n] & 4) else (v + 32768) % 65536 - 32768)
def scenario(seed, n):
    s = Script(seed); r = s.r; setup(s)
    vs = []
    for line in range(3):                                                    # each line alone, every edge value; what sensorpack's own reader makes of the text must be the same
        for v in EDGE:
            s.burst(line, [s.fr(line, 1, v)]); vs.append((5 * line + 1, v)); s.quiet()
    s.end("each line alone, edge values", lambda g, m: nothing_dropped(g, m) or ("" if [P.NMEA([c]).decode(l + b"\n") for (c, v), l in zip(vs, g.lines())] == [[x] for x in vs] else "sensorpack reads it differently"))
    for _ in range(n):
        for line in range(3): s.burst(line, [good(s, line, r.randrange(5)) for _ in range(r.randrange(1, 4))])
        s.wait(60000)
    s.end("three lines at the same time", nothing_dropped)
    for _ in range(2 * n):                                                    # damage
        line = r.randrange(3); g = bytearray(good(s, line, r.randrange(5))); k = r.randrange(12)
        if k < 4: g[r.randrange(len(g))] ^= 1 << r.randrange(8)
        elif k == 4: g = g[:r.randrange(1, len(g))]
        elif k == 5: g = bytearray(r.randrange(256) for _ in range(r.randrange(1, 25)))
        elif k == 6 and line == 1: g = bytearray(M.can_frame(r.choice([0x100, 0x3FF, 0x7F3]), r.choice([1 << 23, -(1 << 23) - 1, 5]), r.randrange(65536))); s.seq = {}
        elif k == 7 and line == 1: s.seq = {}                                 # the sender starts anew: a jump
        elif k in (6, 7) and line == 2:
            body = r.choice(["PSNS,16,5", "PSNS,99,5", "PSNS,1,8388608", "PSNS,1,-8388609", "PSNS,1,00000005", "PSNS,1,0000005", "PSNS,01,5", "PSNS,1,-0", "PSNS,1,", "PSNS,,5", "PSNS,1,5,6", "PSNS,1,--5", "PSNS,123,4", "GPGLL,1,5"])
            g = bytearray(("$%s*%02X\r\n" % (body, P.nmea_sum(body))).encode())
        elif k in (6, 7): g = bytearray(M.frame(1, 1, 1 << 23)); g = g if r.random() < .5 else bytearray(M.frame(1, 3, 7))
        elif k == 8: g = g + g[:len(g) // 2]
        elif k == 9 and line == 2: g = g[:len(g) // 2] + g
        elif k == 10: g = bytearray(good(s, line, r.randrange(3)) if line == 1 else s.fr(line, r.randrange(5, 16), 5))      # a number without a channel
        s.burst(line, [bytes(g)[:64]]); s.quiet()
    s.end("damaged and odd traffic on all lines", nothing_dropped)
    s.seq = {}; c = lambda i, v, q=5: M.can_frame(i, v, q); nm = lambda b: ("$%s*%02X\r\n" % (b, P.nmea_sum(b))).encode(); x = bytearray(M.sentence(1, 123)); x[8] ^= 1       # one of each kind, every time
    for line, f in [(1, c(0x500, 1)), (1, c(0x200, 1)), (1, c(0x3FF, 1)), (1, c(0x101, 1 << 23)), (1, c(0x101, -(1 << 23) - 1)), (1, c(0x101, 7, 9)), (1, c(0x7F3, 7, 1) + c(0x7F3, 8, 2)), (0, M.frame(1, 1, 1 << 23)), (0, M.frame(1, 3, 7)),
                    (2, bytes(x)), (2, M.sentence(1, 5).replace(b"*", b"5*"))] + [(2, nm(b)) for b in ("PSNS,16,5", "PSNS,1,8388608", "PSNS,1,-8388609", "PSNS,1,00000005", "PSNS,1,0000005", "PSNS,01,5", "PSNS,1,-0", "PSNS,1,", "PSNS,,5", "PSNS,1,--5", "PSNS,123,4", "GPGLL,1,5")] + [(2, M.sentence(1, 5)[:9] + M.sentence(1, 6))]:
        s.burst(line, [f]); s.quiet()
    s.end("one frame of every odd kind", nothing_dropped); s.seq = {}; [s.tab(1, n, s.m.t[1][n]) for n in range(5)]
    for ch in range(15): s.out(ch, 0, 0); s.out(ch, 0, M.out(ch) if ch % 3 else 0); s.out(ch, 3, M.out(15) if ch == 7 else 0)
    for _ in range(n): line = r.randrange(3); s.burst(line, [good(s, line, r.randrange(5)) for _ in range(2)]); s.quiet()
    s.end("a reading to two numbers, some to none", nothing_dropped)
    for ch in range(15): s.out(ch, 0, M.out(ch)); s.out(ch, 3, 0)
    s.newest(0x7FFF)
    for _ in range(n):
        for line in range(3): s.burst(line, [good(s, line, r.randrange(2)) for _ in range(3)])
        s.wait(27000)
    def last(g, m):
        l = {c: v for c, v, o in m.R}; miss = [c for c, v in l.items() if [x for x in g.lines() if x.split(b",")[1] == b"%d" % c][-1:] != [M.sentence(c, v)[:-1]]]
        return "the newest reading did not arrive for channels %s" % miss if miss else "" if g.E["W"] and not g.E["F"] else "nothing was replaced, or the buffer was full"
    s.end("too much for the line, only the newest counts", last)
    s.newest(0); s.two("O", 60)
    for i in range(n):
        s.cmd([72, i // 5 & 1]); [s.burst(line, [good(s, line, r.randrange(5))]) for line in range(3)]; s.wait(30000)
    s.cmd([72, 0]); s.end("the line out stopped now and then", lambda g, m: "" if g.E["G"] else "nothing was given up")
    s.cmd([76, 2]); s.two("O", 60000)
    for _ in range(n // 3):
        for line in range(3): s.burst(line, [good(s, line, r.randrange(5)) for _ in range(3)])
        s.wait(32000)
    s.end("only two slots allowed", lambda g, m: "" if g.counters()[13] == 2 and g.E["F"] else "%d slots used" % g.counters()[13]); return s
def build(files):
    d = tempfile.mkdtemp(prefix="brg4t_")
    for f, x in files.items(): open(os.path.join(d, f), "w").write(x)
    subprocess.run(["verilator", "--binary", "--timing", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O1", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "tb", "--Mdir", "o", "tb.v"] + [f for f in files if f != "tb.v"], cwd=d, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return d
def simulate(d, L):
    open(d + "/stim.txt", "w").write("\n".join(L) + "\n")
    try: o = subprocess.run(["o/Vtb"], cwd=d, capture_output=True, text=True, timeout=150).stdout.split("\n")
    except subprocess.TimeoutExpired: return None, None
    T = [l for l in o if l.startswith("T")]; return [int(l, 16) for l in o if len(l) == 2], [int(x) for x in T[0].split()[1:]] if T else None
def compare(raw, T, parts, show=False):
    if raw is None or T is None: return "it hung"
    k = M.Reader(); i = 0
    for a, b in zip(raw[0::2], raw[1::2]):
        k.pair(a, b)
        if len(k.c) == 30:
            name, m, also = parts[i]; w = M.check(k, m) or also(k, m); c = dict(zip(M.NAMES, k.counters()))
            if show: print("  %-46s good %3d %3d %3d, refused %3d %3d %3d, jumps %2d, no channel %2d; %3d lines due, %3d sent, replaced %d, given up %d, no room %d, slots used %d: %s" % ((name,) + tuple(c[x] for x in "modbus_ok can_ok nmea_ok modbus_bad can_bad nmea_bad jumps no_channel".split()) + (m.due(),) + tuple(c[x] for x in "sent replaced gave_up buffer_full peak".split()) + (w or "right",)))
            if w: return "%s: %s" % (name, w[:200])
            i += 1; k.clear()
    return "%d of %d parts" % (i, len(parts)) if i != len(parts) else "bytes sent while the line was stopped" if T[0] else "PASS"
def depth(d0):
    print("slots needed: every line sends k readings in a row, all at the same moment, into one line of text at 115,200 baud"); bad = 0
    for name, lines in (("Modbus", [0]), ("Modbus and NMEA", [0, 2]), ("CAN", [1]), ("all three", [0, 1, 2])):
        o = []
        for k in (1, 2, 3):
            s = Script(5); setup(s); s.two("O", 60000); [s.burst(l, [s.fr(l, j, 100000 + j) if not (l == 0 and j == 3) else s.fr(l, j, 100) for j in range(k)]) for l in lines]; s.end("depth")
            raw, T = simulate(d0, s.L); g = M.Reader(); [g.pair(a, b) for a, b in zip(raw[0::2], raw[1::2]) if len(g.c) < 30]; c = dict(zip(M.NAMES, g.counters())); bad += bool(M.check(g, s.parts[0][1])); o.append("k = %d: %s" % (k, "over 8" if c["buffer_full"] else c["peak"]))
        print("  %-16s %s" % (name, "   ".join(o)))
    return bad
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40; files = {f: open(os.path.join(B, "rtl", f)).read() for f in V}; files["tb.v"] = open(os.path.join(H, "tb_brg_port_v4.v")).read(); bad = 0
    d0 = build(files); s = scenario(1, n); raw, T = simulate(d0, s.L); r = compare(raw, T, s.parts, True); print("as it is: %s" % r, flush=True); bad += r != "PASS"
    if "--quick" in sys.argv: return bad != 0
    s = Script(7); setup(s); [s.burst(2, [M.sentence(1, 1000000 + 10 * i + j) for j in range(3)]) for i in range(9)]; s.quiet(); s.cmd(b"S"); s.quiet()       # more than the test port can hold: it must go on, and count the loss
    raw, T = simulate(d0, s.L); g = M.Reader(); [g.pair(a, b) for a, b in zip((raw or [])[0::2], (raw or [])[1::2])]; ok = raw is not None and len(g.c) == 30 and g.counters()[14] > 0 and all(l + b"\n" in {M.sentence(11, 1000000 + 10 * i + j) for i in range(9) for j in range(3)} for l in g.lines())
    print("port overfilled: %d of 27 lines came out, all whole, the loss was counted: %s" % (len(g.lines()), "PASS" if ok else "FAIL")); bad += not ok
    bad += depth(d0); s = scenario(2, 30); ca, nm, mb, me, po, lo = "in_can_v1.v in_nmea_v1.v in_modbus_v1.v brg_merge_v1.v brg_port_v4.v line_uart_tx_v1.v".split()
    for name, fn, a, b in [("CAN: CRC not checked", ca, "if ({ch, cl} != {1'b0, crc})", "if (0)"), ("CAN: unknown identifier taken", ca, "else if (!hit)", "else if (0)"), ("CAN: large value cut and passed", ca, "if (over) begin", "if (0) begin"), ("CAN: jump not seen", ca, "seen[hn] <= 1;", ""),
            ("CAN: identifier compared in 8 bits", ca, "t[i] == {1'b1, id}", "{t[i][11], t[i][7:0]} == {1'b1, id[7:0]}"), ("NMEA: sum not checked", nm, "if (rx != cs)", "if (0)"), ("NMEA: number over 15 taken", nm, "else if (id > 7'd15)", "else if (0)"), ("NMEA: 8 digits taken", nm, "if (nd == 4'd7) over <= 1;", "if (0) over <= 1;"),
            ("NMEA: -8388608 refused", nm, "(m > 24'h800000)", "(m > 24'h7FFFFF)"), ("NMEA: a new $ is not a new start", nm, 'if (b == "$") begin', 'if (b == "$" && (st == IDLE || st == HUNT)) begin'), ("NMEA: minus sign lost", nm, "neg ? 24'd0 - m : m", "m"), ("Modbus: table not used", mb, ".t_entry(t[ti])", ".t_entry(3'b001)"),
            ("merge: map without the line", me, "map[{s, w[31:28]}]", "map[{2'd0, w[31:28]}]"), ("merge: no channel, no report", me, "end else ev_un <= 1;", "end"), ("merge: a word taken twice", me, "hv[s] <= 0; turn", "if (!ov) hv[s] <= 0; turn"), ("line out does not stop", lo, "bv && go && !busy", "bv && !busy")]:
        assert files[fn].count(a) == 1, name
        d = build({**files, fn: files[fn].replace(a, b)}); raw, T = simulate(d, s.L); shutil.rmtree(d); r = compare(raw, T, s.parts); print("broken: %-42s %s" % (name, "caught (%s)" % r[:100] if r != "PASS" else "NOT CAUGHT"), flush=True); bad += r == "PASS"
    def merge(src):
        with tempfile.TemporaryDirectory() as d: open(d + "/m.v", "w").write(src); subprocess.check_call(["iverilog", "-g2012", "-o", d + "/t", d + "/m.v", os.path.join(H, "tb_brg_merge_v1.v")]); return subprocess.run(["vvp", d + "/t"], capture_output=True, text=True).stdout.split("\n")[0]
    r = merge(files[me]); print("the merge alone, three lines often in the same clock: %s" % r); bad += "PASS" not in r
    for name, a, b in [("word lost when the buffer waits", "(!ov || ordy)", "1'b1"), ("a line without its turn", "&& j >= turn) s = j;", "&& j > turn) s = NI - 1;")]:
        assert files[me].count(a) == 1, name
        r = merge(files[me].replace(a, b)); print("broken: merge alone: %-29s %s" % (name, "NOT CAUGHT" if "PASS" in r else "caught (%s)" % r)); bad += "PASS" in r
    print("BRIDGE SIMULATION %s" % ("PASS" if not bad else "FAIL")); return bad != 0
if __name__ == "__main__": sys.exit(main())
