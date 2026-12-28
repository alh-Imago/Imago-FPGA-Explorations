#!/usr/bin/env python3
"""test_brg_port_v1.py: the bridge brg_port_v1 against the Python model (Icarus Verilog), then copies broken on purpose, which must fail."""
import os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path[:0] = [os.path.join(B, "model")]
import bridge_model_v1 as M
P = M.P if hasattr(M, "P") else __import__("sp_protocols_v1")
def stim(seed, count):
    """commands for the card and, from the model, what must come back"""
    r = random.Random(seed); L = []; want = []; m = M.Bridge()
    def cmd(b): L.append("c %d %s" % (len(b), " ".join("%02x" % x for x in b)))
    def tab(side, ch, e): cmd([84, side, ch, e]); (m.tout if side else m.tin)[ch] = e; L.append("i")
    def done(): L.append("i"); cmd(b"S"); L.append("i"); want.append((m.frames, m.X, m.N, m.counters())); cmd(b"Z"); L.append("i"); m.zero()
    def val(): return r.choice([r.randrange(-1 << 23, 1 << 23), r.randrange(-40000, 40000), r.choice([0, -1, 32767, 32768, -32768, -32769, (1 << 23) - 1, -1 << 23])])
    # 1: the same table on both sides: what goes in comes out, byte for byte
    kinds = [r.randrange(4) << 1 | 1 for _ in range(16)]; sent = []
    for ch in range(16): tab(0, ch, kinds[ch]); tab(1, ch, kinds[ch])
    for _ in range(count):
        b = b""
        for _ in range(r.randrange(1, 7)):
            ch = r.randrange(16); v = val(); v = v if not kinds[ch] & 4 else (v + 32768) % 65536 - 32768; f = M.frame(ch, kinds[ch], v); b += f; sent.append(f)
        cmd(bytes([68, len(b)]) + b); L.append("i"); m.burst(b)
    assert m.frames == sent; done()
    # 2: damaged and odd traffic
    for _ in range(count * 2):
        ch = r.randrange(16); f = bytearray(M.frame(ch, r.choice([kinds[ch], kinds[ch], r.randrange(4) << 1]), r.choice([val(), r.randrange(-1 << 31, 1 << 31)]))); k = r.randrange(9)
        if k == 0: f[r.randrange(len(f))] ^= 1 << r.randrange(8)
        if k == 1: f = f[:r.randrange(1, len(f))]
        if k == 2: f = bytearray(r.randrange(256) for _ in range(r.randrange(1, 20)))
        if k == 3: f[0] = r.choice([0, 17, 200])
        if k > 5: f += M.frame(r.randrange(16), 1, 5)
        cmd(bytes([68, len(f)]) + f); L.append("i"); m.burst(f)
    done()
    # 3: different tables: function and size are changed on the way through, some channels closed
    for ch in range(16): tab(0, ch, 1); tab(1, ch, [1, 3, 5, 7, 0][ch % 5])
    for _ in range(count): f = M.frame(r.randrange(16), 1, val()); cmd(bytes([68, len(f)]) + f); L.append("i"); m.burst(f)
    done()
    return L, want
def simulate(files, L, d):
    for f, s in files.items(): open(os.path.join(d, f), "w").write(s)
    open(d + "/stim.txt", "w").write("\n".join(L) + "\n"); subprocess.check_call(["iverilog", "-g2012", "-o", "t"] + list(files), cwd=d)
    try: out = subprocess.run(["vvp", "t"], cwd=d, capture_output=True, text=True, timeout=400).stdout.split("\n")
    except subprocess.TimeoutExpired: return None, None
    T = [l for l in out if l.startswith("T")]; return bytes(int(l, 16) for l in out if len(l) == 2), [int(x) for x in T[0].split()[1:]] if T else None
def split(raw):
    """the bytes to the PC -> one (frames, X, N, counters) for each time the counters were asked for"""
    res = []; fr = []; cur = b""; X = []; N = []; s = b""; odd = []
    for k, v in zip(raw[0::2], raw[1::2]):
        if k in b"oe": cur += bytes([v]); fr += [cur] if k == 101 else []; cur = b"" if k == 101 else cur
        elif k == 88: X.append(v)
        elif k == 78: N.append(v)
        elif k == 115:
            s += bytes([v])
            if len(s) == 22: res.append((fr, X, N, [s[i] | s[i + 1] << 8 for i in range(0, 22, 2)])); fr = []; X = []; N = []; s = b""
        elif k != 46: odd.append((k, v))
    return res, odd, cur
