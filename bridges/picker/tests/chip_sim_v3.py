#!/usr/bin/env python3
"""chip_sim_v3.py SPEC.json [n]: the card script (card/design_card_v3.py) against the whole chip of a generated design, at the real clock and speeds (Verilator 5, C++ compiler), through a simulated JTAG cable. From build brg4."""
import os, subprocess, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, "..")
CORE = os.environ.setdefault("CORE", next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")); D = tempfile.mkdtemp(prefix="pickchip_")
sys.path.insert(0, B); import json, gen_bridge_v3 as G
SPEC = sys.argv[1]; d = G.Design(json.load(open(SPEC))); d.write(os.path.join(D, "src"))
F = [os.path.join(H, "bscane2_dpi_v1.v"), os.path.join(CORE, "fpga/jtag_link_v2.v")] + [os.path.join(B, "blocks", f) for f in d.files()] + [os.path.join(D, "src", "%s_%s.v" % (d.name, x)) for x in ("bridge", "bench", "top")]
subprocess.run(["verilator", "-DTOP=%s_top" % d.name, "--cc", "--exe", "--build", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O2", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "simtop", "--Mdir", D] + F + [os.path.join(H, "sim_main_v1.cpp")], check=True, stdout=subprocess.DEVNULL)
p = subprocess.Popen([os.path.join(D, "Vsimtop")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); clk = [0]
def ask(s): p.stdin.write(s + "\n"); p.stdin.flush(); return p.stdout.readline().strip()
def clocks(n): r = ask("t %d" % n).split(); clk[0] = int(r[1]); return int(r[0])
clocks(1000)
class Cable:
    tap = "sim"
    def __init__(s, *a): s.ch = 0
    def cmd(s, c): s.ch = {0x23: 4}[int(c.split()[-1], 16)]; return ""
    def scan(s, width, value): clocks(20000); return int(ask("s %d %d %x" % (s.ch, width, value)), 16)      # 20,000 clocks = 0.4 ms between scans, longer than the line's pause
    def close(s): pass
sys.path.insert(0, CORE); import jtagport_v3 as jp; jp.FastOpenOcdScanner = Cable
t0 = time.time(); real = time.time; time.time = lambda: 1.8e9 + clk[0] / 50e6; time.sleep = lambda s: clocks(max(1, int(s * 50e6)))
sys.path.insert(0, os.path.join(B, "card")); import design_card_v3 as X
rc = X.X.main(); led = clocks(100000); print("(%d million clocks simulated in %.0f s, led 2 %s)" % (clk[0] // 1000000, real() - t0, "on" if led >> 2 else "off")); p.stdin.write("q\n"); p.stdin.flush(); sys.exit(rc)
