#!/usr/bin/env python3
"""test_join_v1.py: wf_two_in_v1 alone, both sides rushing at random; then with planted faults, which must be noticed."""
import os, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); V = open(H + "/../rtl/wf_two_in_v1.v").read(); bad = 0
def run(a=None, b=None):
    D = tempfile.mkdtemp(prefix="rw4j_"); s = V
    if a: assert s.count(a) == 1, a; s = s.replace(a, b)
    open(D + "/wf_two_in_v1.v", "w").write(s); r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "--top-module", "wf_two_in_v1", "-Mdir", D + "/o", D + "/wf_two_in_v1.v", H + "/join_main_v1.cpp"], capture_output=True, text=True); assert not r.returncode, r.stderr[-900:]
    r = subprocess.run([D + "/o/Vwf_two_in_v1"], capture_output=True, text=True); return r.returncode, r.stdout.strip()
c, t = run(); bad += c; print(("right  " if not c else "WRONG  ") + t)
for n, a, b in (("a word of A is lost while others wait", "wire in = !full && (a_v || b_v)", "wire in = !full && ((a_v && !q_v) || (b_v && !a_v))"), ("B is told it went in when A went", "!full && !a_v && b_v", "!full && b_v"), ("full is seen one word late", "== 5'd16)", "== 5'd17)"), ("losses are not counted", "if (a_v && full)", "if (1'b0)")): c, t = run(a, b); bad += not c; print(("right  " if c else "WRONG  ") + "noticed: %s (%s)" % (n, t.split(", ")[-1]))
print("JOIN %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
