#!/usr/bin/env python3
"""wfgps6_sim_v2.py (step 6 + 7, build wfgps6): wfgps6_sim_v1.py (left as is) with the front end wf_hexn_gps_v4 (MB 1) and GROUPS of two sinks for the classes 1, 2 and none: the key is {class, member}, member rotating per class, class 0 (S-Core) never rotating. Slots: class 0 -> 0 (S-Core input), class 1 -> 4, 5 (cells 100, 101), class 2 -> 8, 9 (cells 102, 103), none -> 12, 13 (cells 104, 105); every cell holds the ID 0x10 + slot. Was wfgps6_sim_v1.py (step 6, sink-defined rules): wfgps_sim_v2.py (left as is) with the front end keyed by the REAL detector class (KEYALL 0, tb_wfgps6_v2.v), so the host only defines where each class ends up (the sink table words), and the grid learns the routes.
Rules written by the host, nothing else: class 0 (plausible) -> S-Core input 113, class 1 (suspect) -> sink 101, class 2 (garbage) -> sink 102, class 15 (none) -> sink 103 (ID 0x10 + class in each sink's table word).
Env: NW (fixes), WAIT (clocks), GAPS (fix:seconds), MODELONLY=1 (print the expected classes and stop), REUSE=1 (check the saved log again)."""
import os, sys, subprocess, tempfile, random
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(HERE, '..', '..')
sys.path.insert(0, HERE); sys.path.insert(0, S)
import gps_chain_model_v8 as GM, gps_chain_model_v9 as G9
W, H, SRC, SRC2, OUT, IN, ANS, DIN, DOUT = 16, 8, 0, 2, 16, 113, 127, 10, 9
SLOTS = {0: [IN], 1: [100, 101], 2: [102, 103], 15: [104, 105]}      # the host's rules: detector class -> the group of sinks
SLOTNO = {0: 0, 1: 4, 2: 8, 15: 12}      # first key slot of the class: {class[1:0], 0, member}
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
M = 0xFFFFFFFF
NW = int(os.environ.get('NW', '8')); WAIT = int(os.environ.get('WAIT', '400000'))
TYPE = {1: 0, 2: 2, 3: 3, 4: 4, 6: 5, 8: 6, 12: 7, 16: 8, 24: 9, 32: 10, 48: 11, 64: 12, 96: 13, 128: 14}
GAPS = {int(k): int(v) for k, v in (kv.split(':') for kv in os.environ.get('GAPS', '6:128').split(',') if kv)}
OFFS = {int(k): (float(v.split('/')[0]), float(v.split('/')[1])) for k, v in (kv.split(':') for kv in os.environ.get('OFFS', '2:60/0,4:28/0').split(',') if kv)}   # fix index : north/east metres added
FLIP = [int(x) for x in os.environ.get('FLIP', '4').split(',') if x]
tr = GM.make_track(NW, random.Random(2203)); fx = [(int(round(y / 1.113)), int(round(x / 0.670))) for x, y in tr]
fx = [(a + int(round(OFFS[i][0] / 1.113)), b + int(round(OFFS[i][1] / 0.670))) if i in OFFS else (a, b) for i, (a, b) in enumerate(fx)]
def flip(i):
    r = random.Random(5 + i); a, b = GM.corrupt_bit(fx[i][0], fx[i][1], r); fx[i] = (a, b)
for i in FLIP:
    if i < NW: flip(i)
def raw_fix(fe, n, e, dt):
    """FE9.fix (gps_chain_model_v9.py) with the raw detector class returned as well"""
    gap = dt >= 6
    if not fe.have: fe.have = True; fe.ref = (n, e); fe.rs = 0; fe.prob = 0; return 0, 0, False
    rn, re_ = fe.ref; steps = min(127, fe.rs + dt); dn, de = n - rn, e - re_
    cl = lambda v: max(-32767, min(32767, v)); nm = cl((dn * 1139) >> 10); em = cl((de * 686) >> 10); d2 = nm * nm + em * em
    sq = lambda t: (t * steps) ** 2; le150 = d2 <= sq(150)
    w = [d2 <= sq(t) for t in GM.E0] + [d2 >= sq(t) and le150 for t in GM.E1] + [d2 > sq(t) for t in GM.E2]
    raw = GM.bank(w); c, g = FE_ref_apply(fe, n, e, dt, raw, gap)
    return raw, c, g
