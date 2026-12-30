#!/usr/bin/env python3
"""test_builder_v1.py: builder_v1.py with stand-ins for Vivado and nix that write down how they were called. What matters most: nothing is loaded unless THIS version met timing."""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(prefix="bld_"); os.environ["PICKER_DATA"] = D + "/data"; sys.path[:0] = [HERE, HERE + "/live"]
import steps_v1 as ST, links_v2 as L
c = json.load(open(ST.STACK + "/build/wfstk2.json")); c["name"] = "tstbuild"; spec = D + "/spec.json"; json.dump(c, open(spec, "w")); st = L.S2.Stack(c); out = ST.out("tstbuild"); bad = 0; os.mkdir(D + "/bin")
open(D + "/settings64.sh", "w").write("export PATH=%s/bin:$PATH\n" % D)
open(D + "/bin/vivado", "w").write('''#!/usr/bin/env python3
import os, sys
src, name = sys.argv[-2:]; o = %r; m = open(src + "/mark.txt").read().strip(); open(%r, "a").write("vivado\\n"); k = os.environ["KIND"]; os.makedirs(o, exist_ok=True); assert os.path.exists(src + "/tstbuild_top.v")
if k == "crash": sys.exit(1)
w = {"met": "1.2", "late": "-0.4", "nan": "x", "old": "1.2", "nobit": "1.2"}[k]
open(o + "/timing_result.txt", "w").write("WNS %%s WHS 0.02 UNROUTED 0 MARK %%s\\n" %% (w, "0" * 16 if k == "old" else m))
if k in ("met", "old"): open(o + "/" + name + ".bit", "w").write("bits")
''' % (out, D + "/calls"))
open(D + "/bin/nix", "w").write('#!/usr/bin/env python3\nimport os, sys\nopen(%r, "a").write(" ".join(os.path.basename(x) for x in sys.argv[2:]) + "\\n"); a = " ".join(sys.argv); sys.exit(int(any(q and q in a for q in [os.environ.get("BREAK", "")])))\n' % (D + "/calls"))
for x in ("vivado", "nix"): os.chmod(D + "/bin/" + x, 0o755)
def go(*a, kind="met", brk="", settings=D + "/settings64.sh"):
    open(D + "/calls", "w").close(); r = subprocess.run([sys.executable, HERE + "/builder_v1.py", spec, *a], capture_output=True, text=True, env=dict(os.environ, KIND=kind, BREAK=brk, VIVADO_SETTINGS=settings, PATH=D + "/bin:" + os.environ["PATH"])); return r.returncode, [l.split()[2] if "nixpkgs" in l else l for l in open(D + "/calls").read().split("\n") if l], r.stdout + r.stderr, open(D + "/calls").read()
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-68s %s" % (name, "right" if ok else "WRONG " + str(more)[-600:]), flush=True)
try:
    LOAD, PAGE, TEST = "openFPGALoader", "live_v3.py", "wfstk2_card_v1.py"
    r = go(kind="late"); ck("timing not met: stops, nothing loaded", r[0] == 1 and "nix" not in r[2].split("STOPPED")[0] and LOAD not in r[3] and "TIMING IS NOT MET" in r[2], r)
    r = go(kind="crash"); ck("Vivado ends with a fault: nothing loaded", r[0] == 1 and LOAD not in r[3] and "did not come to an end" in r[2], r)
    r = go(kind="nan"); ck("no figures: nothing loaded", r[0] == 1 and LOAD not in r[3], r); r = go(kind="old"); ck("result of another version: nothing loaded", r[0] == 1 and LOAD not in r[3], r); r = go(kind="nobit"); ck("figures but no bitstream: nothing loaded", r[0] == 1 and LOAD not in r[3], r)
    r = go(settings="/nowhere"); ck("no Vivado: says so", r[0] == 1 and "mounted" in r[2] and LOAD not in r[3], r)
    r = go(); ck("timing met: built, loaded, page opened, in this order", r[0] == 0 and r[3].split("\n")[0] == "vivado" and r[3].index(LOAD) < r[3].index(PAGE) and "--card" in r[3], r); ck("loads by cable into SRAM only", "-c ft232 tstbuild.bit" in r[3] and "flash" not in r[3] and " -f" not in r[3], r[3])
    r = go("--test"); ck("the second time it is not built again; test before the page", r[0] == 0 and "vivado" not in r[3] and r[3].index(LOAD) < r[3].index(TEST) < r[3].index(PAGE), r)
    r = go("--test", brk=TEST); ck("card test fails: the page does not open", r[0] == 1 and PAGE not in r[3], r); r = go(brk=LOAD); ck("loading fails: stops", r[0] == 1 and PAGE not in r[3], r); r = go("--again", "--no-load"); ck("--again --no-load", r[0] == 0 and r[3] == "vivado\n", r)
    c["in"][0]["baud"] = 460800; json.dump(c, open(spec, "w")); r = go(kind="late"); ck("changed description: built anew, the old bitstream is not loaded", r[0] == 1 and "vivado" in r[3] and LOAD not in r[3] and not os.path.exists(out + "/tstbuild.bit"), r)
    c["routes"][0]["to"] = "plant"; json.dump(c, open(spec, "w")); r = go(); ck("impossible description: refused before anything runs", r[0] == 1 and r[3] == "" and "not possible" in r[2], r)
finally: shutil.rmtree(out, ignore_errors=True); shutil.rmtree(D)
print("BUILDER %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
