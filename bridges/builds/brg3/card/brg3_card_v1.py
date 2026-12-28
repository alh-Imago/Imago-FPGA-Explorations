#!/usr/bin/env python3
"""brg3_card_v1.py (bridges, build brg3): Modbus in -> 32-bit word -> the buffer that keeps a reading once for all its outs -> two CAN buses (frames as bytes), on the Kintex card over JTAG user register 4.
Run (Alan's machine), with the brg3 bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg3/card/brg3_card_v1.py
Steps: 1. sensorpack's workshop frames out as CAN, the same bytes sensorpack makes; 2. one Modbus unit to four CAN units on two buses; 3. how many slots a burst needs; 4. slow buses, only the newest
reading counts; 5. one bus stopped: the other goes on. Every reading must be sent or reported, for each of its outs (model/bridge_model_v3.py)."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(HERE); SP = os.path.join(B, "../../../sensorpack")
CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")
sys.path[:0] = [CORE, os.path.join(B, "model"), SP]
import bridge_model_v3 as M, sp_protocols_v1 as P, sp_core_v1 as C, sp_pack_v1 as SPK
IR_USER4 = 0x23; EDGE = [0, 1, -1, 127, -128, 32767, 32768, -32769, (1 << 23) - 1, -1 << 23]
def say(s): print(s, flush=True)
class Fail(Exception): pass
class Card(M.Reader):
    def __init__(s):
        import jtagport_v3 as jp
        sc = jp.FastOpenOcdScanner("jtag"); sc.cmd("irscan %s 0x%02x" % (sc.tap, IR_USER4)); s.s = jp.JtagSerial("jtag", timeout=0.05, scanner=sc)
        for _ in range(6): s.s.reset_input_buffer()
        while s.s.read(64): pass
        s.m = M.Bridge(); s.part = b""; s.clear(); s.send(b"V"); s.wait(lambda: len(s.v) == 8)
        if s.v != b"BRIDGE3 ": raise Fail("the card does not answer as this bridge test (%r): is brg3.bit loaded?" % s.v)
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
    def two(s, k, v): s.done(bytes([ord(k), v & 255, v >> 8]))
    def table(s, ch, e): s.done(bytes([84, ch, e])); s.m.tin[ch] = e
    def out(s, ch, k, x): s.done(bytes([82, 4 * ch + k, x & 255, x >> 8])); s.m.r[4 * ch + k] = x
    def newest(s, m): s.two("M", m); s.m.newest = m
    def burst(s, fs, wait=True):
        b = b"".join(fs); s.m.burst(b); s.send(bytes([68, len(b)]) + b)
        if wait: s.settle()
    def settle(s, t=3.0): s.wait(lambda: s.accounted(s.m) >= s.m.due() and len(s.X) >= len(s.m.X) and len(s.E["Q"]) >= len(s.m.noroute), t)
    def finish(s, what, also=lambda k: ""):
        time.sleep(0.05); s.poll(); s.send(b"S"); s.wait(lambda: len(s.c) == 30); w = M.check(s, s.m) or also(s); say("%s: %s" % (what, "WRONG: " + w[:600] if w else "right")); s.zero(); return bool(w)
def main():
    say("== brg3: Modbus in, buffer, two CAN buses out, over JTAG user register 4, %s ==" % time.strftime("%Y-%m-%d %H:%M")); r = random.Random(23); bad = 0; t0 = time.time(); k = None
    none = lambda k: "something was not sent" if k.E["W"] or k.E["G"] or k.E["F"] else ""; val = lambda: r.choice(EDGE + [r.randrange(-1 << 23, 1 << 23)] * 5)
    def outs(ch, xs):
        for e in range(4): k.out(ch, e, xs[e] if e < len(xs) else 0)
    try:
        k = Card(); k.two("P", 1000); k.two("O", 39000); k.newest(0); k.done(b"L\x08"); k.done(b"H\x00")
        for ch in range(16): k.table(ch, 1); outs(ch, [M.out(0, 0x100 + ch)])
        sc = json.load(open(os.path.join(SP, "scenarios", "workshop_v1.json"))); ws = [w for w in C.words_of(SPK.build(sc).run(sc["duration_ms"])) if w >> 25 & 7 == 2][:60]; vals = [(c, v) for c, _, v in map(C.unword, ws)]
        for c, v in vals: k.burst([M.frame(c, 1, v)])
        def same(k): return none(k) or ("" if k.L[0] == [P.CAN([c]).encode([(c, v)], q, 0) for c, q, v, _ in k.m.R] and [P.CAN([c]).decode(f) for (c, _), f in zip(vals, k.L[0])] == [[x] for x in vals] else "not what sensorpack sends or reads")
        bad += k.finish("1. %d sensorpack frames, Modbus in, CAN out: the bytes sensorpack makes, read back with the right values" % len(vals), same)
        outs(3, [M.out(0, 0x120), M.out(0, 0x121), M.out(1, 0x455), M.out(1, 0x7FF)]); k.burst([M.frame(3, 1, -4321)])
        for b in (0, 1):
            for f in k.L[b]: say("   bus %d: identifier %03X, value %d, number %d   (%s)" % (b, f[0] << 8 | f[1], int.from_bytes(f[3:7], "big", signed=True), f[7] << 8 | f[8], f.hex(" ")))
        bad += k.finish("2. Modbus unit 4 says -4321: to two units on each of two buses", none)
        k.two("O", 65535)
        for kbit, pace in ((500, 1000), (125, 4000)):
            k.two("P", pace); line = []
            for n in (1, 2, 3, 4):
                for ch in range(16): outs(ch, [M.out(0, 16 * ch + e) for e in range(n)])
                k.zero(); k.burst([M.frame(j, 1, j * 1000 - 3000) for j in range(7)]); k.send(b"S"); k.wait(lambda: len(k.c) == 30); c = dict(zip(M.NAMES, k.counters())); w = M.check(k, k.m); bad += bool(w); line.append("%d outs: %s%s" % (n, "over 8" if c["buffer_full"] else c["peak"], " WRONG " + w if w else "")); k.zero()
            say("3. slots needed by seven readings in a row, all outs on one bus at %d kbit/s: %s" % (kbit, ", ".join(line)))
        k.newest(0xFFFF); k.two("P", 9000)
        for ch in range(16): outs(ch, [M.out(0, 0x200 + ch), M.out(1, 0x300 + ch)])
        k.zero()
        for _ in range(8): k.burst([M.frame(r.choice([4, 5, 6]), 1, val()) for _ in range(7)], False); k.wait(lambda: False, 0.012)
        k.settle()
        def last(k):
            l = {c: (q, v) for c, q, v, o in k.m.R}; miss = [c for c, (q, v) in l.items() for b, i in ((0, 0x200), (1, 0x300)) if M.can_frame(i + c, v, q) not in k.L[b]]
            return "the newest reading did not arrive for channels %s" % miss if miss else "" if k.E["W"] else "nothing was replaced, so nothing was tested"
        n = len(k.m.R); bad += k.finish("4. slow buses, only the newest counts: %d readings, %d frames sent, older ones replaced and reported, the last of each channel arrived" % (n, sum(map(len, k.L))), last)
        k.newest(0); k.two("P", 1000); k.two("O", 4000); k.done(b"H\x02"); k.zero()                      # give up after 20 ms
        for _ in range(8): k.burst([M.frame(r.randrange(16), 1, val()) for _ in range(5)], False); k.wait(lambda: False, 0.03)
        k.wait(lambda: False, 0.05); k.done(b"H\x00"); k.settle(); n = len(k.m.R)
        bad += k.finish("5. bus 1 stopped: bus 0 sent %d of %d, bus 1 gave up %d and reported them" % (len(k.L[0]), n, sum(bin(x >> 4).count("1") for x in k.E["G"])), lambda k: "" if len(k.L[0]) == n and k.E["G"] and not k.E["F"] else "bus 0 was held up, or nothing was given up")
        for _ in range(4): k.burst([M.frame(r.randrange(16), 1, val()) for _ in range(5)])
        bad += k.finish("   bus 1 running again: all sent on both", none)
    except Fail as e: say("FAIL: %s" % e); bad += 1
    say("BRIDGE 3 CARD TEST %s (%.1f s)" % ("PASS" if not bad else "FAIL", time.time() - t0))
    if k: k.s.close()
    return bad != 0
if __name__ == "__main__": sys.exit(main())