def FE_ref_apply(s, n, e, dt, c, gap):   # the rest of FE9.fix, after the bank
    if gap: s.prob = 3; s.ref = (n, e); s.rs = 0; return 3, True
    if s.prob > 0:
        if c == 0: s.prob -= 1; s.ref = (n, e); s.rs = 0; return (0 if s.prob == 0 else 3), False
        s.prob = 3; s.ref = (n, e); s.rs = 0; return 3, False
    if c == 0: s.ref = (n, e); s.rs = 0
    else: s.rs = min(127, s.rs + dt)
    return c, False
def answer(St):
    cl = lambda v: max(-8192, min(8191, v)); nn = cl((St[0] + 8) >> 4); ee = cl((St[1] + 8) >> 4); g = St[8]; gq = 0 if g == 0 else 1 if g < 3 else 2 if g < 6 else 3
    return (((gq | (4 if St[7] else 0) | (8 if St[9] else 0)) << 28) | ((nn & 0x3FFF) << 14) | (ee & 0x3FFF)) & M
fe = G9.FE9(); St = GM.new_state(); want = []; words = []; mcount = {1: 0, 2: 0, 15: 0}
for i, (a, b_) in enumerate(fx):
    dt = G9.code_for(GAPS.get(i, 1)); raw, c, gap = raw_fix(fe, a, b_, dt)
    nib = (8 if gap else 0) | (c if c in (0, 1, 2) else 3)
    wd = (TYPE[dt] << 28) | ((a & 0x3FFF) << 14) | (b_ & 0x3FFF); words.append(wd)
    fw = (nib << 28) | ((a & 0x3FFF) << 14) | (b_ & 0x3FFF)     # the data frame as delivered to a plain sink: {gap, 0, class[1:0]} + 28-bit fix
    if raw == 0: St = G9.step9(St, a, b_, c, gap)[0]; want.append((raw, ANS, answer(St), c))
    else: mb = mcount[raw] % 2; mcount[raw] += 1; want.append((raw, SLOTS[raw][mb], fw, c))
print('expected: ' + ' '.join('%d:%s->%d' % (i, 'N' if w_[0] == 15 else w_[0], w_[1]) for i, w_ in enumerate(want)))
if os.environ.get('MODELONLY'): sys.exit(0)
tmp = tempfile.mkdtemp(prefix='wf6_'); gdir = os.path.join(tmp, 'grid')
ALLK = [x for v in SLOTS.values() for x in v]
KINDS = ''.join('S' if c in (SRC, SRC2, OUT, DOUT) else 'K' if c in (IN, ANS, DIN) or c in ALLK else 'W' for c in range(W * H))
subprocess.run([sys.executable, os.path.join(HERE, 'gen_grid_v53.py'), '--w', str(W), '--h', str(H), '--out', gdir, '--ports', '%d,%d' % (IN, OUT), '--ports2', '%d,%d' % (DIN, DOUT), '--loop', str(SRC), '--loopclk', '--rmem', '0x10', '--scret', '--ram10', '--rsel', '4', '--hold', '--routes', '--stream', '--sharedbuf', '--tol', '--anysink', '--idcell', '--watch', '40', '--auto', '--sel', '--kinds', KINDS], check=True, capture_output=True)
import fused_image_v4 as FI, wfgrid_sim_v38 as simm
d = FI.build(); assert (d['in_base'], d['len_a']) == (813, 806); img = os.path.join(tmp, 'img.txt')
with open(img, 'w') as f:
    for a in sorted(d['image']): f.write('%x %x\n' % (a, d['image'][a]))
