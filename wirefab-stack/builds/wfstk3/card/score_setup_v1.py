"""score_setup_v1.py (build wfstk3): loads the S-Core's image and its job table, and reads the explorable memory, in a chip of gen_stack_v3. The loading is that of wffsens_card_v4.py, the reading that of xmem6_card_v1.py; both have run on the card."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); X = os.path.normpath(os.path.join(HERE, "../../../..")); W4 = os.path.join(X, "gps-chain/builds/wfsens4")
for p in (os.path.join(W4, "build"), os.path.join(X, "gps-chain/builds/wfsens3/build"), os.path.join(W4, "model"), os.path.join(X, "explorable-memory/builds/xmem6/card"), os.path.join(HERE, "../../wfstk1/card")): sys.path.insert(0, p)
import wfstk_card_v1 as W
WAIT = time.sleep                                                                # the live page's simulated chip puts its own clock here
from wfstk_card_v1 import Fail
import sens_jobs_model_v1 as MD
SHIFT = {1: 2, 2: 3, 3: 1}
def job(j, v, state):
    """the model of a job: signed value and state in, the same out"""
    a, st = MD.peak(v & 0xFFFFFF, state) if j == 0 else MD.ema(v & 0xFFFFFF, state, SHIFT[j]); a &= 0xFFFFFF; return a - ((a >> 23) << 24), st
class Score:
    def __init__(s, sh):
        import jtagport_v3 as jp, host_sc as hs, sdt_host as SH, fused_image_v5 as FI
        s.H = SH; b = s.b = hs.Board.__new__(hs.Board); b.s = jp.JtagSerial("jtag", timeout=2, scanner=W.View(sh, 0x02)); b.flush_input(); s.v = b.version(); s.d = FI.build(); img = s.d["image"]
        b.s.write(SH.c_D(0x100, 0x1000)); [b.s.write(SH.c_w(a, img[a])) for a in sorted(img)]; b.s.flush(); WAIT(0.3)
        for a in [x + i for x in s.d["script"] for i in range(4)] + [x + k for x in s.d["len_a"] for k in (0, 2)]:
            if s.r(a) != img[a]: raise Fail("the S-Core's image does not read back right at %d" % a)
        s.reset()
    def r(s, a): s.b.s.write(s.H.c_r(a)); s.b.s.flush(); return s.H.dec_r(s.b._rd(4))
    def reset(s):
        """every job forgets what came before"""
        [s.b.s.write(s.H.c_w(a + k, 0)) for a in s.d["in_base"] for k in (1, 2)]; s.b.s.flush(); WAIT(0.2)
    def table(s, chip, jobs):
        """jobs: {channel: (job, answer name or None)}"""
        chip.put(b"T\6")
        for c in range(16): j = jobs.get(c); chip.table(c, 3 << 30 if j is None else 1 << 30 | j[0] << 26 | (0 if j[1] is None else 256 | j[1][0] << 4 | j[1][1]))
        for j in range(len(s.d["script"])): [chip.table(16 + 3 * j + i, s.d[q][j]) for i, q in enumerate(("in_base", "len_a", "script"))]
class Memory:
    """the explorable memory's blocks; the PC may only ask while 'T' 7 is set"""
    def __init__(s, sh, rows):
        import jtagport_v3 as jp, xmem6_card_v1 as X6
        s.x = X6; s.s = jp.JtagSerial("jtag", timeout=2, scanner=W.View(sh, 0x03)); r = b""
        for _ in range(4):
            s.s.reset_input_buffer(); r = s.ask(b"V", 11, 1.0, False)
            if r[:7] == b"VXMEMN ": break
        else: raise Fail("the memory does not answer (%r)" % r)
        for n in range(256): g, c = n >> 4, n & 15; s.ok(b"N" + bytes([n, 16 + rows[g, c] if (g, c) in rows else 0]))
        s.rows = rows; s.clear()
    def ask(s, b, n, t=5.0, must=True):
        s.s.timeout = t; s.s.write(b); s.s.flush(); r = s.s.read(n)
        if must and len(r) != n: raise Fail("the memory gives no full answer to %r: %d of %d bytes" % (b[:1], len(r), n))
        return r
    def ok(s, b):
        if s.ask(b, 1) != b".": raise Fail("the memory refuses %r" % b)
    def clear(s): s.ok(b"C"); s.next = 1; s.got = {}; s.last = {}; s.fin = {}; s.blocks = 0
    def status(s): return s.x.Memory.status(s)
    def block(s):
        try: return s.x.Memory.block(s)
        except SystemExit as e: raise Fail(str(e))
    def take(s):
        """reads the blocks that are full; True if there was one"""
        b = s.block()
        if b is None: return False
        n, words = b
        if n != s.next: raise Fail("memory: block %d came where %d was expected" % (n, s.next))
        s.next += 1; s.blocks += 1
        for r, (row, link, cells) in enumerate(s.x.rows_of(words)):
            if link != s.last.get(row, 0): raise Fail("memory: block %d, row %d has a wrong link" % (n, r))
            s.last[row] = n << 4 | r; s.got.setdefault(row, []).extend(cells); s.fin[row] = cells[-1][0]
        return True
    def check(s, want, kept, limit=40):
        """want: {row: values in order, as 24 bits}; only changes are stored. Returns (readings stored, blocks)"""
        q = s.status(); T = q["now"]; t0 = time.time()
        if q["over"] or q["flags"] or q["words"] != kept: raise Fail("memory: %d words kept, %d expected; %d too close, flags %d" % (q["words"], kept, q["over"], q["flags"]))
        while any(s.fin.get(r, -1) < T for r in want):                           # a silent row is filled by itself in about 2 s
            if not s.take():
                if time.time() - t0 > limit: raise Fail("memory: rows %s never came" % sorted(r for r in want if s.fin.get(r, -1) < T))
                time.sleep(0.2)
        if set(s.got) != set(want): raise Fail("memory: rows %s, expected %s" % (sorted(s.got), sorted(want)))
        ch = lambda L: [v for i, v in enumerate(L) if i == 0 or L[i - 1] != v]; n = 0
        for r, L in want.items():
            G = ch([v for _, v in s.got[r]]); t = [t for t, _ in s.got[r]]
            if G != ch(L): raise Fail("memory: row %d has %s, expected %s" % (r, G[:8], ch(L)[:8]))
            if t != sorted(t): raise Fail("memory: row %d has times that go backwards" % r)
            n += len(G)
        if s.status()["lost"]: raise Fail("memory: rows were lost")
        return n, s.blocks
