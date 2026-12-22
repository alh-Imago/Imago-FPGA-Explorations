#!/usr/bin/env python3
"""wffused_card_v22.py (step 6 and 7, build wfgps6): wffused_card_v21.py (left as it ran, #2218) for the build with sink-defined rules and rotating groups: every fix is keyed by its REAL detector class (front end wf_hexn_gps_v4, KEYALL 0, MB 1): class 0 (plausible) goes to the S-Core (answer at sink 127), suspect fixes to cells 100/101 in turn, garbage to 102/103, none to 104/105. The host writes only the ID of each sink (page 1 table words). Checks every fix against the model: S-Core answers equal the model (the filter sees ONLY the class-0 fixes), every other word intact at the sink its class and rotation name. Was wffused_card_v21.py (ledger #2215): THE GPS CHAIN on the card (build wfgps = tang/gen_grid_v53.py with the options of wfgps_sim_v1.py + wfk7_fused_top_v10: GPS front end wf_hexn_gps_v2 KEYALL 1 in front of the Hex-N bank, every fix routed to the S-Core, which runs programs/gps_filter_v2.s from the image of fused_image_v4.py).
One run: N fixes of a synthetic track (random smooth path, 1 fix per second, 2 m noise, offsets in units of 1e-5 degree from the first fix) with bit flips in the 28 payload bits at 2 % (first fifth), 10 % (next fifth), 20 % (rest) and two outages of 10 fixes. The grid loop sends each fix through the front end and the S-Core and records the answer word {q, north14, east14}; this script compares every answer with the Python model (front end copy + filter step of gps_chain_model_v8 + answer packing) and reports the error against the TRUE track, and the largest jump between consecutive answers against the raw fixes.
Honest scope: synthetic data made here; the model and the hardware are my own work from one description.  --selftest runs the script against a model card.  --n N fixes (default 120, max 256).
Was wffused_card_v20.py (left as it ran, #2214): the same test without time codes; v21 has the TIME CODES: three gaps in the track (128 s, 12 s, 48 s: the object keeps moving, the fixes in between are not sent) and the type nibble of each fix word carries the gap code; the front end and the S-Core job are the v3 ones (probation after a gap)."""
import os, sys, time, random, math, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(HERE, '..', '..')
sys.path.insert(0, HERE); sys.path.insert(0, S)
import gps_chain_model_v8 as GM, gps_chain_model_v9 as G9
IR_USER1, IR_USER2 = 0x02, 0x03
IN = 113
SRC, SRC2, DIN, DOUT, ANS, OUTC = 0, 2, 10, 9, 127, 16
M32 = 0xFFFFFFFF
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
class View:
    def __init__(self, sc, ir): self.sc, self.ir, self.on = sc, ir, False
    def scan(self, width, value):
        if not self.on: self.sc.cmd('irscan %s 0x%02x' % (self.sc.tap, self.ir)); self.on = True
        return self.sc.scan(width, value)
    def close(self): pass
class PortLike:
    def __init__(self, js): self.s = js
    def write(self, b): self.s.write(b); self.s.flush()
    def read(self, n, timeout=1.0): self.s.timeout = timeout; return self.s.read(n)
def answer(S_):
    cl = lambda v: max(-8192, min(8191, v)); nn = cl((S_[0] + 8) >> 4); ee = cl((S_[1] + 8) >> 4); g = S_[8]; gq = 0 if g == 0 else 1 if g < 3 else 2 if g < 6 else 3
    return (((gq | (4 if S_[7] else 0) | (8 if S_[9] else 0)) << 28) | ((nn & 0x3FFF) << 14) | (ee & 0x3FFF)) & M32
