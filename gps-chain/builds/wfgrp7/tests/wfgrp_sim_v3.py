#!/usr/bin/env python3
"""wfgrp_sim_v3.py (step 7, test T2, option O3 of SCOPE_v1.md, build wfgrp7): the adapter wf_hexn_adapter_v3 (GRP 1) puts {class, member} in the key and rotates the member per class, so class 0 is a group of 4 sinks (cells 100 to 103, IDs 0x10 to 0x13) and class 1 a group of 4 (cells 104 to 107, IDs 0x14 to 0x17); no grid change. 16 words, classes alternating 0, 1: each class sends 8 words, which should go to its 4 members in turn, twice round. Checks: record done and not bad, every word delivered intact, at the member its rotation names, the first 8 words searched and the next 8 replayed, all 8 sinks used. Was wfgrp_sim_v2.py (second experiment): wfgrp_sim_v1.py (left as is) with a DIFFERENT PAIR of sinks for each of the four classes (env PAIRS, e.g. "0:15,17;1:31,32;2:47,48;15:100,101"), the pairs chosen so that the lower-numbered cell is the FARTHER one from the source (cell 0) in three of them and the NEARER in one. Words: two of each class (first = search, second = replay); the question is which member of each pair the scout finds. Same checks as v1 (delivery intact at a member of the pair). Was wfgrp_sim_v1.py (step 7, first experiment, build wfgrp7): wfdet_sim_v10.py (left as is) with SEVERAL sinks holding the SAME ID. All words are class 0 (ID 0x10) and go to plain sinks only (no S-Core path). Env: SAME (cells given ID 0x10, default 100,101), NW (default 6), WAIT. The test requires only: record done, not bad, every word delivered intact at one of the SAME cells; WHICH cell each word reached is printed and nothing is assumed about it."""
"""wfdet_sim_v9.py (ledger #2199): wfdet_sim_v8.py (left as is) with gen_grid_v53 --ram10 --rsel 4 (16 route slots at RAM 0x40.., sink tables on page 1). Same test as v8; same answers expected."""
"""wfdet_sim_v7.py (ledger #2190): wfdet_sim_v6.py (left as is, FAILED: #2189) with the detector adapter v4 (in_ready = 1). Was wfdet_sim_v8.py (ledger #2194): wfdet_sim_v7.py (left as is) with the REAL S-Core (vscale job, answer 2x+1) and gen_grid_v52 --scret: classes 0,2,1,2, class 2 = the S-Core input cell 113 (sink ID 0x12 in its table word), return header at RAM 0x36; the delivered word of a class 2 word must be 2x+1 of the word sent, sink 127, flag via-S-Core. Was wfdet_sim_v6.py (ledger #2189): wfdet_sim_v5.py (left as is) with a BAD stored route in the slot of class 0 (RAM 0x20 = route to cell 50, which is not a sink); words of classes 0,1,0,1: word 0 must fail its replay, clear the slot, be searched and delivered (flag FIRST), word 1 searched, words 2 and 3 replayed. Was wfdet_sim_v5.py (ledger #2188): wfdet_sim_v4.py (left as is) with gen_grid_v51 --rmem 0x10: no stored routes are written by the host, only the template (RAM 0x37) and the sink IDs 0x10 + class; words of classes 0,1,2,0,1,2: the first three must be searched, the repeats replayed. Was wfdet_sim_v4.py (ledger #2186): wfdet_sim_v3.py (left as is) with gen_grid_v50 --loopclk: the sink cell is the low 8 bits of frame n+i and the clocks per word are above them. Was wfdet_sim_v1.py (ledger #2173): the DETECTOR in front of the wirefab (gen_grid_v48 --ports2, command g, wf_det_adapter_v1), fabric only, stub S-Core. Was wfcore_sim_v1.py (ledger #2159): COMPUTE CORES in the 16 x 8 fused grid (gen_grid_v44, kinds C at cells 18 and 19, extra source S at cell 2). The stub S-Core is used (no -DREALSC): only the fabric is tested. Runs (plain, 32-bit words): a source 0 + source 2 -> add core 18 -> sink 127; xor core 19 the same; then add of two cores (add 18 -> xor 19 with source 4... see list). Usage: python3 wfcore_sim_v1.py"""
import os, sys, subprocess, tempfile, random
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(HERE, '..', '..')
sys.path.insert(0, HERE); sys.path.insert(0, S)
import wfgrid_sim_v38 as simm, fused_image_v2 as FI
import wfprog_v4 as P, wfdet_teach_v1 as DT, wfdet_teach_v2 as D2
W, H, SRC, SRC2, OUT, IN, ANS, DIN, DOUT = 16, 8, 0, 2, 16, 113, 127, 10, 9
GRPS = {0: [100, 101, 102, 103], 1: [104, 105, 106, 107]}
PAIRS = {int(a): [int(x) for x in b.split(',')] for a, b in (kv.split(':') for kv in os.environ.get('PAIRS', '0:15,17;1:31,32;2:47,48;15:100,101').split(';'))}
RSNK = {}
ALLK = [x for v in GRPS.values() for x in v]
KINDS = ''.join('S' if c in (SRC, SRC2, OUT, DOUT) else 'K' if c in (IN, ANS, DIN) or c in ALLK else 'W' for c in range(W * H))
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
tmp = tempfile.mkdtemp(prefix='wfus_'); gdir = os.path.join(tmp, 'grid')
subprocess.run([sys.executable, os.path.join(HERE, 'gen_grid_v53.py'), '--w', str(W), '--h', str(H), '--out', gdir, '--ports', '%d,%d' % (IN, OUT), '--ports2', '%d,%d' % (DIN, DOUT), '--loop', str(SRC), '--loopclk', '--rmem', '0x10', '--scret', '--ram10', '--rsel', '4', '--hold', '--routes', '--stream', '--sharedbuf', '--tol', '--anysink', '--idcell', '--watch', '40', '--auto', '--sel', '--kinds', KINDS], check=True, capture_output=True)

