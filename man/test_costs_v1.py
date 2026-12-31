#!/usr/bin/env python3
"""test_costs_v1.py: are the sizes of the blocks good for anything? Against whole builds: what the tools said of rw1 to rw4 (placed for the Tang) and of wfstk4 (Vivado, Kintex); and the rule for wirefabs against each measured one that was left out."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import costs_v1 as C
bad = 0
def say(ok, t): global bad; bad += not ok; print("  %-5s %s" % ("ok" if ok else "WRONG", t))
PARTS = dict(rw1="modbus_in nmea_out uart_rx monitor_rw1", rw2="modbus_in modbus_ask uart_rx monitor_rw2", rw3="gps_in uart_rx monitor_rw1", rw4="modbus_in modbus_ask gps_in 2xuart_rx two_in monitor_rw4")
BOARD = dict(rw1=(2457, 1276), rw2=(2202, 1233), rw3=(3328, 1685), rw4=(4292, 2256))     # nextpnr, the files that ran on the board
print("whole designs, measured the same way as the blocks, against the placed ones (Tang)")
for n, (l, f) in BOARD.items(): q = C.D["whole_" + n]["tang"]; e = 100 * (q["logic"] / l - 1); say(abs(e) < 3 and q["registers"] == f, "%s: %d logic against %d (%+.1f %%), %d registers against %d" % (n, q["logic"], l, e, q["registers"], f))
print("sum of the blocks and the share for what holds them together, against the whole")
for chip in ("tang", "xc7"):
    for n, p in PARTS.items():
        s = sum(C.block(x, chip)[2]["logic"] for x in p.split()); w = C.D["whole_" + n][chip]["logic"]; e = 100 * ((s + C.GLUE[chip][0]) / w - 1); say(abs(e) < 15, "%-4s %s: blocks %d, with the share %d, whole %d (%+.1f %%)" % (chip, n, s, s + C.GLUE[chip][0], w, e))
print("wirefabs: each one left out and worked out from the others")
for chip in ("tang", "xc7"):
    G = C.grids(chip); E = []
    for i, (s, g) in enumerate(G):
        R = G[:i] + G[i + 1:]
        try: f = C.solve([[a / x["logic"] for a in C.row(*t)] for t, x in R], [1.0] * len(R))
        except ZeroDivisionError: continue
        E.append((100 * (sum(a * b for a, b in zip(f, C.row(*s))) / g["logic"] - 1), s))
    w = max(E, key=lambda x: abs(x[0])); say(abs(w[0]) < 15, "%s: %d wirefabs, worst %+.1f %% (%dx%d, k%d, c%d)" % ((chip, len(E), w[0]) + w[1]))
print("the largest build so far, wfstk4: two wirefabs, S-Core, memory, tables, on the Kintex (Vivado: 73,374 LUTs)")
s = sum(C.block(x, "xc7")[2]["logic"] for x in "wirefab:16x8k19 wirefab:8x8k19 s-core:2x8x2 score_port id_front id_table split_16 split_table_16 queue_16 in_modbus_v1 in_nmea_v1".split()) + 2252; e = 100 * (s / 73374 - 1); say(abs(e) < 25, "blocks %d (%+.0f %%)" % (s, e))
print("what is refused"); T = lambda n, c="xc7": C.block(n, c)
for n, c in (("wirefab:32x32", "xc7"), ("wirefab:4x4k19", "tang"), ("s-core:2x8", "tang"), ("nonsense", "tang")):
    try: T(n, c); say(False, n + " was taken")
    except SystemExit as x: say(True, "%s: %s" % (n, str(x)[:90]))
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))
