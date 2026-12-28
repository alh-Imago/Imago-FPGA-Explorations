#!/usr/bin/env python3
"""brg2_card_v1.py (bridges, build brg2): Modbus in -> 32-bit word -> up to four copies -> one Modbus and two NMEA lines, on the Kintex card over JTAG user register 4. The PC plays all the outside lines.
Run (Alan's machine), with the brg2 bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg2/card/brg2_card_v1.py
Steps: 1. sensorpack's workshop frames to all three lines, the NMEA text read back by sensorpack's own reader; 2. one Modbus unit to four places; 3. values at the edges on every channel;
4. mixed routes, damaged frames, closed channels, channels without a route. The model (model/bridge_model_v2.py) says what must come back."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(HERE); SP = os.path.join(B, "../../../sensorpack")
CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")
sys.path[:0] = [CORE, os.path.join(B, "model"), SP]
import bridge_model_v2 as M, sp_protocols_v1 as P, sp_core_v1 as C, sp_pack_v1 as SPK
IR_USER4 = 0x23; EDGE = [0, 1, -1, 9, 10, -10, 999999, 1000000, 32767, 32768, -32768, -32769, (1 << 23) - 1, -1 << 23]
NAMES = "passed bad_CRC bad_format bad_address cut_short over_24_bits not_as_table out0 not_in_use0 does_not_fit0 out1 not_in_use1 does_not_fit1 out2 not_in_use2 does_not_fit2 no_route lost".split()
def say(s): print(s, flush=True)
class Fail(Exception): pass
class Card(M.Reader):
    def __init__(s):
        import jtagport_v3 as jp
        sc = jp.FastOpenOcdScanner("jtag"); sc.cmd("irscan %s 0x%02x" % (sc.tap, IR_USER4)); s.s = jp.JtagSerial("jtag", timeout=0.05, scanner=sc)
        for _ in range(6): s.s.reset_input_buffer()
        while s.s.read(64): pass
        s.m = M.Bridge(); s.part = b""; s.clear(); s.send(b"V"); s.wait(lambda: len(s.v) == 8)
        if s.v != b"BRIDGE2 ": raise Fail("the card does not answer as this bridge test (%r): is brg2.bit loaded?" % s.v)
        s.zero()
    def send(s, b): s.s.write(bytes(b)); s.s.flush()
    def poll(s):
        d = s.part + s.s.read(2) + s.s.read(s.s.in_waiting); s.part = d[len(d) & ~1:]
        for k, x in zip(d[0::2], d[1::2]): s.pair(k, x)
    def wait(s, f, t=5.0):
        t0 = time.time()
        while not f() and time.time() - t0 < t: s.poll()
        return f()
    def done(s, cmd):
        n = len(s.dots); s.send(cmd)
        if not s.wait(lambda: len(s.dots) > n): raise Fail("no answer to %r" % cmd[:1])
    def zero(s): s.done(b"Z"); s.clear(); s.m.zero()
    def table(s, side, ch, e): s.done(bytes([84, side, ch, e])); s.m.t[side][ch] = e
    def route(s, ch, k, x): s.done(bytes([82, 4 * ch + k, x])); s.m.r[4 * ch + k] = x
    def burst(s, b):
        assert len(b) <= 64; s.m.burst(b); s.send(bytes([68, len(b)]) + bytes(b)); m = s.m; size = lambda z: len(z.X) + len(z.Q) + sum(map(len, z.L)) + sum(map(len, z.N))
        s.wait(lambda: size(s) >= size(m), 2.0)
    def finish(s, what):
        time.sleep(0.05); s.poll(); s.send(b"S"); s.wait(lambda: len(s.c) == 36); g, w = s.result(), s.m.result(); ok = g == w and not s.odd and not any(s.cur); say("%s: %s" % (what, "right" if ok else "WRONG"))
        if not ok:
            for name, a, b in list(zip(("lines", "refused frames", "refused words", "without a route"), g, w)) + [("counters", dict(zip(NAMES, g[4])), dict(zip(NAMES, w[4])))]:
                if a != b: say("   %s: got %s\n   %s wanted %s" % (name, str(a)[:500], " " * len(name), str(b)[:500]))
        s.zero(); return not ok
def main():
    say("== brg2: Modbus in, copies, Modbus and two NMEA lines out, over JTAG user register 4, %s ==" % time.strftime("%Y-%m-%d %H:%M")); r = random.Random(22); bad = 0; t0 = time.time(); k = None
    try:
        k = Card()
        for ch in range(16):
            for side in range(4): k.table(side, ch, 1)
            for i in range(4): k.route(ch, i, M.route(i, ch) if i < 3 else 0)
        sc = json.load(open(os.path.join(SP, "scenarios", "workshop_v1.json"))); ws = [w for w in C.words_of(SPK.build(sc).run(sc["duration_ms"])) if w >> 25 & 7 == 2][:60]; vals = [(c, v) for c, _, v in map(C.unword, ws)]
        for c, v in vals: k.burst(M.frame(c, 1, v))
        for s in k.L[1][:3]: say("   NMEA line: %s" % s.decode("ascii", "replace").strip())
        same = k.L[0] == [M.frame(c, 1, v) for c, v in vals] and all([P.NMEA([c]).decode(f) for (c, _), f in zip(vals, k.L[p])] == [[x] for x in vals] and len(k.L[p]) == len(vals) for p in (1, 2)); bad += not same
        bad += k.finish("1. %d sensorpack frames, each to three lines, the text read back by sensorpack with the right values: %s" % (len(vals), "yes" if same else "NO"))
        for i, x in enumerate((M.route(1, 3), M.route(2, 3), M.route(2, 12), M.route(0, 7))): k.route(3, i, x)
        k.burst(M.frame(3, 1, -4321)); say("   Modbus unit 4 says -4321. Line 1: %s   line 2: %s   line 0: %s" % (b" ".join(k.L[1]).decode().strip(), " and ".join(x.decode().strip() for x in k.L[2]), b"".join(k.L[0]).hex(" ")))
        n = [len(x) for x in k.L]; bad += n != [1, 1, 2]; bad += k.finish("2. one unit to four places: two lines of text, one of them under two numbers, and Modbus under another address")
        k.route(3, 0, M.route(0, 3)); k.route(3, 1, M.route(1, 3)); k.route(3, 2, M.route(2, 3)); k.route(3, 3, 0)
        for ch in range(16):
            for i in range(0, 14, 7): k.burst(b"".join(M.frame(ch, 1, v) for v in EDGE[i:i + 7]))
        bad += k.finish("3. %d values at the edges, 16 channels, seven frames in a row" % (16 * len(EDGE)))
        for ch in range(16):
            for side in (1, 2, 3): k.table(side, ch, r.choice([1, 1, 3, 5, 0]) if side == 1 else r.choice([1, 1, 1, 0]))
            for i in range(4): k.route(ch, i, 0 if ch == 5 or r.random() < .3 else M.route(r.randrange(3), r.randrange(16)))
        for _ in range(40):
            fs = [M.frame(r.randrange(16), 1, r.choice(EDGE + [r.randrange(-1 << 23, 1 << 23)])) for _ in range(r.randrange(1, 8))]
            if r.random() < .3: g = bytearray(fs[-1]); g[r.randrange(9)] ^= 1 << r.randrange(8); fs[-1] = bytes(g)
            k.burst(b"".join(fs))
        n = (k.m.passed, sum(map(len, k.L)), len(k.X), sum(map(len, k.N)), len(k.Q)); bad += k.finish("4. mixed routes: %d words, %d sent out; %d damaged frames, %d copies to closed channels or too big, %d words without a route, all reported" % n)
    except Fail as e: say("FAIL: %s" % e); bad += 1
    say("BRIDGE 2 CARD TEST %s (%.1f s)" % ("PASS" if not bad else "FAIL", time.time() - t0))
    if k: k.s.close()
    return bad != 0
if __name__ == "__main__": sys.exit(main())
