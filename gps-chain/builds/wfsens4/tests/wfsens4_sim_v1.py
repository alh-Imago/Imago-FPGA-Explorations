#!/usr/bin/env python3
"""wfsens4_sim_v1.py (build wfsens4, step 2): whole-chip simulation (real S-Core, grid 16 x 8 from gen_grid_v54 --rsel 5, id front end wf_id_front_v4 and S-Core top sc_top_k7_fused_v6 with adapter v5, BOTH reading the host-loaded id table wf_idtable_v2 (filled through the real byte parser wf_idtable_link_v1)) of SENSORPACK words with a JOB PER ID:
 id 0 motor speed -> peak hold job, id 1 temperature -> low-pass (shift 2), id 2 pressure -> low-pass (shift 3), id 3 -> low-pass (shift 1); ids 4 and up go to their sinks as in wfsens2 (round robin member).
TABLE=A: the wfsens3 behaviour (ids 0..3 jobs 0..3, ids 4..15 sink groups of 2). TABLE=B: a DIFFERENT table, same chip: id 4 is job 0 (peak hold), id 0 is a plain sink group (slot 1), id 5 is a catch-all (slot 9, counted as dropped). Rules written by the host: ID 0x10 at the S-Core input cell 113 (key slot 0 = the job route), and ID 0x10 + slot at the sink of each plain slot. Nothing else.
Env: SEQ (ids of the words, e.g. 1,1,0,0,5: real sensorpack words of those ids in the order of the run; default 1,1,0,0,5), WAIT (clocks, default 260000), MODELONLY=1, REUSE=1, CORE (core s-core folder), TAG (log name tag), STRIDE (default 12: the k-th word of an id is the word k * STRIDE of its series).
Checks: every job word's answer equals the Python model (sens_jobs_model_v1, state per id carried), arrived at 127 via the S-Core; every plain word delivered unchanged at its sink, not via the S-Core."""
import os, sys, subprocess, tempfile, json
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..')
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
TANG = os.path.join(CORE, 'wirefab', 'tang'); RTLC = os.path.join(CORE, 'wirefab', 'rtl'); FP = os.path.join(CORE, 'fpga')
SP = os.path.join(B, '..', '..', '..', 'sensorpack')
for p in (TANG, CORE, os.path.join(B, 'build'), os.path.join(B, 'model'), SP): sys.path.insert(0, p)
import sp_pack_v1 as PK, sp_core_v1 as SC, sens_jobs_model_v1 as MD
W, H, SRC, SRC2, OUT, IN, ANS, DIN, DOUT = 16, 8, 0, 2, 16, 113, 127, 10, 9
SINK32 = [49, 51, 53, 55, 57, 59, 61, 63, 80, 82, 84, 86, 88, 90, 92, 94, 65, 67, 69, 71, 73, 75, 77, 79, 96, 98, 100, 102, 104, 106, 108, 110]
TABLE = os.environ.get('TABLE', 'A'); SHIFT = {1: 2, 2: 3, 3: 1}      # shift per JOB
def entry(kind, job=0, mb=0, proto=0, slot=0, chk=0): return (kind << 30) | (job << 26) | (mb << 24) | (proto << 21) | (slot << 16) | (chk << 15)
TAB = {i: entry(1, job=i) for i in range(4)}; TAB.update({i: entry(0, mb=1, slot=i) for i in range(4, 16)})
if TABLE == 'B': TAB[0] = entry(0, mb=1, slot=1); TAB[4] = entry(1, job=0); TAB[5] = entry(3, slot=9)
JOBOF = {i: (e >> 26) & 15 for i, e in TAB.items() if (e >> 30) == 1}; JOBIDS = sorted(JOBOF); DROPIDS = [i for i, e in TAB.items() if (e >> 30) == 3]
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
WAIT = int(os.environ.get('WAIT', '260000')); SEQ = [int(x) for x in os.environ.get('SEQ', '1,1,0,0,5' if TABLE == 'A' else '4,4,0,0,5,1').split(',')]; TAG = os.environ.get('TAG', 'a'); STRIDE = int(os.environ.get('STRIDE', '12'))      # the k-th word of an id is word k * STRIDE of its series (so that the filter state matters)
sc = json.load(open(os.path.join(SP, 'scenarios', 'workshop_v1.json'))); fr = PK.build(sc).run(60000); by = {}
for x in fr:
    for w in x.get('words', []): by.setdefault(w >> 28, []).append(w)
