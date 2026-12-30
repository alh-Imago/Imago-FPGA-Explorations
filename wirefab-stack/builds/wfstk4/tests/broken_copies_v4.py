#!/usr/bin/env python3
"""broken_copies_v4.py: the chip of wfstk4 with one planted fault each; the card script (tests/chip_sim_v4.py --n 1; the flood part is always in it) must fail on every one. With numbers: only these faults. About ten minutes each."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(H, "../../.."); bad = 0
E = "build/gen_stack_v4.py"; P = "rtl/wf_split_v1.v"
F = [("answers wait for the S-Core's queue like all others", E, [("assign iv[0] = av || (bv && sc_room);", "assign iv[0] = (av || bv) && sc_room;")], 1), ("the S-Core's queue is not asked", E, [("(bv && sc_room)", "bv")], 1),
     ("an answer is never taken off its queue", E, [("pick <= av;", "pick <= 0;")], 1), ("answers are not split", E, [("splita (.clk(clk), .rst(rst), .tab(tab)", "splita (.clk(clk), .rst(rst), .tab(272'd0)")], 1),
     ("the last line of the table is not looked at", P, [("if (i == M - 1) on <= 0;", "if (i == 4) on <= 0;")], 1), ("a copy does not wait for room", P, [("(hit && room)", "hit"), ("else if (!hit || room)", "else")], 1),
     ("group and channel of a copy changed over", P, [("{t[3:0], t[7:4], h[23:0]}", "{t[7:4], t[3:0], h[23:0]}")], 1), ("rest is reported while copies wait", E, [(" && !bv && !av && !abz && !bbz;", ";")], 1)]
def one(a):
    name, f, R, n = a; D = tempfile.mkdtemp(prefix="brk_"); B = os.path.join(D, "wirefab-stack/builds/wfstk4"); shutil.copytree(os.path.join(H, ".."), B, ignore=shutil.ignore_patterns("__pycache__", "vivado_out*")); [shutil.copytree(os.path.join(H, "../..", q), os.path.join(D, "wirefab-stack/builds", q)) for q in ("wfstk1", "wfstk2", "wfstk3")]; [os.symlink(os.path.abspath(os.path.join(SRC, "..", q)), os.path.join(D, q)) for q in ("gps-chain", "bridges", "sensorpack", "explorable-memory")]; p = os.path.join(B, f); s = open(p).read()
    for x, y in R:
        if s.count(x) != 1: print("fault does not fit: %s (%d)" % (name, s.count(x))); return 1
        s = s.replace(x, y)
    open(p, "w").write(s); e = ""
    if f == E:                                                                   # the fault must be in the Verilog too (once a cached generator had been used: the copy was a good one)
        T = [subprocess.run([sys.executable, os.path.join(q, E), os.path.join(q, "build/wfstk4.json"), os.path.join(D, o)], capture_output=True) and open(os.path.join(D, o, "wfstk4_top.v")).read() for q, o in ((os.path.join(H, ".."), "good"), (B, "bad"))]
        if T[0] == T[1]: print("the fault is not in the Verilog: %s" % name); return 1
    try: r = subprocess.run([sys.executable, "-u", os.path.join(B, "tests/chip_sim_v4.py"), "--n", str(n)], capture_output=True, text=True, timeout=3600); L = [l for l in r.stdout.split("\n") if l.startswith("FAIL")]; at = ([l.strip()[:44].strip() for l in r.stdout.split("\n") if l[2:4] == ". "] or ["the start"])[-1]; e = (r.stdout + r.stderr)[-200:].replace('\n', ' | ')
    except subprocess.TimeoutExpired as x: L = []; e = "no end in 60 minutes; it got to: " + ([l for l in (x.stdout or b"").decode("utf-8", "replace").split("\n") if l.strip()] or ["nothing"])[-1][:120]
    print("fault: %-58s %s" % (name, "noticed after '" + at + "': " + L[0][:130] if L else "NOT NOTICED " + e), flush=True); shutil.rmtree(D, ignore_errors=True); return not L
only = [int(x) for x in sys.argv[1:]]; bad = sum(ThreadPoolExecutor(2).map(one, [f for i, f in enumerate(F, 1) if not only or i in only]))
print("BROKEN COPIES %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
