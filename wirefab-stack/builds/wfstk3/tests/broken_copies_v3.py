#!/usr/bin/env python3
"""broken_copies_v3.py: the chip of wfstk3 with one planted fault each; the card script (tests/chip_sim_v3.py --n 1; the flood part is always in it) must fail on every one. With numbers: only these faults. About ten minutes each."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(H, "../../.."); bad = 0
E = "build/gen_stack_v3.py"; P = "rtl/wf_score_port_v1.v"; XM = "rtl/xmem_unit_v2.v"
F = [("answers of the S-Core enter last", E, [("assign ans_r = room[0]; wire ent_r = far && !ans_v; wire pc_take = pc_v && !ent_v && !ans_v && far;", "assign ans_r = room[0] && !ent_v && !pc_v; wire ent_r = far; wire pc_take = pc_v && !ent_v && far;"), (".wr(ans_v ? room[0] : far && (ent_v || pc_v)), .wd(ans_v ? ans_w : ent_v ? ent_w : pc_w)", ".wr(ent_v || pc_v ? far : room[0] && ans_v), .wd(ent_v ? ent_w : pc_v ? pc_w : ans_w)")], 1), ("no place is kept free for answers", E, [("#(.KEEP(2)) joint0", "#(.KEEP(0)) joint0")], 1), ("only one place is kept free for answers", E, [("#(.KEEP(2)) joint0", "#(.KEEP(1)) joint0")], 1),
     ("group and channel of an answer changed over", P, [("{q_entry[3:0], q_entry[7:4], sh[23:0]}", "{q_entry[7:4], q_entry[3:0], sh[23:0]}")], 1), ("the queue of the S-Core says there is always room", E, [(" && sc_room", " && 1'b1")], 1), ("rest is reported while the S-Core works", E, [("&& !pc_v && !sc_active;", "&& !pc_v;")], 1),
     ("the memory hears the first wirefab only", XM, [("for (i = 0; i < N; i = i + 1) if (iv[i])", "for (i = 0; i < 1; i = i + 1) if (iv[i])")], 1), ("the memory goes by the channel only", XM, [("wire [7:0] nm = {x[27:24], x[31:28]};", "wire [7:0] nm = {4'd15, x[31:28]};")], 1)]
def one(a):
    name, f, R, n = a; D = tempfile.mkdtemp(prefix="brk_"); B = os.path.join(D, "wirefab-stack/builds/wfstk3"); shutil.copytree(os.path.join(H, ".."), B, ignore=shutil.ignore_patterns("__pycache__", "vivado_out*")); [shutil.copytree(os.path.join(H, "../..", q), os.path.join(D, "wirefab-stack/builds", q)) for q in ("wfstk1", "wfstk2")]; [os.symlink(os.path.abspath(os.path.join(SRC, "..", q)), os.path.join(D, q)) for q in ("gps-chain", "bridges", "sensorpack", "explorable-memory")]; p = os.path.join(B, f); s = open(p).read()
    for x, y in R:
        if s.count(x) != 1: print("fault does not fit: %s (%d)" % (name, s.count(x))); return 1
        s = s.replace(x, y)
    open(p, "w").write(s); e = ""
    if f == E:                                                                   # the fault must be in the Verilog too (once a cached generator had been used: the copy was a good one)
        T = [subprocess.run([sys.executable, os.path.join(q, E), os.path.join(q, "build/wfstk3.json"), os.path.join(D, o)], capture_output=True) and open(os.path.join(D, o, "wfstk3_top.v")).read() for q, o in ((os.path.join(H, ".."), "good"), (B, "bad"))]
        if T[0] == T[1]: print("the fault is not in the Verilog: %s" % name); return 1
    try: r = subprocess.run([sys.executable, "-u", os.path.join(B, "tests/chip_sim_v3.py"), "--n", str(n)], capture_output=True, text=True, timeout=3600); L = [l for l in r.stdout.split("\n") if l.startswith("FAIL")]; at = ([l.strip()[:44].strip() for l in r.stdout.split("\n") if l[2:4] == ". "] or ["the start"])[-1]; e = (r.stdout + r.stderr)[-200:].replace('\n', ' | ')
    except subprocess.TimeoutExpired as x: L = []; e = "no end in 60 minutes; it got to: " + ([l for l in (x.stdout or b"").decode("utf-8", "replace").split("\n") if l.strip()] or ["nothing"])[-1][:120]
    print("fault: %-58s %s" % (name, "noticed after '" + at + "': " + L[0][:130] if L else "NOT NOTICED " + e), flush=True); shutil.rmtree(D, ignore_errors=True); return not L
only = [int(x) for x in sys.argv[1:]]; bad = sum(ThreadPoolExecutor(2).map(one, [f for i, f in enumerate(F, 1) if not only or i in only]))
print("BROKEN COPIES %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