used = {}; words = []
for i in SEQ:
    k = used.get(i, 0); used[i] = k + 1; assert k * STRIDE < len(by.get(i, [])), 'no word %d of id %d' % (k, i); words.append(by[i][k * STRIDE])
NW = len(words); want = []; st = {}; cnt = {}; seenslot = set(); ndrop = 0
for w in words:
    i = w >> 28
    if i in JOBOF:
        j = JOBOF[i]; s0 = st.get(j, (0, 0)); ans, s1 = (MD.peak(w, s0) if j == 0 else MD.ema(w, s0, SHIFT[j])); st[j] = s1; want.append(('job', w, ans, ANS, 0, True))
    else:
        e = TAB[i]; mb = (e >> 24) & 3; base = (e >> 16) & 31 if (e >> 30) == 0 else (e >> 16) & 31; m = (cnt.get(i, 0) % (1 << mb)) if (e >> 30) == 0 else 0; cnt[i] = cnt.get(i, 0) + 1
        slot = base + m * (32 >> mb) if (e >> 30) == 0 else base; ndrop += (e >> 30) == 3; want.append(('sink', w, w, SINK32[slot], slot, slot not in seenslot)); seenslot.add(slot)
print('%d words: %s' % (NW, ' '.join('id%d%s' % (w >> 28, '(job)' if (w >> 28) in JOBIDS else '(drop)' if (w >> 28) in DROPIDS else '') for w in words)))
print('expected: ' + ' '.join('%d:%s->%d %08x' % (i, w[0], w[3], w[2]) for i, w in enumerate(want)))
if os.environ.get('MODELONLY'): sys.exit(0)
import fused_image_v5 as FI, wfgrid_sim_v38 as simm
tmp = tempfile.mkdtemp(prefix='wfs4_'); gdir = os.path.join(tmp, 'grid')
SINKS = [c for c in SINK32]
KINDS = ''.join('S' if c in (SRC, SRC2, OUT, DOUT) else 'K' if c in (IN, ANS, DIN) or c in SINKS else 'W' for c in range(W * H))
subprocess.run([sys.executable, os.path.join(B, 'build', 'gen_grid_v54.py'), '--w', str(W), '--h', str(H), '--out', gdir, '--ports', '%d,%d' % (IN, OUT), '--ports2', '%d,%d' % (DIN, DOUT), '--loop', str(SRC), '--loopclk', '--rmem', '0x10', '--scret', '--ram10', '--rsel', '5', '--hold', '--routes', '--stream', '--sharedbuf', '--tol', '--anysink', '--idcell', '--watch', '40', '--auto', '--sel', '--kinds', KINDS], check=True, capture_output=True, cwd=B)
d = FI.build(); P = FI.packed(d); img = os.path.join(tmp, 'img.txt')
with open(img, 'w') as f:
    for a in sorted(d['image']): f.write('%x %x\n' % (a, d['image'][a]))
tblf = os.path.join(tmp, 'table.txt')
with open(tblf, 'w') as f:
    for i in range(16): f.write('%d %08x\n' % (i, TAB[i]))
    for j in range(len(d['jobs'])):
        for k, v in enumerate((d['in_base'][j], d['len_a'][j], d['script'][j])): f.write('%d %08x\n' % (16 + 3 * j + k, v))