vvp = os.path.join(tmp, 'w.vvp'); RTL = os.path.join(HERE, '..', 'rtl'); FP = os.path.join(S, 'fpga')
subprocess.run(['iverilog', '-g2012', '-DSIM', '-DREALSC', '-P', 'tb.IN_BASE=%d' % d['in_base'], '-P', 'tb.LEN_A=%d' % d['len_a'], '-P', 'tb.OUTMAX=32', '-y', S, '-s', 'tb', '-o', vvp, '-I' + gdir, '-I' + RTL, '-y', FP,
    os.path.join(HERE, 'tb_wfgps6_v2.v'), os.path.join(gdir, 'board_top_wfgrid.v'), os.path.join(HERE, 'wfram', 'board_uart_rx.v'), os.path.join(HERE, 'wfram', 'board_uart_tx.v'), os.path.join(FP, 'sc_top_k7_fused_v4.v'), os.path.join(FP, 'bscane2_stub_v1.v')]
    + [os.path.join(RTL, f) for f in simm.FILES] + [os.path.join(RTL, 'wf_sc_adapter_v3.v'), os.path.join(RTL, 'wf_hexn_gps_v4.v')] + [os.path.join(RTL, 'hexn_l1', f) for f in sorted(os.listdir(os.path.join(RTL, 'hexn_l1')))], check=True)
lines = ['W c0 0000001f', 'W c1 00000000', 'W 34 %08x' % ent(SRC, 2, DIN, 1, 0), 'W 35 %08x' % ent(DOUT, 2, ANS, 1, 0), 'W 37 %08x' % ent(DOUT, 6, 0, 1, 0), 'W 36 %08x' % ent(OUT, 2, ANS, 1, 0), 'H 1']
for cls, cells in SLOTS.items():
    for m, cell in enumerate(cells): lines.append('W %02x %08x' % (cell, (0x100 | (0x10 + SLOTNO[cls] + m)) << 16))      # THE RULES: each sink's table word holds the ID of its key slot (page 1)
lines += ['H 0', 'U %d ' % NW + ' '.join('%08x' % wd for wd in words), 'h %d' % NW, 'D %d' % WAIT, 'q', 'Y %d' % (2 * NW)]
cf = os.path.join(tmp, 'cmds.txt'); open(cf, 'w').write('\n'.join(lines) + '\n')
LOG = '/tmp/gps_step6b.log'
out = open(LOG).read() if os.environ.get('REUSE') else subprocess.run(['vvp', vvp, '+cmds=' + cf, '+img=' + img], capture_output=True, text=True, timeout=20000).stdout
open(LOG, 'w').write(out); print(out[-600:])
ars = [ln.split() for ln in out.splitlines() if ln.startswith('AR ')]
ys = [int(ln.split()[1], 16) for ln in out.splitlines() if ln.startswith('Y ')]
bad = 0; rec = ars[-1] if ars else None
print('record:', rec)
if not rec or rec[2] != '1' or rec[3] != '0' or int(rec[6]) != NW: bad += 1; print('RECORD NOT DONE or BAD (want done, not bad, count %d)' % NW)
if len(ys) != 2 * NW: bad += 1; print('Y gave %d frames, want %d' % (len(ys), 2 * NW))
else:
    for i, (raw, sink, wantw, c) in enumerate(want):
        fst = ys[NW + i] >> 31; via = (ys[NW + i] >> 30) & 1; got_sink = ys[NW + i] & 255
        ok = ys[i] == wantw and got_sink == sink and via == (1 if raw == 0 else 0); bad += not ok
        print('fix %d: detector class %s -> sink %d (host rule); delivered %08x want %08x; arrived at sink %d, via S-Core %d, %d clocks, %s  %s' % (i, 'NONE' if raw == 15 else raw, sink, ys[i], wantw, got_sink, via, (ys[NW + i] >> 8) & 0xFFFF, 'FIRST (searched)' if fst else 'repeat (replayed)', 'ok' if ok else 'MISMATCH'))
print('STEP 6+7 SIM: %s (%d fixes)' % ('PASS' if not bad else 'FAIL', NW)); sys.exit(1 if bad else 0)
