#!/usr/bin/env python3
"""wfstk3_card_v1.py [SPEC.json] [--n N]: protocol lines, two joined wirefabs, the S-Core and the explorable memory in one chip: test on the Kintex card; tests/chip_sim_v3.py runs the same script against the whole chip in simulation.
Run (Alan's machine), with the bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk3/card/wfstk3_card_v1.py
Some readings go to the S-Core, whose answer goes on to a line under its own name; the model knows the jobs, so the message at the line must hold the ANSWER. At the end every row of the memory is compared with the words that were delivered. For a second run load the bitstream again."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "../build"), os.path.join(HERE, "../../wfstk2/card"), os.path.join(HERE, "../../wfstk1/card")]
import gen_stack_v3 as S3, wfstk2_card_v1 as L2, wfstk_card_v1 as W, score_setup_v1 as SS, picker_model_v2 as M, test_design_v3 as T3
from wfstk_card_v1 import say, Fail
class Lines(L2.Lines):
    """the player for the lines is on register 3 in this chip"""
    VIEW = 0x22
Plain = M.Model
class Model(Plain):
    """the picker's model with the S-Core on the way of some channels"""
    def __init__(s, st): s.stk = st; s.state = {}; Plain.__init__(s, st.d)
    def burst(s, i, b):
        n = len(s.R); Plain.burst(s, i, b)
        for k in range(n, len(s.R)):
            ch, v, q, o = s.R[k]; j = s.stk.job(ch); name = s.stk.names[ch]
            if j is not None: s.kept.append((s.stk.inname[name], v)); v, s.state[j] = SS.job(j, v, s.state.get(j, (0, 0))); s.R[k] = ch, v, q, o
            s.kept.append((name, v))