vvp = os.path.join(tmp, 'w.vvp')
subprocess.run(['iverilog', '-g2012', '-DSIM', '-DREALSC', '-P', 'tb.OUTMAX=32', '-y', CORE, '-s', 'tb', '-o', vvp, '-I' + gdir, '-I' + RTLC, '-I' + os.path.join(B, 'rtl'), '-I' + tmp, '-y', FP,
    os.path.join(HERE, 'tb_wfsens4_v1.v'), os.path.join(gdir, 'board_top_wfgrid.v'), os.path.join(TANG, 'wfram', 'board_uart_rx.v'), os.path.join(TANG, 'wfram', 'board_uart_tx.v'), os.path.join(B, 'build', 'sc_top_k7_fused_v6.v'), os.path.join(FP, 'bscane2_stub_v1.v')]
    + [os.path.join(RTLC, f) for f in simm.FILES] + [os.path.join(B, 'rtl', 'wf_sc_adapter_v5.v'), os.path.join(B, 'rtl', 'wf_id_front_v4.v'), os.path.join(B, 'rtl', 'wf_idtable_v2.v'), os.path.join(B, 'rtl', 'wf_idtable_link_v1.v')], check=True)
lines = ['W c0 0000001f', 'W c1 00000000', 'W 34 %08x' % ent(SRC, 2, DIN, 1, 0), 'W 35 %08x' % ent(DOUT, 2, ANS, 1, 0), 'W 37 %08x' % ent(DOUT, 6, 0, 1, 0), 'W 36 %08x' % ent(OUT, 2, ANS, 1, 0), 'H 1']
lines.append('W %02x %08x' % (IN, (0x100 | 0x10) << 16))                                    # THE RULES: the S-Core input holds ID 0x10 = key slot 0 (the job route)
for i, cell in enumerate(SINK32):
    if (i & 15) == 0: continue                                                               # slots 0 and 16 (the job route) have no sink
    lines.append('W %02x %08x' % (cell, (0x100 | (0x10 + i)) << 16))
lines += ['H 0', 'U %d ' % NW + ' '.join('%08x' % w for w in words), 'h %d' % NW, 'D %d' % WAIT, 'q', 'Y %d' % (2 * NW)]
cf = os.path.join(tmp, 'cmds.txt'); open(cf, 'w').write('\n'.join(lines) + '\n')
LOG = '/tmp/wfsens4_sim_%s.log' % TAG
out = open(LOG).read() if os.environ.get('REUSE') else subprocess.run(['vvp', vvp, '+cmds=' + cf, '+img=' + img, '+tbl=' + tblf], capture_output=True, text=True, timeout=20000, cwd=tmp).stdout
open(LOG, 'w').write(out); print(out[-300:])
ars = [ln.split() for ln in out.splitlines() if ln.startswith('AR ')]; ys = [int(ln.split()[1], 16) for ln in out.splitlines() if ln.startswith('Y ')]
bad = 0; rec = ars[-1] if ars else None; print('record:', rec)
ts = [ln.split() for ln in out.splitlines() if ln.startswith('TBLSTAT')]
if not ts or int(ts[-1][2]) != ndrop or int(ts[-1][6]) != 0: print('TBLSTAT', ts, 'want drop', ndrop, 'bad bytes 0'); bad_extra = 1
else: bad_extra = 0
if not rec or rec[2] != '1' or rec[3] != '0' or int(rec[6]) != NW: bad += 1; print('RECORD NOT DONE or BAD (want done, not bad, count %d)' % NW)
if len(ys) != 2 * NW: bad += 1; print('Y gave %d frames, want %d' % (len(ys), 2 * NW))
else:
    for i, (kind, w, ans, sink, slot, wf) in enumerate(want):
        r = ys[NW + i]; fst = r >> 31; via = (r >> 30) & 1; got = r & 255; clk = (r >> 8) & 0xFFFF
        ok = ys[i] == ans and got == sink and via == (1 if kind == 'job' else 0); bad += not ok
        print('word %d id %d %s: delivered %08x want %08x (input %08x), arrived at %d (want %d), via S-Core %d, first %d, %d clocks  %s' % (i, w >> 28, kind, ys[i], ans, w, got, sink, via, fst, clk, 'ok' if ok else 'NOT OK'))
bad += bad_extra; print('WFSENS4 SIM table %s: %s (%d words)' % (TABLE + '/' + TAG, 'PASS' if not bad else 'FAIL', NW)); sys.exit(1 if bad else 0)
