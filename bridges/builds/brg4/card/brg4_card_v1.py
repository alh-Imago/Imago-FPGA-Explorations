#!/usr/bin/env python3
"""brg4_card_v1.py (bridges, build brg4): Modbus, CAN and NMEA in at the same time -> merged -> one buffered serial line of NMEA text out, on the Kintex card over JTAG user register 4.
Run (Alan's machine), with the brg4 bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg4/card/brg4_card_v1.py
Steps: 1. a unit 1 on each of the three lines, told apart by the map; 2. sensorpack's workshop, its three protocols on their three lines together, the text read back by sensorpack; 3. slots needed when several
lines speak at once; 4. damaged frames on every line; 5. too much for the line, only the newest counts; 6. the line out stopped for a while. The model (model/bridge_model_v4.py) says what must come back."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(HERE); SP = os.path.join(B, "../../../sensorpack")
CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")
sys.path[:0] = [CORE, os.path.join(B, "model"), SP]
import bridge_model_v4 as M, sp_protocols_v1 as P, sp_core_v1 as C, sp_pack_v1 as SPK
IR_USER4 = 0x23; EDGE = [0, 1, -1, 9, 10, -10, 999999, 1000000, (1 << 23) - 1, -1 << 23]
def say(s): print(s, flush=True)
class Fail(Exception): pass
class Card(M.Reader):
    def __init__(s):
        import jtagport_v3 as jp
        sc = jp.FastOpenOcdScanner("jtag"); sc.cmd("irscan %s 0x%02x" % (sc.tap, IR_USER4)); s.s = jp.JtagSerial("jtag", timeout=0.05, scanner=sc)
        for _ in range(6): s.s.reset_input_buffer()
        while s.s.read(64): pass
        s.m = M.Bridge(); s.part = b""; s.clear(); s.send(b"V"); s.wait(lambda: len(s.v) == 8)
        if s.v != b"BRIDGE4 ": raise Fail("the card does not answer as this bridge test (%r): is brg4.bit loaded?" % s.v)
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
    def table(s, line, n, e):
        s.done(bytes([84, line << 4 | n, e & 255, e >> 8])); s.m.t[line][n] = e
        if line == M.CAN: s.m.last.pop(n, None)
    def map(s, line, n, ch): e = 0 if ch is None else 16 | ch; s.done(bytes([67, line << 4 | n, e])); s.m.map[line << 4 | n] = e
    def out(s, ch, k, x): s.done(bytes([82, 4 * ch + k, x & 255, x >> 8])); s.m.r[4 * ch + k] = x
    def newest(s, m): s.two("M", m); s.m.newest = m
    def burst(s, line, fs): b = b"".join(fs); assert len(b) <= 64; s.m.burst(line, b); s.send(bytes([68, line, len(b)]) + b)
    def settle(s, t=3.0): s.wait(lambda: s.accounted(s.m) >= s.m.due() and s.refusals() >= s.m.refusals(), t)
    def finish(s, what, also=lambda k: ""):
        s.settle(); time.sleep(0.05); s.poll(); s.send(b"S"); s.wait(lambda: len(s.c) == 30); w = M.check(s, s.m) or also(s); say("%s: %s" % (what, "WRONG: " + w[:600] if w else "right")); s.zero(); return bool(w)
def main():
    say("== brg4: Modbus, CAN and NMEA in, merged, one serial line of text out, over JTAG user register 4, %s ==" % time.strftime("%Y-%m-%d %H:%M")); r = random.Random(24); bad = 0; t0 = time.time(); k = None; seq = {}
    none = lambda k: "something was not sent" if k.E["W"] or k.E["G"] or k.E["F"] else ""; val = lambda: r.choice(EDGE + [r.randrange(-1 << 23, 1 << 23)] * 6); L = ("Modbus", "CAN", "NMEA")
    def fr(line, n, v):
        if line == M.MODBUS: return M.frame(n, 1, v)
        if line == M.NMEA: return M.sentence(n, v)
        seq[n] = seq.get(n, 99) + 1; return M.can_frame(k.m.t[1][n] & 2047, v, seq[n])
    def lay(chan):
        """tables, map and out list; chan(line, own number) -> channel or None"""
        for n in range(16):
            k.table(0, n, 1); k.table(1, n, 1 << 11 | 0x100 + n)
            for line in range(3): k.map(line, n, chan(line, n))
            for e in range(4): k.out(n, e, M.out(n) if e == 0 else 0)
    try:
        k = Card(); k.two("O", 39000); k.newest(0); k.done(b"L\x08"); k.done(b"H\x00"); lay(lambda line, n: 5 * line + n if n < 5 else None)
        for line, v in ((0, 1111), (1, -2222), (2, 3333)): k.burst(line, [fr(line, 1, v)])
        k.settle()
        for l in k.lines(): c = int(l.split(b",")[1]); say("   from the line out: %-24s (channel %d = %s number 1)" % (l.decode().strip(), c, L[c // 5]))
        bad += k.finish("1. three lines, each with a number 1, all at once", none)
        sc = json.load(open(os.path.join(SP, "scenarios", "workshop_v1.json"))); ws = [C.unword(w) for w in C.words_of(SPK.build(sc).run(sc["duration_ms"]))]; line_of = {2: 0, 1: 1, 3: 2}; ws = [(c, line_of[p], v) for c, p, v in ws if p in line_of]
        home = {}; [home.setdefault(c, line) for c, line, _ in ws]; lay(lambda line, n: n if home.get(n) == line else None); seq.clear(); ws = ws[:150]
        for i in range(0, len(ws), 3): [k.burst(line, [fr(line, c, v)]) for c, line, v in ws[i:i + 3]]; k.settle()
        def same(k):
            for c in home:
                got = [P.NMEA([c]).decode(l + b"\n") for l in k.lines() if l.split(b",")[1] == b"%d" % c]
                if got != [[(c, v)] for x, _, v in ws if x == c]: return "sensorpack reads channel %d differently" % c
            return none(k)
        n = [sum(l == i for _, l, _ in ws) for i in range(3)]; bad += k.finish("2. sensorpack workshop, %d Modbus, %d CAN and %d NMEA readings, read back from the one line by sensorpack" % tuple(n), same)
        lay(lambda line, n: 5 * line + n if n < 5 else None); seq.clear(); k.two("O", 65535); k.zero(); out = []
        for name, lines in (("Modbus", [0]), ("Modbus and NMEA", [0, 2]), ("all three", [0, 1, 2])):
            o = []
            for q in (1, 2, 3):
                [k.burst(l, [fr(l, j, 100000 + j) for j in range(q)]) for l in lines]; k.settle(); k.send(b"S"); k.wait(lambda: len(k.c) == 30); w = M.check(k, k.m); bad += bool(w); o.append(str(k.counters()[13]) + (" WRONG " + w if w else "")); k.zero()
            out.append("%s %s" % (name, ", ".join(o)))
        say("3. slots needed by 1, 2 and 3 readings in a row on each line: %s" % "; ".join(out)); k.two("O", 39000)
        for i in range(90):
            line = i % 3; g = bytearray(fr(line, r.randrange(5), val())); x = r.randrange(6)
            if x < 3: g[r.randrange(len(g))] ^= 1 << r.randrange(7)
            elif x == 3: g = g[:r.randrange(1, len(g))]
            elif x == 4: g = bytearray(fr(line, 9, 5))                       # a number without a channel
            k.burst(line, [bytes(g)]); k.settle()
        m = k.m; bad += k.finish("4. 90 frames, many damaged: %d good, %d refused, %d jumps in CAN numbers, %d without a channel" % (sum(m.ok), sum(map(len, m.X)), len(m.J), sum(map(len, m.U))), none)
        k.newest(0xFFFF)
        for i in range(10): [k.burst(line, [fr(line, r.randrange(2), val()) for _ in range(3)]) for line in range(3)]; k.wait(lambda: False, 0.008)
        k.settle()
        def last(k):
            l = {c: v for c, v, o in k.m.R}; miss = [c for c, v in l.items() if [x for x in k.lines() if x.split(b",")[1] == b"%d" % c][-1:] != [M.sentence(c, v)[:-1]]]
            return "the newest reading did not arrive for channels %s" % miss if miss else "" if k.E["W"] else "nothing was replaced, so nothing was tested"
        bad += k.finish("5. more than the line can carry, only the newest counts: %d readings, %d sent, the others replaced and reported, the last of each channel arrived" % (len(k.m.R), len(k.lines())), last)
        k.newest(0); k.two("O", 4000); k.done(b"H\x01")
        for i in range(5): [k.burst(line, [fr(line, r.randrange(5), val())]) for line in range(3)]; k.wait(lambda: False, 0.03)
        k.wait(lambda: False, 0.05); k.done(b"H\x00"); k.settle(); g = sum(bin(x >> 4).count("1") for x in k.E["G"])
        bad += k.finish("6. line out stopped: %d given up and reported" % g, lambda k: "" if k.E["G"] else "nothing was given up")
        for i in range(5): [k.burst(line, [fr(line, r.randrange(5), val())]) for line in range(3)]; k.settle()
        bad += k.finish("   running again: all sent", none)
    except Fail as e: say("FAIL: %s" % e); bad += 1
    say("BRIDGE 4 CARD TEST %s (%.1f s)" % ("PASS" if not bad else "FAIL", time.time() - t0))
    if k: k.s.close()
    return bad != 0
if __name__ == "__main__": sys.exit(main())
