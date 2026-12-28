#!/usr/bin/env python3
"""chip_sim_v1.py: the card script (card/xmem6_card_v1.py) against the WHOLE chip top wfk7_fused_top_v17 with the real grid and S-Core, compiled with Verilator,
through a simulated JTAG cable. Arguments are passed on (--n, --table, --by-word, --show). Needs Verilator 5 and a C++ compiler. CORE = the core repository's s-core folder.
Shortened in the simulation: the grid's serial speed (CPB 16 instead of 434) and the memory's tick (TICK 400 clocks instead of 50,000). BUILD=DIR keeps and reuses the compiled chip."""
import os, subprocess, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); WS4 = os.path.normpath(os.path.join(B, "../../../gps-chain/builds/wfsens4"))
CORE = os.environ.setdefault("CORE", next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), ""))
D = os.environ.get("BUILD") or tempfile.mkdtemp(prefix="xmem6_"); os.makedirs(D, exist_ok=True); EXE = os.path.join(D, "obj", "Vsimtop"); CPB = 16
R = lambda *a: os.path.join(CORE, *a)
if not os.path.exists(EXE):
    subprocess.check_call(["sh", os.path.join(B, "build", "make_grid_v1.sh"), os.path.join(D, "grid")])
    WR = "wf_ram_v1 wf_ram_v2 wf_hdr_eng_v1 wf_mut2_v10 wf_mut2_v12 wf_mut2_v13 wf_bram_v1 wf_mut2_v21 wf_mut2_v22 wf_mut2_v23 wf_mut2_v24 wf_mut2_v25 wf_mut2_v26 wf_mut2_v27 wf_cell_v12 wf_srcp_v3 wf_sinkp_v5 wf_mut2_v20 wf_cell_v9 wf_srcp_v2 wf_sinkp_v4 wf_sinkp_v2 wf_mut2_v11 wf_cell_v7 wf_func_v5 wf_cell_v5 wf_cell_v4 wf_func_v4 wf_nodes_v4".split()
    F = [R("wirefab", "rtl", f + ".v") for f in WR] + [os.path.join(D, "grid", f) for f in ("board_top_wfgrid.v", "board_uart_rx.v", "board_uart_tx.v")] + [R("fpga", "jtag_link_v2.v"), R("wirefab", "k7", "wfk7_bridge_v2.v")]
    F += [R(f) for f in "uc_core_v2w.v sc_sys_v30.v fit_search_tree_v2.v uc_unity32.v uc_unitm32.v".split()] + [R("fpga", f) for f in "host_bridge_v13.v blk_rd_v2.v blk_cmd_v1.v farram_bram_v2.v far_copy.v batch_seq_v2.v far_arb.v sc_block_v11.v".split()]
    F += [os.path.join(WS4, f) for f in ("rtl/wf_sc_adapter_v5.v", "build/sc_top_k7_fused_v6.v", "rtl/wf_id_front_v4.v", "rtl/wf_idtable_link_v1.v", "rtl/wf_idtable_v2.v")] + [os.path.join(B, f) for f in ("rtl/xmem_store_v3.v", "rtl/xmem_live_v5.v", "rtl/xmem_unit_v1.v", "build/wfk7_fused_top_v17.v")]
    subprocess.check_call(["verilator", "--cc", "--exe", "--build", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O2", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-MULTIDRIVEN", "--top-module", "simtop", "--Mdir", os.path.join(D, "obj"),
        "-I" + os.path.join(D, "grid"), "-I" + R("wirefab", "rtl"), os.path.join(H, "bscane2_dpi_v1.v")] + F + [os.path.join(H, "sim_main_v1.cpp")])
p = subprocess.Popen([EXE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); clk = [0]
def ask(s): p.stdin.write(s + "\n"); p.stdin.flush(); return p.stdout.readline().strip()
def clocks(n): r = ask("t %d" % n).split(); clk[0] = int(r[1]); return int(r[0])
clocks(200000)
class Cable:                                                # stands in for jtagport_v3.FastOpenOcdScanner
    tap = "sim"; CH = {0x02: 1, 0x03: 2, 0x22: 3, 0x23: 4}
    def __init__(s, *a): s.ch = 1
    def cmd(s, c): s.ch = s.CH[int(c.split()[-1], 16)]; return ""
    def scan(s, width, value): clk[0] += 10 * width + 51; return int(ask("s %d %d %x" % (s.ch, width, value)), 16)
    def close(s): pass
sys.path.insert(0, R()); import jtagport_v3 as jp; jp.FastOpenOcdScanner = Cable
t0 = time.time(); real_time = time.time; time.time = lambda: 1.8e9 + clk[0] / 2.5e6; time.sleep = lambda s: clocks(max(1, min(int(s * 2.5e6), 40000)))    # the script's clock follows the simulated chip
sys.path.insert(0, os.path.join(B, "card")); import xmem6_card_v1 as X
rc = X.main(); led = clocks(10); print("(%d clocks simulated in %.0f s, leds %d%d%d)" % (clk[0], real_time() - t0, led >> 2 & 1, led >> 1 & 1, led & 1)); ask("t 1"); p.stdin.write("q\n"); p.stdin.flush(); sys.exit(rc)
