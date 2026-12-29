#!/usr/bin/env python3
"""broken_copies_v1.py: chips of two joined wirefabs with one planted fault each; the card script (tests/chip_sim_v1.py --n 40) must fail on every one. About four minutes each."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(H, "../../.."); bad = 0
F = [("the first wirefab looks at the channel, not at the group", "build/gen_stack_v1.py", '% ((bool(J),)', '% ((False,)'), ("the joint says there is always room", "rtl/wf_joint_v1.v", "assign room = (n < (1 << AW) - 1);", "assign room = 1'b1;"),
     ("a word that failed is passed on as good", "build/live_grid_v1.py", "lv_bad <= a_bad; lv_ow <= a_bad ? h_lw : h_w;", "lv_bad <= 1'b0; lv_ow <= h_w;"), ("the live word is taken from the uploaded list", "build/live_grid_v1.py", "h_wd <= h_live ? h_lw : sx_wq;", "h_wd <= sx_wq;"),
     ("the joint hangs on another out", "build/gen_stack_v1.py", '" || ".join("at_[%d:%d] == 8\'d%s" % (8*p+7, 8*p, k) for _, k in src)', '" || ".join("at_[%d:%d] == 8\'d%s" % (8*p+7, 8*p, int(k) - 2) for _, k in src)')]
def one(a):
    name, f, x, y = a; D = tempfile.mkdtemp(prefix="brk_"); B = os.path.join(D, "wirefab-stack/builds/wfstk1"); shutil.copytree(os.path.join(H, ".."), B); os.symlink(os.path.abspath(os.path.join(SRC, "..", "gps-chain")), os.path.join(D, "gps-chain")); p = os.path.join(B, f); s = open(p).read()
    if s.count(x) != 1: print("fault does not fit: %s (%d)" % (name, s.count(x))); return 1
    open(p, "w").write(s.replace(x, y)); e = ""
    try: r = subprocess.run([sys.executable, os.path.join(B, "tests/chip_sim_v1.py"), "--n", "40"], capture_output=True, text=True, timeout=1500); L = [l for l in r.stdout.split("\n") if l.startswith("FAIL")]; e = (r.stdout + r.stderr)[-200:]
    except subprocess.TimeoutExpired: L = []; e = "no end in 25 minutes"
    print("fault: %-58s %s" % (name, "noticed: " + L[0][:130] if L else "NOT NOTICED " + e), flush=True); shutil.rmtree(D, ignore_errors=True); return not L
bad = sum(ThreadPoolExecutor(3).map(one, F))
print("BROKEN COPIES %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
