#!/usr/bin/env python3
"""wfsens1_sim_v1.py (build wfsens1): whole-chip simulation (real S-Core, grid of 16 x 8, id-keyed front end wf_id_front_v1) of SENSORPACK words routed by CHANNEL ID.
Rules written by the host, nothing else: id i -> the sink cell SINK[i] (sink table word on page 1 holds ID 0x10 + i). 24 words: the first 8 accepted words of the sensorpack scenario workshop_v1 (ids 0..5) then one synthetic word for every one of the 16 ids in scrambled order.
Checks: record done / not bad / count; every word delivered unchanged at the sink of its id; first arrival of each id searched, repeats replayed (first-arrival bit); no word through the S-Core.
Env: CORE (core repository s-core folder, default $HOME/Imago-Unicell-score/s-core or /home/claude/imago-unicell/s-core), WAIT (clocks, default 70000), MODELONLY=1, REUSE=1."""
import os, sys, subprocess, tempfile, random, json
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..')
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
TANG = os.path.join(CORE, 'wirefab', 'tang'); RTLC = os.path.join(CORE, 'wirefab', 'rtl'); FP = os.path.join(CORE, 'fpga')
SP = os.path.join(B, '..', '..', '..', 'sensorpack')
for p in (TANG, CORE, os.path.join(B, 'build'), SP): sys.path.insert(0, p)
import sp_pack_v1 as PK, sp_core_v1 as SC
W, H, SRC, SRC2, OUT, IN, ANS, DIN, DOUT = 16, 8, 0, 2, 16, 113, 127, 10, 9
SINK = [49, 51, 53, 55, 57, 59, 61, 63, 80, 82, 84, 86, 88, 90, 92, 94]       # id -> sink cell (rows 3 and 5, every second column: no wall across the grid)
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
WAIT = int(os.environ.get('WAIT', '70000'))
sc = json.load(open(os.path.join(SP, 'scenarios', 'workshop_v1.json'))); fr = PK.build(sc).run(20000); real = SC.words_of(fr)[:8]
rr = random.Random(7); ids = list(range(16)); rr.shuffle(ids); synth = [SC.word(i, 1 + (i % 3), rr.randrange(-8000, 8000) * (i + 1))[0] for i in ids]
words = real + synth; NW = len(words)
want = [(w, SINK[(w >> 28) & 15]) for w in words]
print('words: %d (%d from sensorpack workshop_v1, ids %s; %d synthetic, one per id)' % (NW, len(real), sorted({(w >> 28) for w in real}), len(synth)))
print('expected: ' + ' '.join('%d:id%d->%d' % (i, (w >> 28) & 15, s) for i, (w, s) in enumerate(want)))
if os.environ.get('MODELONLY'): sys.exit(0)
tmp = tempfile.mkdtemp(prefix='wfs1_'); gdir = os.path.join(tmp, 'grid')
KINDS = ''.join('S' if c in (SRC, SRC2, OUT, DOUT) else 'K' if c in (IN, ANS, DIN) or c in SINK else 'W' for c in range(W * H))
subprocess.run([sys.executable, os.path.join(TANG, 'gen_grid_v53.py'), '--w', str(W), '--h', str(H), '--out', gdir, '--ports', '%d,%d' % (IN, OUT), '--ports2', '%d,%d' % (DIN, DOUT), '--loop', str(SRC), '--loopclk', '--rmem', '0x10', '--scret', '--ram10', '--rsel', '4', '--hold', '--routes', '--stream', '--sharedbuf', '--tol', '--anysink', '--idcell', '--watch', '40', '--auto', '--sel', '--kinds', KINDS], check=True, capture_output=True, cwd=TANG)
import fused_image_v4 as FI, wfgrid_sim_v38 as simm
d = FI.build(); assert (d['in_base'], d['len_a']) == (813, 806); img = os.path.join(tmp, 'img.txt')
with open(img, 'w') as f:
    for a in sorted(d['image']): f.write('%x %x\n' % (a, d['image'][a]))