d = FI.build(1, 'vscale'); img = os.path.join(tmp, 'img.txt')
with open(img, 'w') as f:
    for a in sorted(d['image']): f.write('%x %x\n' % (a, d['image'][a]))
vvp = os.path.join(tmp, 'w.vvp'); RTL = os.path.join(HERE, '..', 'rtl'); FP = os.path.join(S, 'fpga')
subprocess.run(['iverilog', '-g2012', '-DSIM', '-DREALSC', '-P', 'tb.IN_BASE=%d' % d['in_base'], '-P', 'tb.LEN_A=%d' % d['len_a'], '-P', 'tb.OUTMAX=32', '-y', S, '-s', 'tb', '-o', vvp, '-I' + gdir, '-I' + RTL, '-y', FP,
    os.path.join(HERE, 'tb_wfgrp7_v1.v'), os.path.join(gdir, 'board_top_wfgrid.v'), os.path.join(HERE, 'wfram', 'board_uart_rx.v'), os.path.join(HERE, 'wfram', 'board_uart_tx.v'), os.path.join(FP, 'sc_top_k7_fused_v4.v'), os.path.join(FP, 'bscane2_stub_v1.v')]
    + [os.path.join(RTL, f) for f in simm.FILES] + [os.path.join(RTL, 'wf_sc_adapter_v3.v'), os.path.join(RTL, 'wf_hexn_adapter_v3.v')] + [os.path.join(RTL, 'hexn_l1', f) for f in sorted(os.listdir(os.path.join(RTL, 'hexn_l1')))], check=True)
M = 0xFFFFFFFF; rnd = random.Random(2200)
NW = int(os.environ.get('NW', '16')); WAIT = int(os.environ.get('WAIT', '400000'))
lines = ['W c0 0000001f', 'W c1 00000000', 'W 34 %08x' % ent(SRC, 2, DIN, 1, 0), 'W 35 %08x' % ent(DOUT, 2, ANS, 1, 0)]
lines += ['W 37 %08x' % ent(DOUT, 6, 0, 1, 0), 'W 36 %08x' % ent(OUT, 2, ANS, 1, 0)]   # search template and the S-Core return header
CLS = [0, 1] * 8   # classes of the windows; 15 = NONE (empty window)
WIN = {0: 0x00F, 1: 0x0F0, 2: 0xF00, 15: 0x000}
lines += ['H 1']
for cl, cells in GRPS.items():
    for m, sk in enumerate(cells): lines += ['W %02x %08x' % (sk, (0x100 | (0x10 + (cl << 2 | m))) << 16)]   # member m of class cl: ID 0x10 + {class, member}
lines += ['H 0']
words = [WIN[CLS[i % len(CLS)]] | (rnd.getrandbits(10) << 18) for i in range(NW)]
plan = [(words[i] & 0x3FFFF, CLS[i % len(CLS)], words[i]) for i in range(NW)]
lines += ['U %d ' % NW + ' '.join('%08x' % wd for wd in words), 'h %d' % NW, 'D %d' % WAIT, 'q', 'Y %d' % (2 * NW)]
cf = os.path.join(tmp, 'cmds.txt'); open(cf, 'w').write('\n'.join(lines) + '\n')
out = open('/tmp/grp3_full.log').read() if os.environ.get('REUSE') else subprocess.run(['vvp', vvp, '+cmds=' + cf, '+img=' + img], capture_output=True, text=True, timeout=3000).stdout
open('/tmp/grp3_full.log', 'w').write(out); print(out[-700:])
ars = [ln.split() for ln in out.splitlines() if ln.startswith('AR ')]
ys = [int(ln.split()[1], 16) for ln in out.splitlines() if ln.startswith('Y ')]
bad = 0
rec = ars[-1] if ars else None
print('record:', rec)
if not rec or rec[2] != '1' or rec[3] != '0' or int(rec[6]) != NW: bad += 1; print('RECORD NOT DONE or BAD (want done, not bad, count %d)' % NW)
if len(ys) != 2 * NW: bad += 1; print('Y gave %d frames, want %d' % (len(ys), 2 * NW))
else:
    cnt = {0: 0, 1: 0}; used = set()
    for i, (w, cl, wd) in enumerate(plan):
        m = cnt[cl] % 4; cnt[cl] += 1; want = GRPS[cl][m]; sk = ys[NW + i] & 255; used.add(sk); fst = ys[NW + i] >> 31
        ok = ys[i] == wd and sk == want and ((ys[NW + i] >> 30) & 1) == 0 and fst == (1 if i < 8 else 0); bad += not ok
        print('word %d (class %d, member %d, key slot %d): delivered %08x (sent %08x) at sink %d (want %d), %d clocks, %s  %s' % (i, cl, m, (cl << 2) | m, ys[i], wd, sk, want, (ys[NW + i] >> 8) & 0xFFFF, 'FIRST (searched)' if fst else 'repeat (replayed)', 'ok' if ok else 'BAD'))
    if len(used) != 8: bad += 1
    print('sinks used: %s' % sorted(used))
print('GROUP BY KEY ROTATION SIM: %s (%d words)' % ('PASS' if not bad else 'FAIL', NW)); sys.exit(1 if bad else 0)
