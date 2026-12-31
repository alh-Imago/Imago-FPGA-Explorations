#!/usr/bin/env python3
"""sweep_v1.py: two designs (one Modbus line of 3 readings; rw4's two lines) made for every card that gen_lines_v2.py takes, built and placed where the open tools can (packing for Lattice is played if icepack or ecppack is not here). Writes front/CARDS.md and front/lattice_sizes.json (logic cells the tools counted on iCE40 and ECP5)."""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from shutil import which, rmtree
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/.."); import gen_lines_v2 as G; M = G.man_v1; T = tempfile.mkdtemp(prefix="fs_"); os.makedirs(T + "/pack")
for x in ("icepack", "ecppack"):
    if not which(x): open(T + "/pack/" + x, "w").write('#!/bin/sh\n[ -s "$1" ] && cp "$1" "$2"\n'); os.chmod(T + "/pack/" + x, 0o755)
ONE = dict(name="one", lines=[dict(protocol="modbus", baud=19200, readings=[dict(name="a", address=1, register=0), dict(name="b", address=1, register=1), dict(name="c", address=2, register=4, registers=2)])]); TWO = dict(name="two", lines=[json.load(open(H + "/../designs/two_lines.json"))["lines"][0], dict(protocol="gps", name="gps")]); TWO["lines"][0].pop("pins")
def one(a):
    k, D = a; o = T + "/%s_%s" % (k, D["name"])
    try: d, size, out = G.make(dict(D, board=k), o)
    except G.No as e: return k, D["name"], "no: " + str(e).split("\n")[0], None
    b = M.card(k); f = b["pinfile"]["format"]
    if f not in ("cst", "pcf", "lpf"): rmtree(o); return k, D["name"], "written for " + ("Vivado" if f == "xdc" else "Quartus"), None
    r = subprocess.run(["bash", o + "/build.sh"], capture_output=True, text=True, env=dict(os.environ, PATH=os.environ["PATH"] + ":" + T + "/pack")); n = re.search(r"(?:ICESTORM_LC|TRELLIS_COMB|LUT4):\s*(\d+)/\s*(\d+)", r.stdout); q = [float(x) for x in re.findall(r"([\d.]+) MHz \(PASS", r.stdout)]; log = open(o + "/out/pnr.log").read() if os.path.exists(o + "/out/pnr.log") else ""; rmtree(o)
    if r.returncode == 0 and q: return k, D["name"], "built: %s of %s cells, %.0f MHz" % (n[1], n[2], min(q)), (f, int(n[1]))
    u = re.findall(r"(?:ICESTORM_LC|TRELLIS_COMB|LUT4):\s*(\d+)/\s*(\d+)", log); e = next((x for x in log.splitlines() if x.startswith("ERROR")), re.sub(r"\s+", " ", r.stdout + r.stderr)[-160:])
    why = "too big for it (%s of %s cells)" % u[-1] if u and int(u[-1][0]) > 0.95 * int(u[-1][1]) else "timing missed (%s MHz)" % e.split(": ")[2].split()[0] if "(FAIL" in e else e[:160]
    return k, D["name"], "not built: " + why.replace("|", "/"), None
B = [k for k in list(M.things()) + list(M.library()) if (b := M.card(k))["kind"] == "fpga board" and not G.why_not(b)]
with ThreadPoolExecutor(os.cpu_count()) as X: R = list(X.map(one, [(k, D) for k in B for D in (ONE, TWO)]))
t = {}; [t.setdefault(k, {}).__setitem__(n, w) for k, n, w, _ in R]; s = {}; [s.setdefault("%s_%s" % (q[0], n), []).append(q[1]) for k, n, w, q in R if q]
[print(k, v) for k, v in t.items() if any("not built" in x or x.startswith("no:") for x in v.values())]; print(len(t), "cards", {k: (min(v), max(v), len(v)) for k, v in s.items()})
open(H + "/../CARDS.md", "w").write("# Cards the lines generator can build for\n\nWritten by `front/tests/sweep_v1.py`. `one`: a Modbus line with three readings. `two`: what build rw4 is, four Modbus readings and a GPS. Built means placed and in time with the open tools. **Run on the board: only the Tang Nano 20K.** Every card but ours is described from published files, not tried by us.\n\n| card | one | two |\n|---|---|---|\n" + "".join("| %s | %s | %s |\n" % (k, v["one"], v["two"]) for k, v in t.items()))
json.dump({k: dict(least=min(v), most=max(v), cards=len(v)) for k, v in s.items()}, open(H + "/../lattice_sizes.json", "w"), indent=1); rmtree(T)
