#!/usr/bin/env python3
"""score_costs_v1.py: writes man/costs/s-core.json: the sizes of the S-Core as Vivado built it on the Kintex card, read from the core project (s-core/builds_measured_v1.json, lines hr, hs, ht), and a rule fitted to them. Needs numpy and the core project beside this one (or CORE=.../s-core).
A build is blocks x slices, u = lanes of its units, n = units a block. The figures hold the way to the PC over JTAG as well."""
import json, os, re, subprocess
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); CORE = next(p for p in (os.environ.get("CORE", ""), os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if p and os.path.isdir(p))
B = []
for k, v in json.load(open(CORE + "/builds_measured_v1.json")).items():
    m = re.match(r"(hr|hs|ht)(\d+)s(\d+)u(\d+)n(\d+)i(\d+)", k)
    if m and v.get("registers"): b, s, u, n = map(int, m.groups()[1:5]); B.append(dict(build=k, blocks=b, slices=s, lanes=u, units=n, logic=v["luts"], registers=v["registers"], multipliers=v.get("dsp"), block_ram=v.get("bram_tiles"), minutes=v["build_minutes"], on_card="run on the card" in v["card"] or "correct" in v["card"]))
X = np.array([[1, x["blocks"], x["blocks"] * x["slices"], x["blocks"] * (x["units"] - 1), x["blocks"] * x["slices"] * (x["units"] - 1)] for x in B], float); rule = {}
for q in ("logic", "registers"):
    y = np.array([x[q] for x in B], float); c = np.linalg.lstsq(X / y[:, None], np.ones(len(B)), rcond=None)[0]; rule[q] = dict(base=round(c[0]), block=round(c[1]), slice=round(c[2]), more_unit=round(c[3]), more_unit_slice=round(c[4]), worst_percent=round(float(abs(X @ c / y - 1).max() * 100), 1))
t = json.dumps(dict(note="written by man/gen/score_costs_v1.py from the core project, s-core/builds_measured_v1.json", commit=subprocess.run(["git", "-C", CORE, "log", "-1", "--format=%h", "--", "builds_measured_v1.json"], capture_output=True, text=True).stdout.strip(), chip="Kintex-7 480T, Vivado, 50 MHz, timing met", rule=rule, rule_reads="base + blocks x (block + slices x slice + (units - 1) x (more_unit + slices x more_unit_slice))", builds=B), indent=1)
open(H + "/../costs/s-core.json", "w").write(re.sub(r'\{\n\s+"(build|base)"[^{}]*\}', lambda m: re.sub(r"\s*\n\s*", " ", m[0]), t) + "\n"); print(len(B), "builds;", rule)
