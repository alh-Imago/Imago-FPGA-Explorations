#!/usr/bin/env python3
"""wfstk2_card_v1.py [SPEC.json] [--n N]: protocol lines in, two or more joined wirefabs, protocol lines out: test on the Kintex card; tests/chip_sim_v2.py runs the same script against the whole chip in simulation.
Run (Alan's machine), with the bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk2/card/wfstk2_card_v1.py
The traffic and the model are those of the interface picker (test_design_v3.py): every message must come out right at its line, or be reported. For a second run load the bitstream again: the first part uses the settings the chip came up with."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "../build"), os.path.join(HERE, "../../wfstk1/card")]
import wfstk_card_v1 as W, gen_stack_v2 as S2, picker_model_v2 as M, test_design_v3 as T3
from wfstk_card_v1 import say, Fail
class Lines:
    """the test player for the lines, on JTAG user register 1"""
    LIMIT = 20                                                                   # seconds it may take to come to rest
    PAUSE = 0.02; VIEW = 0x02                                                    # JTAG user register 1
    def __init__(s, st, sh):
        import jtagport_v3 as jp
        s.st = st; s.s = jp.JtagSerial("jtag", timeout=s.PAUSE, scanner=W.View(sh, s.VIEW)); s.g = M.Reader(st.d); s.part = b""; s.n = 0; s.s.reset_input_buffer()
        while s.s.read(64): pass
        s.g.v = b""; s.send(b"V"); s.wait(lambda: len(s.g.v) >= 8)
        if s.g.v != st.d.mark: raise Fail("the lines of the chip are not those of this specification (mark %s, wanted %s)" % (s.g.v.hex() or "none", st.d.mark.hex()))
    def send(s, b): s.s.write(bytes(b)); s.s.flush()
    def poll(s):
        b = s.part + s.s.read(2) + s.s.read(s.s.in_waiting); s.part = b[len(b) & ~1:]
        for k, x in zip(b[0::2], b[1::2]):
            try: s.g.pair(*s.st.pair(k, x)); s.n += 1
            except KeyError: raise Fail("report %r %d names a buffer and a channel that do not belong together" % (chr(k & 0x5F), x))
    def wait(s, f, t=5.0):
        t0 = time.time()
        while not f() and time.time() - t0 < t: s.poll()
        return f()
    def quiet(s, still):
        t0 = time.time(); good = 0
        while good < 2:
            if time.time() - t0 > s.LIMIT: raise Fail("the chip does not come to rest")
            s.g.rest = None; n = s.n; s.send(b"I")
            if not s.wait(lambda: s.g.rest is not None, 2.0): raise Fail("no answer from the lines")
            good = good + 1 if s.g.rest and s.n == n + 1 else 0; time.sleep(still)
    def script(s, L, still, clock, part=lambda: None):
        for x in L:
            if x == "i": s.quiet(still)
            elif x[0] == "w": time.sleep(int(x.split()[1]) / clock); s.poll()
            else:
                b = [int(y, 16) for y in x.split()[2:]]
                if b[0] == 75:                                                    # a setting: the chip knows names, not the numbers of the test
                    for k, a, v in s.st.setting(b[1], b[2], b[3] | b[4] << 8): s.send([75, k, a, v & 255, v >> 8])
                else: s.send(b)
                s.poll()
            if len(s.g.c) == 3: part(); s.g.clear()
def keep(argv, kind, rc, what):
    """the result goes into the notes of the design (bridges/picker/steps_v1.py)"""
    f = [a for a in argv if a.endswith(".json")]; import steps_v1; steps_v1.note(S2.Stack(json.load(open(f[0] if f else os.path.join(HERE, "../build/wfstk2.json")))), kind, not rc, what)
def main(argv):
    f = [a for a in argv if a.endswith(".json")]; st = S2.Stack(json.load(open(f[0] if f else os.path.join(HERE, "../build/wfstk2.json")))); c, d = st.c, st.d; n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 12; t0 = time.time(); bad = 0; k = None; no = [0]
    say("== %s: lines in, %d joined wirefabs, lines out, %s ==" % (st.name, len(c["stages"]), time.strftime("%Y-%m-%d %H:%M")))
    for l in d.ins + d.outs: say("   line %-3s %d %-10s protocol %-18s link %-10s %d bits a second%s" % (l.side, l.i, l.name, l.p, l.l, l.baud if l.uart else l.rate, "" if l.side == "in" else "   at group %d%s" % (st.group[l.i][0], ", behind the joint" if st.cells[l.i][0][0] else ", a direct out")))
    say("   names (group.channel): " + ", ".join("%d.%d %s" % (g, x, d.outs[st.unit[g, x]].name) for g, x in st.names))
    try:
        k = W.Chip(c); k.setup(); p = Lines(st, k.g.sc.sh); still = 13 * max(l.byte for l in d.ins + d.outs) / d.clock; s = T3.scenario(d, 3, n)
        def part():
            name, m, also = s.parts[no[0]]; g = p.g; w = M.check(g, m) or also(g, m); E = g.E; b = lambda q: sum(bin(y >> 4).count("1") for y in E[q]); no[0] += 1
            say("%2d. %-42s %3d readings, %3d sent, %2d refused in, %2d too big, replaced %d, given up %d, no room %d: %s" % (no[0], name, len(m.R), g.frames(), len(E["X"]), len(E["N"]), b("W"), b("G"), len(E["F"]), "WRONG: " + w[:400] if w else "right"))
            if w: raise Fail("part %d" % no[0])
        p.script(s.L, still, d.clock, part)
        if no[0] != len(s.parts): raise Fail("%d of %d parts" % (no[0], len(s.parts)))
        k.poll()
        if k.rec: raise Fail("a word of a line came out at the PC: %r" % k.rec[:3])
        # words of the PC and messages of the lines at the same time
        r = random.Random(11); free = [(a, x) for a in range(16) for x in range(16) if not any(W.where(c, x << 28 | a << 24) == q for m in st.cells for q in m)]; N = 6 * n
        L = [x << 28 | a << 24 | r.randrange(1 << 24) for a, x in (r.choice(free) for _ in range(N))]; m2 = s.m; q = T3.T.Script(d, 5); q.m = m2; m2.zero()
        k.rec = []; k.put(b"".join(b"D" + w.to_bytes(4, "big") for w in L))
        for _ in range(n):
            for i in range(len(d.ins)): q.burst(i, [q.good(i)])
            q.wait(6000)
        q.quiet(); q.cmd(b"S"); res = []
        p.script(q.L, still, d.clock, lambda: res.append(M.check(p.g, m2))); k.words(N); want = {}; got = {}; [want.setdefault(W.where(c, w), []).append(w) for w in L]; [got.setdefault(x[:2], []).append(x[3]) for x in k.rec if not x[2] & 1]
        if res != [""] or want != got: raise Fail("PC and lines together: %s" % (res if res != [""] else "the words of the PC"))
        a = k.status()
        if a["lost_in"] or a["flags"]: raise Fail("status %r" % a)
        say("%2d. %d words of the PC to %d other outs, and %d readings of the lines, at the same time: right; most waiting at a joint: %d" % (no[0] + 1, N, len(want), len(m2.R), a["peak"]))
    except (Fail, AssertionError) as e: say("FAIL: %s %r" % (e, k and k.st)); bad = 1
    say("LINES AND JOINED WIREFABS %s %s (%.1f s)" % (st.name, "FAIL" if bad else "PASS", time.time() - t0)); k and k.sc.close(); return bad
if __name__ == "__main__": rc = main(sys.argv[1:]); keep(sys.argv[1:], "card", rc, "card test " + ("failed" if rc else "right")); sys.exit(rc)
