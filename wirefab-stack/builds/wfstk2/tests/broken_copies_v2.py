#!/usr/bin/env python3
"""broken_copies_v2.py: the chip of wfstk2 with one planted fault each; the card script (tests/chip_sim_v2.py --n 6) must fail on every one. With numbers: only these faults. About four minutes each."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(H, "../../.."); bad = 0
F = [("group and channel changed over at the merge", "rtl/brg_merge_v2.v", "ow <= {e[3:0], e[7:4], w[23:0]};", "ow <= {e[7:4], e[3:0], w[23:0]};"), ("reports name the wrong buffer", "rtl/brg_evmux_v1.v", "{s[1], 1'b0, s[0], 5'd0}", "{s[1], 1'b0, 1'b0, 5'd0}"),
     ("every buffer takes every entry of the out list", "build/gen_stack_v2.py", "&& d[12:11] == 2'd%d)", "&& 2'd%d < 4)"), ("a word of the PC is dropped when a line is first", "build/gen_stack_v2.py", "wire pc_take = pc_v && !ent_v && room[0];", "wire pc_take = pc_v && room[0];"), ("a line hangs on the wrong outs", "build/gen_stack_v2.py", 'st[j]["sinks"][x]) for x in q]', 'st[j]["sinks"][x ^ 8]) for x in q]')]
def one(a):
    name, f, x, y = a; D = tempfile.mkdtemp(prefix="brk_"); B = os.path.join(D, "wirefab-stack/builds/wfstk2"); shutil.copytree(os.path.join(H, ".."), B); shutil.copytree(os.path.join(H, "../../wfstk1"), os.path.join(D, "wirefab-stack/builds/wfstk1")); [os.symlink(os.path.abspath(os.path.join(SRC, "..", q)), os.path.join(D, q)) for q in ("gps-chain", "bridges", "sensorpack")]; p = os.path.join(B, f); s = open(p).read()
    if s.count(x) != 1: print("fault does not fit: %s (%d)" % (name, s.count(x))); return 1
    open(p, "w").write(s.replace(x, y)); e = ""
    try: r = subprocess.run([sys.executable, os.path.join(B, "tests/chip_sim_v2.py"), "--n", "6"], capture_output=True, text=True, timeout=1500); L = [l for l in r.stdout.split("\n") if l.startswith("FAIL")]; e = (r.stdout + r.stderr)[-200:]
    except subprocess.TimeoutExpired: L = []; e = "no end in 25 minutes"
    print("fault: %-58s %s" % (name, "noticed: " + L[0][:130] if L else "NOT NOTICED " + e), flush=True); shutil.rmtree(D, ignore_errors=True); return not L
only = [int(x) for x in sys.argv[1:]]; bad = sum(ThreadPoolExecutor(2).map(one, [f for i, f in enumerate(F, 1) if not only or i in only]))
print("BROKEN COPIES %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