TYPE = {1: 0, 2: 2, 3: 3, 4: 4, 6: 5, 8: 6, 12: 7, 16: 8, 24: 9, 32: 10, 48: 11, 64: 12, 96: 13, 128: 14}
def make_data(n, seed=2211):
    """n fixes with gaps of 128 s / 12 s / 48 s after fixes n//4, n//2, 3n//4 (the track runs on, the in-between samples are dropped)"""
    rnd = random.Random(seed); gaps = {n // 4: 128, n // 2: 12, 3 * n // 4: 48}; need = n + sum(g - 1 for g in gaps.values())
    full = GM.make_track(need + 5, rnd); idx = []; dts = []; i = 0
    for k in range(n):
        idx.append(i); dts.append(G9.code_for(gaps.get(k, 1))); i += gaps.get(k + 1, 1)
    tr = [full[j] for j in idx]
    fx = [(int(round((y + rnd.gauss(0, 2)) / 1.113)), int(round((x + rnd.gauss(0, 2)) / 0.670))) for x, y in tr]
    f0 = fx[0]; fx = [(a - f0[0], b - f0[1]) for a, b in fx]
    bad = set()
    for k in range(1, n):
        p = 0.02 if k < n // 5 else 0.10 if k < 2 * n // 5 else 0.20
        if rnd.random() < p: bad.add(k)
    for s0 in (n // 3 + 5, 2 * n // 3 + 5): bad |= set(range(s0, s0 + 10))
    raw = [GM.corrupt_bit(a, b, rnd) if k in bad else (a, b) for k, (a, b) in enumerate(fx)]
    return tr, f0, fx, raw, bad, dts
def to_m(n_, e_): return (e_ * 0.670, n_ * 1.113)
SLOTS = {0: [IN], 1: [100, 101], 2: [102, 103], 15: [104, 105]}; SLOTNO = {0: 0, 1: 4, 2: 8, 15: 12}      # class -> its group of sinks; first key slot of the class
ALLK = [x for v in SLOTS.values() for x in v]
def raw_fix(fe, n, e, dt):
    """FE9.fix (gps_chain_model_v9.py) with the RAW detector class returned as well: (raw, reported class, gap)"""
    gap = dt >= 6
    if not fe.have: fe.have = True; fe.ref = (n, e); fe.rs = 0; fe.prob = 0; return 0, 0, False
    rn, re_ = fe.ref; steps = min(127, fe.rs + dt); dn, de = n - rn, e - re_
    cl = lambda v: max(-32767, min(32767, v)); nm = cl((dn * 1139) >> 10); em = cl((de * 686) >> 10); d2 = nm * nm + em * em
    sq = lambda t: (t * steps) ** 2; le150 = d2 <= sq(150)
    w = [d2 <= sq(t) for t in GM.E0] + [d2 >= sq(t) and le150 for t in GM.E1] + [d2 > sq(t) for t in GM.E2]
    raw = GM.bank(w)
    if gap: fe.prob = 3; fe.ref = (n, e); fe.rs = 0; return raw, 3, True
    if fe.prob > 0:
        if raw == 0: fe.prob -= 1; fe.ref = (n, e); fe.rs = 0; return raw, (0 if fe.prob == 0 else 3), False
        fe.prob = 3; fe.ref = (n, e); fe.rs = 0; return raw, 3, False
    if raw == 0: fe.ref = (n, e); fe.rs = 0
    else: fe.rs = min(127, fe.rs + dt)
    return raw, raw, False
def route_model(raw, dts):
    """per fix: (raw class, expected sink cell, expected delivered word, reported class, gap). Class 0 goes through the S-Core filter (which sees only those fixes): the word is the answer; the others are delivered unchanged as {gap, 0, class[1:0]} + the 28-bit fix, to the member of the class's group that is next in turn."""
    fe = G9.FE9(); St = GM.new_state(); out = []; mcount = {1: 0, 2: 0, 15: 0}
    for (a, b_), dt in zip(raw, dts):
        r, c, gap = raw_fix(fe, a, b_, dt)
        if r == 0: St = G9.step9(St, a, b_, c, gap)[0]; out.append((r, ANS, answer(St), c, gap))
        else:
            mb = mcount[r] % 2; mcount[r] += 1; nib = (8 if gap else 0) | (c if c in (0, 1, 2) else 3)
            out.append((r, SLOTS[r][mb], (nib << 28) | ((a & 0x3FFF) << 14) | (b_ & 0x3FFF), c, gap))
    return out
def run(card, n, say, selftest=False, reset=None):
    tr, f0, fx, raw, bad, dts = make_data(n)
    rm = route_model(raw, dts); want = [x[2] for x in rm]; cls = [x[3] for x in rm]
    words = [(TYPE[dt] << 28) | ((a & 0x3FFF) << 14) | (b_ & 0x3FFF) for (a, b_), dt in zip(raw, dts)]
    def page(p_):
        r_ = card.ask(b"\x4f" + bytes([p_]), 2, 5.0); assert r_[0:1] == b"\x4f", r_
    card.w(0xC0, 0x1f); card.w(0xC1, 0)
    card.w(0x34, ent(SRC, 2, DIN, 1, 0)); card.w(0x35, ent(DOUT, 2, ANS, 1, 0)); card.w(0x36, ent(OUTC, 2, ANS, 1, 0)); card.w(0x37, ent(DOUT, 6, 0, 1, 0))
    page(1)
    for cl_, cells in SLOTS.items():
        for m, cell in enumerate(cells): card.w(cell, (0x100 | (0x10 + SLOTNO[cl_] + m)) << 16)      # THE RULES: each sink holds the ID of its key slot
    page(0)
    for i in range(3): card.w(0x40 + i, 0)
    if reset: reset()
    def upload(ws):
        data = b''.join(x.to_bytes(4, 'big') for x in ws)
        r = card.ask(b"U" + len(ws).to_bytes(2, 'big') + data, 3, 30.0); return r[0:1] == b"U" and int.from_bytes(r[1:3], 'big') == len(ws)
    def readback(m):
        r = card.ask(b"Y" + m.to_bytes(2, 'big'), 1 + 4 * m, 30.0)
        if r[0:1] != b"Y": return None
        return [int.from_bytes(r[1 + 4 * i:5 + 4 * i], 'big') for i in range(m)]
    def try_ask(cmd, nb, t):
        if hasattr(card, 'p'): card.p.write(cmd); return card.p.read(nb, t)
        return card.ask(cmd, nb, t)
    def wait_rec(limit):
        time.sleep(0.05); t1 = time.time()
        while time.time() - t1 < limit:
            r = try_ask(b"A", 10, 0.3)
            if len(r) == 10 and r[0:1] == b"A" and (r[1] & 0x60): return r
            time.sleep(0.1)
        return None
    if not upload(words): say('upload failed'); return 1
    t1 = time.time(); ra = card.ask(b"h" + n.to_bytes(2, 'big'), 2, 5.0)
    if ra != b"h\x00": say('loop start refused %r' % ra); return 1
    rec = wait_rec(120.0); dt = time.time() - t1
    if rec is None: say('no done report (120 s)'); return 1
    cnt = int.from_bytes(rec[7:9], 'big')
    if (rec[1] & 0x20) or not (rec[1] & 0x40) or cnt != n: say('record done=%d bad=%d count=%d (want done, not bad, %d)  NOT OK' % (bool(rec[1] & 0x40), bool(rec[1] & 0x20), cnt, n)); return 1
    ys = readback(2 * n)
    if ys is None or len(ys) != 2 * n: say('readback failed'); return 1
    bad_n = 0; clk = []; outs = {}; per = {}
    for i in range(n):
        sk = ys[n + i] & 255; via = (ys[n + i] >> 30) & 1; fst = ys[n + i] >> 31; clk.append((ys[n + i] >> 8) & 0xFFFF); r_, wsk, ww, c_, g_ = rm[i]
        ok = ys[i] == ww and sk == wsk and via == (1 if r_ == 0 else 0)
        per[sk] = per.get(sk, 0) + 1
        if not ok:
            bad_n += 1
            if bad_n <= 5: say('fix %d (detector class %s, expect sink %d): got %08x model %08x sink %d via %d  NOT OK' % (i, 'NONE' if r_ == 15 else r_, wsk, ys[i], ww, sk, via))
        if r_ == 0:
            w = ys[i]; nn = (w >> 14) & 0x3FFF; ee = w & 0x3FFF; nn -= 0x4000 if nn & 0x2000 else 0; ee -= 0x4000 if ee & 0x2000 else 0; outs[i] = to_m(nn, ee)
    truth = [to_m((tr[i][1] / 1.113) - f0[0], (tr[i][0] / 0.670) - f0[1]) for i in range(n)]
    errs = [math.hypot(outs[i][0] - truth[i][0], outs[i][1] - truth[i][1]) for i in outs]
    kinds = [x[0] for x in rm]
    say('%d fixes, %d corrupted, gaps of %s s; detector classes plausible/suspect/garbage/none: %d/%d/%d/%d' % (n, len(bad), sorted({d for d in dts if d > 1}), kinds.count(0), kinds.count(1), kinds.count(2), kinds.count(15)))
    say('fixes per sink (S-Core answers at 127): %s; every one checked against the model: %d of %d equal' % (', '.join('%d: %d' % (k, per[k]) for k in sorted(per)), n - bad_n, n))
    say('rotation: suspect %s, garbage %s, none %s fixes at the two members of the group (in turn)' % tuple('%d/%d' % (per.get(c_[0], 0), per.get(c_[1], 0)) for c_ in (SLOTS[1], SLOTS[2], SLOTS[15])))
    say('S-Core answers: %d fixes (the filter sees only these); error of the answer against the true track at those fixes: rms %.1f m, worst %.1f m (the filter is not told about the diverted fixes, so this is NOT the quality of the earlier GPS builds)' % (len(errs), math.sqrt(sum(e * e for e in errs) / len(errs)), max(errs)))
    s_c = [clk[i] for i in range(n) if rm[i][0] == 0]; p_c = [clk[i] for i in range(n) if rm[i][0] != 0]
    say('clocks per fix: through the S-Core min %d max %d; to a plain sink min %d max %d; grid loop %.3f s = %.1f ms per fix (includes polling over the link)' % (min(s_c), max(s_c), min(p_c), max(p_c), dt, 1000 * dt / n))
    say('STEP 6+7 CARD RESULT %s fixes=%d bad=%d' % ('PASS' if not bad_n else 'FAIL', n, bad_n))
    return 1 if bad_n else 0

DT = {v: k for k, v in TYPE.items()}
class ModelCard:
    """selftest card: answers like the real one (model of the whole chain: classes, rotation, S-Core answers)"""
    def __init__(self, n_expect=None): self.ram = {}; self.buf = []; self.n = 0
    def w(self, a, v): self.ram[a] = v
    def ask(self, cmd, nb, t):
        if cmd[:1] == b"\x4f": return cmd
        if cmd[:1] == b"U":
            m = int.from_bytes(cmd[1:3], 'big'); self.buf = [int.from_bytes(cmd[3 + 4 * i:7 + 4 * i], 'big') for i in range(m)]; return b"U" + cmd[1:3]
        if cmd[:1] == b"h":
            self.n = int.from_bytes(cmd[1:3], 'big'); raw = [(GM.s14(w >> 14), GM.s14(w)) for w in self.buf]; dts = [DT[w >> 28] for w in self.buf]; rm = route_model(raw, dts)
            self.fr = [x[2] for x in rm]; self.sk = [((i == 0) << 31) | ((1 if x[0] == 0 else 0) << 30) | ((9500 if x[0] == 0 else 1870) << 8) | x[1] for i, x in enumerate(rm)]
            return b"h\x00"
        if cmd == b"A": return b"A" + bytes([0x40, 3]) + b"\0\0\0\0" + self.n.to_bytes(2, 'big') + b"\x00"
        if cmd[:1] == b"Y":
            m = int.from_bytes(cmd[1:3], 'big'); fr = self.fr + self.sk; return b"Y" + b"".join(x.to_bytes(4, 'big') for x in fr[:m])
class Shared:
    """one scanner (one OpenOCD) and the IR it is on"""
    def __init__(self, sc, ir=IR_USER1): self.sc, self.ir = sc, ir
    def select(self, ir):
        if ir != self.ir: self.sc.cmd('irscan %s 0x%02x' % (self.sc.tap, ir)); self.ir = ir
class View2:
    def __init__(self, shared, ir): self.sh, self.ir = shared, ir
    def scan(self, width, value): self.sh.select(self.ir); return self.sh.sc.scan(width, value)
    def close(self): pass
def main(argv, card=None):
    import jtagport_v3 as jp, wfgrid_host_v3 as v3, wfgrid_host_v1 as v1
    n = int(argv[argv.index('--n') + 1]) if '--n' in argv else 120
    log = []
    def say(s): print(s, flush=True); log.append(s)
    say('== STEP 6+7 card test, %d fixes, %s ==' % (n, datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
    if '--selftest' in argv: rc = run(ModelCard(), n, say, True); return rc
    import host_sc as hs, sdt_host as H, fused_image_v4 as FI
    sh = Shared(jp.FastOpenOcdScanner('jtag'))
    b = hs.Board.__new__(hs.Board); b.s = jp.JtagSerial('jtag', timeout=2, scanner=View2(sh, IR_USER1)); b.flush_input()
    v = b.version(); say('S-Core: version %d, %d slices' % (v['version'], v['S']))
    d = FI.build(); img = d['image']
    assert (d['in_base'], d['len_a'], d['out_base'], d['script'], d['outw']) == (813, 806, 4096, 256, 1), 'the build was made for IN_BASE 813, LEN_A 806, OUT_BASE 4096, SCRIPT_A 256'
    b.s.write(H.c_D(0x100, 0x1000))
    for a_ in sorted(img): b.s.write(H.c_w(a_, img[a_]))
    b.s.flush(); time.sleep(0.3)
    def far_r(a_): b.s.write(H.c_r(a_)); b.s.flush(); return H.dec_r(b._rd(4))
    sw = [far_r(d['script'] + i) for i in range(4)]
    if sw != [img[d['script'] + i] for i in range(4)]: say('S-Core image NOT read back correctly: %r' % sw); return 1
    hdr = [far_r(d['len_a'] + k) for k in (0, 2)]
    if hdr != [1, 1]: say('S-Core job header wrong: %r (want 1 word in, 1 out)' % hdr); return 1
    say('S-Core: image of %d words written and read back, GPS filter job = 1 word in, 1 answer word out, state kept in the window' % len(img))
    js2 = jp.JtagSerial('jtag', timeout=2, scanner=View2(sh, IR_USER2))
    for _ in range(3):
        time.sleep(0.3); js2.reset_input_buffer(); js2.write(b'V'); js2.flush(); r = js2.read(5)
        if len(r) == 5 and r[0:1] == b'V': break
    else: say('wirefab link: no V answer after 3 flushes (got %r)' % r); return 1
    card = v3.Card(PortLike(js2)); v1.show_id(card)
    def reset():
        for k in range(1, 22): b.s.write(H.c_w(d['in_base'] + k, 0))
        b.s.flush(); time.sleep(0.2)
    rc = run(card, n, say, False, reset)
    for _ in range(2): js2.reset_input_buffer(); b.s.reset_input_buffer()
    with open(os.path.join(HERE, 'wffused_card_results.txt'), 'a') as f: f.write('\n'.join(log) + '\n')
    return rc
if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
