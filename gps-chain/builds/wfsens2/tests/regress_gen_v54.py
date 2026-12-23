#!/usr/bin/env python3
"""regress_gen_v54.py (build wfsens2): gen_grid_v54.py must write exactly the same board_top_wfgrid.v as the core repository's gen_grid_v53.py for --rsel 2, 3 and 4 (the option sets of the proven builds), and a different one only for --rsel 5.
Run: python3 regress_gen_v54.py   (CORE=... if the core repository is not at ~/Imago-Unicell-score)"""
import os, sys, subprocess, tempfile, filecmp
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..', 'build')
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p)); TANG = os.path.join(CORE, 'wirefab', 'tang')
W, H = 16, 8; SINK = [49, 51, 53, 55, 57, 59, 61, 63, 80, 82, 84, 86, 88, 90, 92, 94]
KINDS = ''.join('S' if c in (0, 2, 16, 9) else 'K' if c in (113, 127, 10) or c in SINK else 'W' for c in range(W * H))
COMMON = ['--w', '16', '--h', '8', '--ports', '113,16', '--ports2', '10,9', '--loop', '0', '--loopclk', '--rmem', '0x10', '--scret', '--hold', '--routes', '--stream', '--sharedbuf', '--tol', '--anysink', '--idcell', '--watch', '40', '--auto', '--sel', '--kinds', KINDS]
def gen(script, rsel, tag, cwd):
    out = tempfile.mkdtemp(prefix='g_' + tag); subprocess.run([sys.executable, script, '--out', out, '--name', 'reg', '--rsel', str(rsel)] + (['--ram10'] if rsel > 2 else []) + COMMON, check=True, capture_output=True, cwd=cwd); return os.path.join(out, 'board_top_wfgrid.v')
bad = 0
for rsel in (2, 3, 4):
    a = gen(os.path.join(TANG, 'gen_grid_v53.py'), rsel, 'a', TANG); b = gen(os.path.join(B, 'gen_grid_v54.py'), rsel, 'b', B)
    same = filecmp.cmp(a, b, shallow=False); bad += not same; print('--rsel %d: v53 and v54 grid files %s (%d bytes)' % (rsel, 'IDENTICAL' if same else 'DIFFER', os.path.getsize(a)))
b5 = gen(os.path.join(B, 'gen_grid_v54.py'), 5, 'c', B); a4 = gen(os.path.join(B, 'gen_grid_v54.py'), 4, 'd', B)
d5 = not filecmp.cmp(b5, a4, shallow=False); print('--rsel 5 grid differs from --rsel 4: %s; DSELW 5 in the file: %s' % (d5, 'DSELW = 5' in open(b5).read())); bad += not d5
try:
    subprocess.run([sys.executable, os.path.join(B, 'gen_grid_v54.py'), '--out', tempfile.mkdtemp(), '--rsel', '6', '--ram10'] + COMMON, check=True, capture_output=True, cwd=B); print('--rsel 6 was ACCEPTED (should be refused)'); bad += 1
except subprocess.CalledProcessError: print('--rsel 6 refused, as intended')
print('GEN V54 REGRESSION: %s' % ('PASS' if not bad else 'FAIL')); sys.exit(1 if bad else 0)
