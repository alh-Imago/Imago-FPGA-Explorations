#!/usr/bin/env python3
"""sweep_v1.py [WORD]: makes the kit of every gathered card and, where the open tools can build it (Gowin, iCE40, ECP5), builds and places its first project. What packs the last file for Lattice (icepack, ecppack) is played if it is not here. Writes SWEEP.md into man/cards."""
import collections, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from shutil import which, rmtree
H = os.path.normpath(os.path.dirname(os.path.abspath(__file__)) + "/../.."); sys.path.insert(0, H); import kit_v1 as K, man_v1 as M
T = tempfile.mkdtemp(prefix="sweep_"); os.makedirs(T + "/pack")
for x in ("icepack", "ecppack"):
    if not which(x): open(T + "/pack/" + x, "w").write('#!/bin/sh\n[ -s "$1" ] && cp "$1" "$2"\n'); os.chmod(T + "/pack/" + x, 0o755)
def one(k):
    try: s, out, F, why = K.make(k, T + "/" + k)
    except (Exception, SystemExit) as e: return k, "no kit: " + repr(e)[:150], ""
    f = (s.b.get("pinfile") or {}).get("format"); part = s.b["chip"]["part"]
    if "build.sh" not in F: rmtree(out); return k, "description only: " + why, part
    if f not in ("cst", "pcf", "lpf"): rmtree(out); return k, "written for " + ("Vivado" if f == "xdc" else "Quartus") + ", not built here", part
    r = subprocess.run(["bash", out + "/build.sh"], capture_output=True, text=True, env=dict(os.environ, PATH=os.environ["PATH"] + ":" + T + "/pack")); m = re.search(r"([\d.]+) MHz \(PASS", r.stdout); rmtree(out)
    return k, "built and placed, %s MHz" % m[1] if r.returncode == 0 and m else "NOT BUILT: " + re.sub(r"\s+", " ", (r.stdout + r.stderr))[-230:].replace("|", "/"), part
w = sys.argv[1] if len(sys.argv) > 1 else ""
with ThreadPoolExecutor(os.cpu_count()) as X: R = list(X.map(one, [k for k in M.library() if w in k]))
C = collections.Counter(re.sub(r"[,:].*", "", r[1]) for r in R); [print(*r) for r in R if r[1].startswith(("NOT", "no kit"))]; print(dict(C))
if not w: open(H + "/cards/SWEEP.md", "w").write("# What became of each gathered card\n\nWritten by `man/gen/gather/sweep_v1.py`. Built and placed means: the tools took the chip, the clock pin and the light pins. It does not mean that the card was tried.\n\n" + ", ".join("%d %s" % (n, t) for t, n in C.most_common()) + ".\n\n| card | chip | |\n|---|---|---|\n" + "".join("| %s | %s | %s |\n" % (k, p, t) for k, t, p in R))
rmtree(T)
