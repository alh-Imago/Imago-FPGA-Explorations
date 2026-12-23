#!/usr/bin/env python3
"""wfsens2_sim_v1.py (build wfsens2): whole-chip simulation (real S-Core, grid of 16 x 8 made by gen_grid_v54 --rsel 5, id-keyed front end wf_id_front_v2 with MB member bits: MB 1 = 16 ids x 2 sinks, MB 2 = 8 ids x 4 sinks) of SENSORPACK words routed by CHANNEL ID.
Rules written by the host, nothing else: key slot = member * 2**IDB + id (IDB 4 for MB 1, 3 for MB 2) -> the sink cell SINK32[slot] (sink table word on page 1 holds ID 0x10 + slot). 40 words: the first 8 accepted words of the sensorpack scenario workshop_v1 (ids 0..5) then every id 2 x (MB 1) or 4 x (MB 2) in scrambled order, so every one of the 32 sinks is used.
The expected sink of a word: the member is the number of earlier words with the same id modulo 2**MB (round robin per id). Checks: record done / not bad / count; every word delivered unchanged at its expected sink; first arrival of each key slot searched, repeats replayed; no word through the S-Core.
Env: MB (1 or 2, default 1), CORE (core repository s-core folder, default $HOME/Imago-Unicell-score/s-core or /home/claude/imago-unicell/s-core), WAIT (clocks, default 70000), MODELONLY=1, REUSE=1."""
import os, sys, subprocess, tempfile, random, json
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..')
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
TANG = os.path.join(CORE, 'wirefab', 'tang'); RTLC = os.path.join(CORE, 'wirefab', 'rtl'); FP = os.path.join(CORE, 'fpga')
SP = os.path.join(B, '..', '..', '..', 'sensorpack')
for p in (TANG, CORE, os.path.join(B, 'build'), SP): sys.path.insert(0, p)
import sp_pack_v1 as PK, sp_core_v1 as SC
W, H, SRC, SRC2, OUT, IN, ANS, DIN, DOUT = 16, 8, 0, 2, 16, 113, 127, 10, 9
MB = int(os.environ.get('MB', '1')); assert MB in (1, 2); IDB = 4 if MB == 1 else 3; NIDS = 1 << IDB
SINK32 = [49, 51, 53, 55, 57, 59, 61, 63, 80, 82, 84, 86, 88, 90, 92, 94, 65, 67, 69, 71, 73, 75, 77, 79, 96, 98, 100, 102, 104, 106, 108, 110]       # key slot -> sink cell (rows 3, 4, 5 and 6, every second column: no wall across the grid)
SINK = SINK32
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
WAIT = int(os.environ.get('WAIT', '90000'))
sc = json.load(open(os.path.join(SP, 'scenarios', 'workshop_v1.json'))); fr = PK.build(sc).run(20000); real = SC.words_of(fr)[:8]
rr = random.Random(7 + MB); per = 2 if MB == 1 else 4; ids = [i for i in range(NIDS) for _ in range(per)]; rr.shuffle(ids); synth = [SC.word(i, 1 + (i % 3), rr.randrange(-8000, 8000) * (i + 1))[0] for i in ids]
words = real + synth; NW = len(words); cnt = {}; want = []; seenslot = set()
for w in words:
    i = (w >> 28) & (NIDS - 1); m = cnt.get(i, 0) % (1 << MB); cnt[i] = cnt.get(i, 0) + 1; slot = (m << IDB) | i; want.append((w, SINK32[slot], slot, slot not in seenslot)); seenslot.add(slot)
print('MB %d: %d words (%d from sensorpack workshop_v1, ids %s; %d synthetic); key slots used %d of 32' % (MB, NW, len(real), sorted({(w >> 28) for w in real}), len(synth), len(seenslot)))
print('expected: ' + ' '.join('%d:id%d/m%d->%d' % (i, (w >> 28) & (NIDS - 1), sl >> IDB, s_) for i, (w, s_, sl, f) in enumerate(want)))
if os.environ.get('MODELONLY'): sys.exit(0)
tmp = tempfile.mkdtemp(prefix='wfs1_'); gdir = os.path.join(tmp, 'grid')
KINDS = ''.join('S' if c in (SRC, SRC2, OUT, DOUT) else 'K' if c in (IN, ANS, DIN) or c in SINK else 'W' for c in range(W * H))
subprocess.run([sys.executable, os.path.join(B, 'build', 'gen_grid_v54.py'), '--w', str(W), '--h', str(H), '--out', gdir, '--ports', '%d,%d' % (IN, OUT), '--ports2', '%d,%d' % (DIN, DOUT), '--loop', str(SRC), '--loopclk', '--rmem', '0x10', '--scret', '--ram10', '--rsel', '5', '--hold', '--routes', '--stream', '--sharedbuf', '--tol', '--anysink', '--idcell', '--watch', '40', '--auto', '--sel', '--kinds', KINDS], check=True, capture_output=True, cwd=B)
import fused_image_v4 as FI, wfgrid_sim_v38 as simm
d = FI.build(); assert (d['in_base'], d['len_a']) == (813, 806); img = os.path.join(tmp, 'img.txt')
with open(img, 'w') as f:
    for a in sorted(d['image']): f.write('%x %x\n' % (a, d['image'][a]))
