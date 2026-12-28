#!/usr/bin/env python3
"""brg1_card_v1.py (bridges, build brg1): Modbus in -> 32-bit word -> Modbus out, on the Kintex card over JTAG user register 4 (chain 4, IR 0x23). The PC plays both outside lines.
Run (Alan's machine), with the brg1 bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg1/card/brg1_card_v1.py
Steps: 1. frames on all 16 channels, both functions, both sizes: byte for byte the same out; 2. sensorpack's workshop frames, the same, and read back by sensorpack's own reader; 3. damaged frames:
nothing out, each one reported with its reason; 4. the tables of the two halves differ: function and size change on the way through. The model (model/bridge_model_v1.py) says what must come back."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(HERE); SP = os.path.join(B, "../../../sensorpack")
CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")
sys.path[:0] = [CORE, os.path.join(B, "model"), SP]
import bridge_model_v1 as M, sp_protocols_v1 as P, sp_core_v1 as C, sp_pack_v1 as SPK
LOG = []; IR_USER4 = 0x23; NAMES = "passed bad_CRC bad_format bad_address cut_short over_24_bits not_as_table frames_out not_in_use does_not_fit lost".split()
def say(s): print(s, flush=True); LOG.append(s)
class Fail(Exception): pass
class Card:
    def __init__(s):
        import jtagport_v3 as jp
        sc = jp.FastOpenOcdScanner("jtag"); sc.cmd("irscan %s 0x%02x" % (sc.tap, IR_USER4)); s.s = jp.JtagSerial("jtag", timeout=0.05, scanner=sc)
        for _ in range(6): s.s.reset_input_buffer()
        while s.s.read(64): pass
        s.m = M.Bridge(); s.clear(); s.send(b"V"); s.wait(lambda: len(s.v) == 8)
        if s.v != b"BRIDGE1 ": raise Fail("the card does not answer as the bridge test (%r): is brg1.bit loaded?" % s.v)
        s.zero()
    def clear(s): s.fr = []; s.cur = b""; s.X = []; s.N = []; s.v = b""; s.c = b""; s.dots = b""; s.odd = b""; s.part = b""
    def send(s, b): s.s.write(bytes(b)); s.s.flush()
    def poll(s):
        d = s.part + s.s.read(2) + s.s.read(s.s.in_waiting); s.part = d[len(d) & ~1:]
        for k, x in zip(d[0::2], d[1::2]):
            if k in b"oe":
                s.cur += bytes([x])
                if k == 101: s.fr.append(s.cur); s.cur = b""
            elif k == 88: s.X.append(x)
            elif k == 78: s.N.append(x)
            elif k == 46: s.dots += bytes([x])
            elif k == 118: s.v += bytes([x])
            elif k == 115: s.c += bytes([x])
            else: s.odd += bytes([k, x])
    def wait(s, f, t=5.0):
        t0 = time.time()
        while not f() and time.time() - t0 < t: s.poll()
        return f()
    def done(s, cmd):
        n = len(s.dots); s.send(cmd)
        if not s.wait(lambda: len(s.dots) > n): raise Fail("no answer to %r" % cmd[:1])
    def zero(s): s.done(b"Z"); s.clear(); s.m.zero()
    def table(s, side, ch, e): s.done(bytes([84, side, ch, e])); (s.m.tout if side else s.m.tin)[ch] = e
    def burst(s, b):
        assert len(b) <= 64; s.m.burst(b); s.send(bytes([68, len(b)]) + bytes(b)); s.wait(lambda: len(s.fr) >= len(s.m.frames) and len(s.X) >= len(s.m.X) and len(s.N) >= len(s.m.N), 2.0)
    def finish(s, what):
        time.sleep(0.05); s.poll(); s.send(b"S"); s.wait(lambda: len(s.c) == 22); c = [s.c[i] | s.c[i + 1] << 8 for i in range(0, len(s.c) - 1, 2)]; m = s.m
        ok = (s.fr, s.X, s.N, c, s.odd, s.cur) == (m.frames, m.X, m.N, m.counters(), b"", b"")
        say("%s: %s" % (what, "right" if ok else "WRONG"))
        if not ok:
            for name, a, b in (("frames", [f.hex() for f in s.fr], [f.hex() for f in m.frames]), ("refused frames", s.X, m.X), ("refused words", s.N, m.N), ("counters", dict(zip(NAMES, c)), dict(zip(NAMES, m.counters()))), ("odd bytes", s.odd.hex(), "")):
                if a != b: say("   %s: got %s\n   %s wanted %s" % (name, str(a)[:400], " " * len(name), str(b)[:400]))
        s.zero(); return not ok
def main():
    say("== brg1: Modbus in, 32-bit word, Modbus out, over JTAG user register 4, %s ==" % time.strftime("%Y-%m-%d %H:%M")); r = random.Random(21); bad = 0; t0 = time.time(); k = None
    try:
        k = Card(); kinds = [(i % 4) << 1 | 1 for i in range(16)]
        for ch in range(16): k.table(0, ch, kinds[ch]); k.table(1, ch, kinds[ch])
        sent = []
        for i in range(24):
            b = b""
            for j in range(7 if i % 2 else 1): ch = (i * 5 + j) % 16; lim = 1 << (15 if kinds[ch] & 4 else 23); f = M.frame(ch, kinds[ch], r.choice([r.randrange(-lim, lim), -lim, lim - 1, 0, -1])); b += f; sent.append(f)
            k.burst(b)
        same = k.fr == sent; bad += not same; bad += k.finish("1. %d frames, 16 channels, functions 3 and 4, two and four bytes, alone and seven in a row: out byte for byte as in: %s" % (len(sent), "yes" if same else "NO"))
        for ch in range(16): k.table(0, ch, 1); k.table(1, ch, 1)
        sc = json.load(open(os.path.join(SP, "scenarios", "workshop_v1.json"))); ws = [w for w in C.words_of(SPK.build(sc).run(sc["duration_ms"])) if w >> 25 & 7 == 2][:100]; vals = [(c, v) for c, _, v in map(C.unword, ws)]
        sent = [P.Modbus([c]).encode([(c, v)], 0, 0) for c, v in vals]
        for f in sent: k.burst(f)
        same = k.fr == sent and [P.Modbus([c]).decode(f) for (c, _), f in zip(vals, k.fr)] == [[x] for x in vals]; bad += not same
        bad += k.finish("2. %d frames of the sensorpack workshop: the same out, and read back by sensorpack with the right values: %s" % (len(sent), "yes" if same else "NO"))
        g = M.frame(3, 1, 777); flip = lambda i, x: g[:i] + bytes([g[i] ^ x]) + g[i + 1:]
        cases = [flip(8, 1), flip(4, 128), flip(1, 5), flip(2, 1), flip(0, 32), g[:5], g[:1], M.frame(3, 1, 1 << 23), M.frame(3, 1, -(1 << 23) - 1), M.frame(3, 3, 5), M.frame(3, 5, 5), g] + [flip(i, 1 << r.randrange(8)) for i in range(9) for _ in range(4)]
        for f in cases: k.burst(f)
        nf, nx = len(k.fr), len(k.X); bad += nf != 1; bad += k.finish("3. %d frames, all damaged or not allowed but one: %d reported, %d out" % (len(cases), nx, nf))
        for ch in range(16): k.table(1, ch, [1, 3, 5, 7, 0][ch % 5])
        for i in range(60): k.burst(M.frame(i % 16, 1, r.choice([r.randrange(-1 << 23, 1 << 23), r.randrange(-30000, 30000), 32767, 32768, -32768, -32769])))
        nf, nn = len(k.fr), len(k.N); bad += k.finish("4. 60 frames, function or size changed by the table on the way out: %d out, %d reported (channel closed, or value too big for two bytes)" % (nf, nn))
    except Fail as e: say("FAIL: %s" % e); bad += 1
    say("BRIDGE CARD TEST %s (%.1f s)" % ("PASS" if not bad else "FAIL", time.time() - t0))
    if k: k.s.close()
    return bad != 0
if __name__ == "__main__": sys.exit(main())