def compare(raw, T, want):
    if raw is None: return "it hung"
    if T is None: return "it did not end"
    res, odd, cur = split(raw)
    if odd or cur: return "unexpected bytes"
    if len(res) != len(want): return "%d of %d parts" % (len(res), len(want))
    for i, (g, w) in enumerate(zip(res, want)):
        for name, a, b in zip(("frames", "refused frames", "refused words", "counters"), g, w):
            if a != b: return "part %d: %s differ" % (i + 1, name)
    return "line timing: %d bytes, %d pauses too short" % tuple(T[:2]) if T[0] or T[1] else "PASS"
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300; L, want = stim(1, n); bad = 0
    files = {f: open(p).read() for f, p in [(f, os.path.join(B, "rtl", f)) for f in ("wf_modbus_rx_v2.v", "wf_modbus_tx_v1.v", "brg_port_v1.v")] + [("tb.v", os.path.join(H, "tb_brg_port_v1.v"))]}
    with tempfile.TemporaryDirectory() as d: raw, T = simulate(files, L, d); r = compare(raw, T, want)
    print("as it is: %s" % r); bad += r != "PASS"
    for i, w in enumerate(want): print("  part %d: %d frames out, %d frames refused %s, %d words refused, lost %d" % (i + 1, len(w[0]), len(w[1]), {k: w[1].count(k) for k in range(1, 7)}, len(w[2]), w[3][10]))
    # more than the port can hold: the loss must be counted, and no broken frame may come out
    m = M.Bridge(); L2 = []
    for ch in range(16): L2 += ["c 4 54 00 %02x 01" % ch, "i", "c 4 54 01 %02x 01" % ch, "i"]
    for k in range(12): b = b"".join(M.frame(j % 16, 1, k * 7 + j) for j in range(7)); L2.append("c 65 44 3f " + " ".join("%02x" % x for x in b));
    L2 += ["i", "c 1 53", "i"]
    with tempfile.TemporaryDirectory() as d: raw, T = simulate(files, L2, d)
    (fr, X, N, c), = split(raw)[0]; lost = c[10]; ok = lost > 0 and len(fr) == c[7] and all(M.parse(f, [1] * 16)[0][0] == "ok" for f in fr); print("too much at once: %d frames sent in, %d out, all whole, %d counted as lost: %s" % (84, len(fr), lost, "PASS" if ok else "FAIL")); bad += not ok
    rx, tx, po = "wf_modbus_rx_v2.v", "wf_modbus_tx_v1.v", "brg_port_v1.v"; Ls, ws = stim(2, 60)
    for name, fn, a, b in [("CRC not checked", rx, "if ({b, crcl} == crc) begin", "if (1) begin"), ("table not checked on the way in", rx, "if (!as_table)", "if (0)"), ("large value cut and passed", rx, "else if (sat_hi || sat_lo) begin", "else if (0) begin"),
            ("CRC bytes swapped on the way out", tx, "(st == CRCL) ? crc[7:0] : crc[15:8]", "(st == CRCL) ? crc[15:8] : crc[7:0]"), ("sign lost", tx, "{8{w[23]}}", "8'd0"), ("value cut to two bytes", tx, "else if (two && !fits)", "else if (0)"),
            ("closed channel sent", tx, "if (!en)", "if (0)"), ("burst played before it is all in", po, "else if (nb != 0) begin", "else if (lw != lr) begin"), ("no pause after a frame", tx, "q <= GAP;", "q <= 0;"), ("one table for both halves", po, ".t_entry(tout[to])", ".t_entry(tin[to])"), ("function always 3", tx, "fn4 ? 8'd4 : 8'd3", "8'd3")]:
        assert files[fn].count(a) == 1, name
        with tempfile.TemporaryDirectory() as d: raw, T = simulate({**files, fn: files[fn].replace(a, b)}, Ls, d); r = compare(raw, T, ws)
        print("broken: %-34s %s" % (name, "caught (%s)" % r if r != "PASS" else "NOT CAUGHT")); bad += r == "PASS"
    print("BRIDGE SIMULATION %s" % ("PASS" if not bad else "FAIL")); return bad != 0
if __name__ == "__main__": sys.exit(main())
