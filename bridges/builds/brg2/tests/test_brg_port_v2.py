#!/usr/bin/env python3
"""test_brg_port_v2.py: Modbus in, copies, Modbus and two NMEA lines out: brg_port_v2 against the Python model (Icarus Verilog), then copies broken on purpose, which must fail."""
import os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, os.path.join(B, "model"))
import bridge_model_v2 as M, sp_protocols_v1 as P
EDGE = [0, 1, -1, 9, 10, -10, 99, 100, 999999, 1000000, -1000000, 32767, 32768, -32768, -32769, (1 << 23) - 1, -1 << 23]
def stim(seed, count):
    r = random.Random(seed); L = []; want = []; m = M.Bridge()
    def cmd(b): L.append("c %d %s" % (len(b), " ".join("%02x" % x for x in b)))
    def tab(side, ch, e): cmd([84, side, ch, e]); m.t[side][ch] = e; L.append("i")
    def route(ch, k, x): cmd([82, ch * 4 + k, x]); m.r[ch * 4 + k] = x; L.append("i")
    def done(): L.append("i"); cmd(b"S"); L.append("i"); want.append(m.result()); cmd(b"Z"); L.append("i"); m.zero()
    def val(): return r.choice([r.randrange(-1 << 23, 1 << 23), r.randrange(-40000, 40000), r.randrange(-120, 120), r.choice(EDGE)])
    def burst(fs): b = b"".join(fs); cmd(bytes([68, len(b)]) + b); L.append("i"); m.burst(b)
    # 1: each channel to all three lines under its own number, every edge value on every channel
    for ch in range(16):
        tab(0, ch, 1); [tab(s, ch, 1) for s in (1, 2, 3)]; [route(ch, k, M.route(k, ch)) for k in range(3)]
    vs = [(ch, v) for ch in range(16) for v in EDGE] + [(r.randrange(16), val()) for _ in range(count)]
    for ch, v in vs: burst([M.frame(ch, 1, v)])
    for line in (1, 2):                                                        # sensorpack's own writer and reader agree with what the model wants
        for (ch, v), s in zip(vs, m.L[line]): assert P.NMEA([ch]).encode([(ch, v)], 0, 0) == s and P.NMEA([ch]).decode(s) == [(ch, v)]
    done()
    # 2: random routes: up to four copies, new numbers, the same line more than once, closed channels, no route (channel 5), only the last entry used (channel 6); up to seven frames in a row, some damaged
    for _ in range(4):
        for ch in range(16):
            for s in range(1, 4): tab(s, ch, r.choice([1, 1, 1, 3, 5, 7, 0]) if s == 1 else r.choice([1, 1, 1, 0]))
            for k in range(4): route(ch, k, 0 if ch == 5 or (ch == 6 and k < 3) or (ch != 6 and r.random() < .3) else M.route(r.randrange(3), r.randrange(16)))
        for _ in range(count // 4):
            fs = [M.frame(r.randrange(16), 1, val()) for _ in range(r.randrange(1, 8))]
            if r.random() < .2: g = bytearray(fs[-1]); g[r.randrange(9)] ^= 1 << r.randrange(8); fs[-1] = bytes(g)
            burst(fs)
        done()
    return L, want
def simulate(files, L, d):
    for f, s in files.items(): open(os.path.join(d, f), "w").write(s)
    open(d + "/stim.txt", "w").write("\n".join(L) + "\n"); subprocess.check_call(["iverilog", "-g2012", "-o", "t"] + list(files), cwd=d)
    try: out = subprocess.run(["vvp", "t"], cwd=d, capture_output=True, text=True, timeout=500).stdout.split("\n")
    except subprocess.TimeoutExpired: return None, None
    T = [l for l in out if l.startswith("T")]; return [int(l, 16) if "x" not in l else 0 for l in out if len(l) == 2], [int(x) for x in T[0].split()[1:]] if T else None
def compare(raw, T, want):
    if raw is None: return "it hung"
    if T is None: return "it did not end"
    k = M.Reader(); part = 0
    for a, b in zip(raw[0::2], raw[1::2]):
        k.pair(a, b)
        if len(k.c) == 36:
            if part == len(want): return "too many parts"
            for name, g, w in zip(("lines", "refused frames", "refused words", "words without a route", "counters"), k.result(), want[part]):
                if g != w: return "part %d: %s differ" % (part + 1, name)
            part += 1; k.clear()
    if part != len(want) or k.odd or any(k.cur) or any(k.L): return "%d of %d parts, or something left over" % (part, len(want))
    return "line timing: %d bytes, %d pauses too short" % tuple(T[:2]) if T[0] or T[1] else "PASS"
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200; L, want = stim(1, n); bad = 0
    V = ("wf_modbus_rx_v2.v", "wf_modbus_tx_v1.v", "wf_nmea_tx_v1.v", "brg_fan_v1.v", "brg_port_v2.v"); files = {f: open(os.path.join(B, "rtl", f)).read() for f in V}; files["tb.v"] = open(os.path.join(H, "tb_brg_port_v2.v")).read()
    with tempfile.TemporaryDirectory() as d: raw, T = simulate(files, L, d); r = compare(raw, T, want)
    print("as it is: %s" % r); bad += r != "PASS"
    for i, w in enumerate(want): print("  part %d: %d words in, out on the three lines %s, %d frames refused, words refused %s, without a route %d, lost %d" % (i + 1, w[4][0], [len(x) for x in w[0]], len(w[1]), [len(x) for x in w[2]], len(w[3]), w[4][17]))
    rx, nm, fa, po = V[0], V[2], V[3], V[4]; Ls, ws = stim(2, 40)
    for name, fn, a, b in [("$ counted in the NMEA sum", nm, "(st == HEAD && p != 3'd0)", "(st == HEAD)"), ("NMEA sum in small letters", nm, "8'd55 + x", "8'd87 + x"), ("minus sign missing", nm, "st <= neg ? SIGN : DIG;", "st <= DIG;"), ("leading zero kept", nm, "p != 3'd6) begin d", "p != 3'd5) begin d"),
            ("add 3 one too late", nm, "> 4'd4)", "> 4'd5)"), ("channel over 9 cut to one digit", nm, "if (p == 3'd5) st <= (id > 4'd9) ? ID1 : ID0;", "if (p == 3'd5) st <= ID0;"), ("NMEA closed channel sent", nm, "if (t_entry[0]) st <= DEC;", "if (1) st <= DEC;"),
            ("fourth copy missing", fa, "go = run && !k[2]", "go = run && k < 3'd3"), ("fourth entry not counted as a route", fa, "else if (k[2]) begin", "else if (k == 3'd3) begin"), ("copy keeps the old channel", fa, "{e[3:0], w[27:0]}", "w"), ("missing route not reported", fa, "ev_none <= !any;", "ev_none <= 0;"), ("copies to the wrong line", fa, "(e[5:4] == g)", "(e[5:4] == (g ^ 1))"),
            ("NMEA lines share one table", po, ".t_entry(t2[o2])", ".t_entry(t1[o2])"), ("lines mixed up in the reports", po, "ob[8*pick +: 8]", "ob[8*turn +: 8]")]:
        assert files[fn].count(a) == 1, name
        with tempfile.TemporaryDirectory() as d: raw, T = simulate({**files, fn: files[fn].replace(a, b)}, Ls, d); r = compare(raw, T, ws)
        print("broken: %-34s %s" % (name, "caught (%s)" % r if r != "PASS" else "NOT CAUGHT")); bad += r == "PASS"
    print("BRIDGE SIMULATION %s" % ("PASS" if not bad else "FAIL")); return bad != 0
if __name__ == "__main__": sys.exit(main())
