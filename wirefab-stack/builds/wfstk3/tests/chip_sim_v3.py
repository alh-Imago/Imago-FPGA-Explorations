#!/usr/bin/env python3
"""chip_sim_v3.py [SPEC.json] [--n N]: the card script (card/wfstk3_card_v1.py) against the whole chip of joined wirefabs with S-Core and memory (Verilator 5, C++ compiler), through a simulated JTAG cable. Only the set-up link of the grids is faster than on the card (16 clocks a bit, not 434) the memory's tick (400 clocks, not 50,000) and the S-Core's link (64 clocks between bytes, not 512). BUILD=DIR keeps the compiled chip."""
import json, os, subprocess, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); CORE = os.environ.setdefault("CORE", next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")); WS4 = os.path.join(B, "../../../gps-chain/builds/wfsens4")
sys.path[:0] = [os.path.join(B, "build"), os.path.join(B, "card")]; import gen_stack_v3 as GS, gen_stack_v1 as V1
f = [a for a in sys.argv[1:] if a.endswith(".json")]; c = json.load(open(f[0] if f else os.path.join(B, "build/wfstk3.json"))); D = os.environ.get("BUILD") or tempfile.mkdtemp(prefix="stk3_"); EXE = os.path.join(D, "obj/Vsimtop"); R = lambda *a: os.path.join(CORE, *a); t0 = time.time()
RT = "wf_ram_v1 wf_ram_v2 wf_hdr_eng_v1 wf_mut2_v10 wf_mut2_v12 wf_mut2_v13 wf_bram_v1 wf_mut2_v21 wf_mut2_v22 wf_mut2_v23 wf_mut2_v24 wf_mut2_v25 wf_mut2_v26 wf_mut2_v27 wf_cell_v12 wf_srcp_v3 wf_sinkp_v5 wf_mut2_v20 wf_cell_v9 wf_srcp_v2 wf_sinkp_v4 wf_sinkp_v2 wf_mut2_v11 wf_cell_v7 wf_func_v5 wf_cell_v5 wf_cell_v4 wf_func_v4 wf_nodes_v4".split()
def files(names, src): return [R("wirefab/rtl", x + ".v") for x in RT] + [R("wirefab/tang/wfram/board_uart_rx.v"), R("wirefab/tang/wfram/board_uart_tx.v"), R("fpga/jtag_link_v2.v"), R("wirefab/k7/wfk7_bridge_v2.v"), WS4 + "/rtl/wf_idtable_link_v1.v", WS4 + "/rtl/wf_idtable_v2.v"] + [os.path.join(B, "../wfstk1/rtl", x) for x in ("wf_id_front_v5.v", "wf_joint_v1.v", "wfstk_port_v1.v")] + [os.path.join(src, x + ".v") for x in sorted(set(names)) + [c["name"] + "_top"]]
if not os.path.exists(EXE):
    st = GS.Stack(c); names = st.write(os.path.join(D, "src")); p = subprocess.run(["verilator", "-DTOP=%s_top" % c["name"], "--cc", "--exe", "--build", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O2", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-MULTIDRIVEN", "--top-module", "simtop", "--Mdir", os.path.join(D, "obj"), "-I" + os.path.join(D, "src"), "-I" + R("wirefab/rtl"), os.path.join(H, "bscane2_dpi_v1.v")] + files(names, os.path.join(D, "src")) + st.files() + [os.path.join(D, "src", st.d.name + x) for x in ("_bridge.v", "_bench.v")] + [os.path.join(H, "sim_main_v1.cpp")], capture_output=True, text=True)
    if p.returncode: sys.exit("it does not compile:\n" + p.stderr[-3000:])
    print("compiled in %.0f s" % (time.time() - t0), flush=True)
p = subprocess.Popen([EXE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); clk = [0]
def ask(s): p.stdin.write(s + "\n"); p.stdin.flush(); return p.stdout.readline().strip()
def clocks(n): a = ask("t %d" % n).split(); clk[0] = int(a[1]); return int(a[0])
clocks(200000)
class Cable:
    tap = "sim"; CH = {0x02: 1, 0x03: 2, 0x22: 3, 0x23: 4}
    def __init__(s, *a): s.ch = 2
    def cmd(s, x): s.ch = s.CH[int(x.split()[-1], 16)]; return ""
    def scan(s, w, v): clocks(300); return int(ask("s %d %d %x" % (s.ch, w, v)), 16)
    def close(s): pass
sys.path.insert(0, CORE); import jtagport_v3 as jp; jp.FastOpenOcdScanner = Cable
real = time.time; t0 = real(); pace = [1.8e9, 0, 2e6]; time.time = lambda: pace[0] + (clk[0] - pace[1]) / pace[2]; time.sleep = lambda s: clocks(max(1, min(int(s * pace[2]), 400000)))      # while the chip is set up its clock counts for 2 MHz, so that waiting is short; then for its true 50 MHz
import wfstk3_card_v1 as X; plain = X.Lines.__init__
def start(s, *a): pace[:] = [time.time(), clk[0], 50e6]; X.W.Chip.PAUSE = 0.0001; print('(set up after %d clocks)' % clk[0], flush=True); plain(s, *a)
X.Lines.__init__ = start; X.Lines.PAUSE = 0.0001; X.Lines.LIMIT = 0.3; X.W.Chip.PAUSE = 0.002; X.W.Chip.LONG = 0.05; rc = X.main(sys.argv[1:]); led = clocks(10); print("(%d clocks simulated in %.0f s, led 2 %s)" % (clk[0], real() - t0, "on" if led >> 2 else "off")); p.kill(); sys.exit(rc)