def main(argv):
    f = [a for a in argv if a.endswith(".json")]; st = S3.Stack(json.load(open(f[0] if f else os.path.join(HERE, "../build/wfstk3.json")))); c, d = st.c, st.d; n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 12; t0 = time.time(); bad = 0; k = None; no = [0]; N = len(c["stages"])
    say("== %s: lines, %d joined wirefabs, S-Core, explorable memory, %s ==" % (st.name, N, time.strftime("%Y-%m-%d %H:%M")))
    for ch, (j, a) in sorted(st.jobs.items()): say("   S-Core: %d.%d -> %-18s -> %s" % (st.sgroup, ch, S3.JOBS[j], "%d.%d" % a if a else "the PC"))
    try:
        k = W.Chip(c); sh = k.g.sc.sh; score = SS.Score(sh); k.setup(); score.table(k, st.jobs); k.put(b"T\7"); mem = SS.Memory(sh, st.rows); say("   S-Core: version %d, %d slices, image and job table read back right; memory: %d names in %d rows" % (score.v["version"], score.v["S"], len(st.rows), len(set(st.rows.values()))))
        k.on = (1 << N + 1) - 1; k.put(b"E" + bytes([k.on])); p = Lines(st, sh); still = 13 * max(l.byte for l in d.ins + d.outs) / d.clock
        # the traffic of the picker, with a model that knows the S-Core
        kept = []; mod = Model.__new__(Model); mod.kept = kept; mod.__init__(st); plain = M.Model; first = [mod]; M.Model = lambda design: first.pop() if first else plain(design)      # the script's own model; the copies that it keeps for each part are plain ones
        try: s = T3.scenario(d, 3, n)
        finally: M.Model = plain
        def part():
            name, m, also = s.parts[no[0]]; g = p.g; w = M.check(g, m) or also(g, m); E = g.E; b = lambda q: sum(bin(y >> 4).count("1") for y in E[q]); no[0] += 1; js = sum(st.job(x[0]) is not None for x in m.R)
            say("%2d. %-42s %3d readings (%2d by the S-Core), %3d sent, %2d refused in, replaced %d, given up %d, no room %d: %s" % (no[0], name, len(m.R), js, g.frames(), len(E["X"]), b("W"), b("G"), len(E["F"]), "WRONG: " + w[:400] if w else "right"))
            if w: raise Fail("part %d" % no[0])
            while mem.take(): pass
        p.script(s.L, still, d.clock, part)
        if no[0] != len(s.parts): raise Fail("%d of %d parts" % (no[0], len(s.parts)))
        k.poll()
        if k.rec: raise Fail("a word of a line came out at the PC: %r" % k.rec[:3])
        # words of the PC: to the S-Core without a name for the answer, to a channel without a job, to free outs; and many at once, while the lines go on
        sg = st.sgroup; own = [x for x, (j, a) in st.jobs.items() if a is None]; r = random.Random(12); word = lambda g, x, v: x << 28 | g << 24 | v & 0xFFFFFF
        if sg is not None and own:
            x = own[0]; j = st.jobs[x][0]; V = [r.randrange(-5000, 5000) for _ in range(10)]; none = next(q for q in range(16) if q not in st.jobs); k.rec = []; want = []
            for v in V: a, mod.state[j] = SS.job(j, v, mod.state.get(j, (0, 0))); want.append(word(sg, x, a)); kept.append(((sg, x), v))
            k.put(b"".join(b"D" + word(sg, x, v).to_bytes(4, "big") for v in V) + b"D" + word(sg, none, 77).to_bytes(4, "big")); k.LONG *= 4; k.words(11); k.LONG /= 4
            got = [q[3] for q in k.rec if q[0] == N and not q[2] & 1]; err = [q[:4] for q in k.rec if q[2] & 1]
            if got != want or err != [(N, 15, 1, word(sg, none, 77))]: raise Fail("S-Core and PC: %s, wanted %s; %s" % ([hex(y) for y in got], [hex(y) for y in want], err))
            say("%2d. 10 words of the PC through '%s': answers right, and a word for a channel without a job comes back marked" % (no[0] + 1, S3.JOBS[j])); no[0] += 1
        free = [(a, x) for a in range(16) for x in range(16) if a != sg and not any(W.where(c, x << 28 | a << 24) == q for m in st.cells for q in m)]; T = 5 * n; L = [word(a, x, r.randrange(1 << 24)) for a, x in (r.choice(free) for _ in range(T))]; q = T3.T.Script.__new__(T3.T.Script); M.Model = lambda design: mod
        try: q.__init__(d, 5)
        finally: M.Model = plain
        mod.zero(); k.rec = []; k.put(b"".join(b"D" + w.to_bytes(4, "big") for w in L)); [kept.append(((w >> 24 & 15, w >> 28), w & 0xFFFFFF)) for w in L]; su = [(l.i, u) for l, u, x in d.units if st.job(x) is not None]; most = 0
        for _ in range(n):
            for i in range(len(d.ins)): q.burst(i, [q.good(i)])
            for i, u in su[:2]: q.burst(i, [q.m.good(i, u, r.randrange(-999, 999)) for _ in range(3)])
            q.wait(9000)
        q.quiet(); q.cmd(b"S"); res = []; p.script(q.L, still, d.clock, lambda: res.append(M.check(p.g, mod))); k.words(T); want = {}; got = {}; [want.setdefault(W.where(c, w), []).append(w) for w in L]; [got.setdefault(x[:2], []).append(x[3]) for x in k.rec if not x[2] & 1]
        if res != [""] or want != got: raise Fail("everything together: %s" % (res if res != [""] else "the words of the PC"))
        a = k.status()
        if a["lost_in"] or a["flags"]: raise Fail("status %r" % a)
        say("%2d. everything together: %d words of the PC, %d readings of the lines, %d of them by the S-Core: right" % (no[0] + 1, T, len(mod.R), sum(st.job(x[0]) is not None for x in mod.R)))
        no[0] += 1
        if sg is not None and own:                                                # a flood: more words for the S-Core than all queues hold, with readings of the lines among them whose answers must go back in at the entrance
            # 120: both queues must still be full of them when the readings of the lines, which come in the middle, have their answers
            x = own[0]; j = st.jobs[x][0]; V = [r.randrange(-5000, 5000) for _ in range(120)]; mod.zero(); k.rec = []; want = []; q = T3.T.Script.__new__(T3.T.Script); M.Model = lambda design: mod
            try: q.__init__(d, 6)
            finally: M.Model = plain
            for v in V: a, mod.state[j] = SS.job(j, v, mod.state.get(j, (0, 0))); want.append(word(sg, x, a)); kept.append(((sg, x), v))
            k.put(b"".join(b"D" + word(sg, x, v).to_bytes(4, "big") for v in V)); [q.burst(i, [q.m.good(i, u, r.randrange(-999, 999))]) for i, u in su]
            q.quiet(); q.cmd(b"S"); res = []; p.script(q.L, still, d.clock, lambda: res.append(M.check(p.g, mod))); a = k.status(); got = [y[3] for y in k.rec if y[0] == N and not y[2] & 1]
            if len(got) < 120 and got == want[:len(got)]: time.sleep(0.2); k.status(); more = sum(y[0] == N and not y[2] & 1 for y in k.rec); raise Fail("the flood: at rest was reported with %d of 120 answers out%s" % (len(got), "" if more == 120 else "; the others did not come"))
            if res != [""] or got != want: raise Fail("the flood: %s; %d answers to the PC, %d wanted" % (res if res != [""] else "answers to the PC differ", len(got), len(want)))
            no[0] += 1
            if a["lost_in"] or a["flags"] or a["peak"] < 13: raise Fail("after the flood: status %r (the queue at the entrance must have been full)" % a)
            say("%2d. a flood of 120 words for the S-Core, %d readings of the lines among them: every queue full, nothing lost, no standstill" % (no[0], len(mod.R)))
        want = {}; [want.setdefault(st.rows[nm], []).append(v & 0xFFFFFF) for nm, v in kept if nm in st.rows]; cnt, bl = mem.check(want, sum(map(len, want.values()))); say("%2d. the memory: %d words kept in %d rows, %d changes, %d blocks read: every value and order right" % (no[0] + 1, sum(map(len, want.values())), len(want), cnt, bl))
    except (Fail, AssertionError) as e: say("FAIL: %s %r" % (e, k and k.st)); bad = 1
    say("LINES, WIREFABS, S-CORE, MEMORY %s %s (%.1f s)" % (st.name, "FAIL" if bad else "PASS", time.time() - t0)); k and k.sc.close(); return bad
def keep(argv, kind, rc, what): f = [a for a in argv if a.endswith(".json")]; import steps_v1; steps_v1.note(S3.Stack(json.load(open(f[0] if f else os.path.join(HERE, "../build/wfstk3.json")))), kind, not rc, what)
if __name__ == "__main__": rc = main(sys.argv[1:]); keep(sys.argv[1:], "card", rc, "card test " + ("failed" if rc else "right")); sys.exit(rc)