vvp = os.path.join(tmp, 'w.vvp')
subprocess.run(['iverilog', '-g2012', '-DSIM', '-DREALSC', '-P', 'tb.IN_BASE=%d' % d['in_base'], '-P', 'tb.LEN_A=%d' % d['len_a'], '-P', 'tb.OUTMAX=32', '-P', 'tb.MBT=%d' % MB, '-y', CORE, '-s', 'tb', '-o', vvp, '-I' + gdir, '-I' + RTLC, '-I' + os.path.join(B, 'rtl'), '-y', FP,
    os.path.join(HERE, 'tb_wfsens2_v1.v'), os.path.join(gdir, 'board_top_wfgrid.v'), os.path.join(TANG, 'wfram', 'board_uart_rx.v'), os.path.join(TANG, 'wfram', 'board_uart_tx.v'), os.path.join(FP, 'sc_top_k7_fused_v4.v'), os.path.join(FP, 'bscane2_stub_v1.v')]
    + [os.path.join(RTLC, f) for f in simm.FILES] + [os.path.join(RTLC, 'wf_sc_adapter_v3.v'), os.path.join(B, 'rtl', 'wf_id_front_v2.v')], check=True)
lines = ['W c0 0000001f', 'W c1 00000000', 'W 34 %08x' % ent(SRC, 2, DIN, 1, 0), 'W 35 %08x' % ent(DOUT, 2, ANS, 1, 0), 'W 37 %08x' % ent(DOUT, 6, 0, 1, 0), 'W 36 %08x' % ent(OUT, 2, ANS, 1, 0), 'H 1']
for i, cell in enumerate(SINK32): lines.append('W %02x %08x' % (cell, (0x100 | (0x10 + i)) << 16))      # THE RULES: each sink's table word holds the ID of the key slot = channel id
lines += ['H 0', 'U %d ' % NW + ' '.join('%08x' % w for w in words), 'h %d' % NW, 'D %d' % WAIT, 'q', 'Y %d' % (2 * NW)]
cf = os.path.join(tmp, 'cmds.txt'); open(cf, 'w').write('\n'.join(lines) + '\n')
LOG = '/tmp/wfsens2_sim_mb%d.log' % MB
out = open(LOG).read() if os.environ.get('REUSE') else subprocess.run(['vvp', vvp, '+cmds=' + cf, '+img=' + img], capture_output=True, text=True, timeout=20000, cwd=tmp).stdout
open(LOG, 'w').write(out); print(out[-400:])
ars = [ln.split() for ln in out.splitlines() if ln.startswith('AR ')]; ys = [int(ln.split()[1], 16) for ln in out.splitlines() if ln.startswith('Y ')]
bad = 0; rec = ars[-1] if ars else None; print('record:', rec)
if not rec or rec[2] != '1' or rec[3] != '0' or int(rec[6]) != NW: bad += 1; print('RECORD NOT DONE or BAD (want done, not bad, count %d)' % NW)
if len(ys) != 2 * NW: bad += 1; print('Y gave %d frames, want %d' % (len(ys), 2 * NW))
else:
    firsts = 0
    for i, (w, sink, slot, wf) in enumerate(want):
        r = ys[NW + i]; fst = r >> 31; via = (r >> 30) & 1; got = r & 255; clk = (r >> 8) & 0xFFFF; cid = (w >> 28) & (NIDS - 1)
        ok = ys[i] == w and got == sink and via == 0 and fst == (1 if wf else 0); firsts += fst; bad += not ok
        print('word %2d id %2d member %d (slot %2d) -> sink %3d: delivered %08x want %08x, arrived at %d, first-arrival %d, via S-Core %d, %d clocks  %s' % (i, cid, slot >> IDB, slot, sink, ys[i], w, got, fst, via, clk, 'ok' if ok else 'NOT OK'))
    print('first arrivals (searched): %d of %d words, key slots used %d' % (firsts, NW, len(seenslot)))
print('SINK GROUP SIM MB %d: %s (%d words)' % (MB, 'PASS' if not bad else 'FAIL', NW)); sys.exit(1 if bad else 0)