vvp = os.path.join(tmp, 'w.vvp')
subprocess.run(['iverilog', '-g2012', '-DSIM', '-DREALSC', '-P', 'tb.IN_BASE=%d' % d['in_base'], '-P', 'tb.LEN_A=%d' % d['len_a'], '-P', 'tb.OUTMAX=32', '-y', CORE, '-s', 'tb', '-o', vvp, '-I' + gdir, '-I' + RTLC, '-I' + os.path.join(B, 'rtl'), '-y', FP,
    os.path.join(HERE, 'tb_wfsens1_v1.v'), os.path.join(gdir, 'board_top_wfgrid.v'), os.path.join(TANG, 'wfram', 'board_uart_rx.v'), os.path.join(TANG, 'wfram', 'board_uart_tx.v'), os.path.join(FP, 'sc_top_k7_fused_v4.v'), os.path.join(FP, 'bscane2_stub_v1.v')]
    + [os.path.join(RTLC, f) for f in simm.FILES] + [os.path.join(RTLC, 'wf_sc_adapter_v3.v'), os.path.join(B, 'rtl', 'wf_id_front_v1.v')], check=True)
lines = ['W c0 0000001f', 'W c1 00000000', 'W 34 %08x' % ent(SRC, 2, DIN, 1, 0), 'W 35 %08x' % ent(DOUT, 2, ANS, 1, 0), 'W 37 %08x' % ent(DOUT, 6, 0, 1, 0), 'W 36 %08x' % ent(OUT, 2, ANS, 1, 0), 'H 1']
for i, cell in enumerate(SINK): lines.append('W %02x %08x' % (cell, (0x100 | (0x10 + i)) << 16))      # THE RULES: each sink's table word holds the ID of the key slot = channel id
lines += ['H 0', 'U %d ' % NW + ' '.join('%08x' % w for w in words), 'h %d' % NW, 'D %d' % WAIT, 'q', 'Y %d' % (2 * NW)]
cf = os.path.join(tmp, 'cmds.txt'); open(cf, 'w').write('\n'.join(lines) + '\n')
LOG = '/tmp/wfsens1_sim.log'
out = open(LOG).read() if os.environ.get('REUSE') else subprocess.run(['vvp', vvp, '+cmds=' + cf, '+img=' + img], capture_output=True, text=True, timeout=20000, cwd=tmp).stdout
open(LOG, 'w').write(out); print(out[-400:])
ars = [ln.split() for ln in out.splitlines() if ln.startswith('AR ')]; ys = [int(ln.split()[1], 16) for ln in out.splitlines() if ln.startswith('Y ')]
bad = 0; rec = ars[-1] if ars else None; print('record:', rec)
if not rec or rec[2] != '1' or rec[3] != '0' or int(rec[6]) != NW: bad += 1; print('RECORD NOT DONE or BAD (want done, not bad, count %d)' % NW)
if len(ys) != 2 * NW: bad += 1; print('Y gave %d frames, want %d' % (len(ys), 2 * NW))
else:
    seen = set(); firsts = 0
    for i, (w, sink) in enumerate(want):
        r = ys[NW + i]; fst = r >> 31; via = (r >> 30) & 1; got = r & 255; clk = (r >> 8) & 0xFFFF; cid = (w >> 28) & 15
        ok = ys[i] == w and got == sink and via == 0 and fst == (0 if cid in seen else 1); firsts += fst; seen.add(cid); bad += not ok
        print('fix %2d id %2d -> sink %2d: delivered %08x want %08x, arrived at %d, first-arrival %d, via S-Core %d, %d clocks  %s' % (i, cid, sink, ys[i], w, got, fst, via, clk, 'ok' if ok else 'NOT OK'))
    print('first arrivals (searched): %d of %d words, ids seen %d' % (firsts, NW, len(seen)))
print('ID-KEYED SIM: %s (%d words)' % ('PASS' if not bad else 'FAIL', NW)); sys.exit(1 if bad else 0)
