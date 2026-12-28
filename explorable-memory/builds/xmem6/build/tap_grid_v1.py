#!/usr/bin/env python3
"""tap_grid_v1.py: a grid folder made by gen_grid_v54.py -> a copy whose top also shows the word that arrives at a sink (ports tap_*).
Only outputs are added; nothing inside the grid is changed or loaded by more than these wires. usage: tap_grid_v1.py GRIDDIR OUTDIR"""
import os, shutil, sys
src, dst = sys.argv[1:3]; s = open(os.path.join(src, "board_top_wfgrid.v")).read()
def sub(a, b):
    global s
    if s.count(a) != 1: raise SystemExit("this is not the grid expected: %r found %d times" % (a, s.count(a)))
    s = s.replace(a, b)
if s.count("\nendmodule") != 1: raise SystemExit("expected one module in the grid file")
sub("output wire ad_run_start, input wire ad_res_i);", """output wire ad_run_start, input wire ad_res_i,
    output wire tap_clr, output wire tap_vld, output wire tap_bit, output wire tap_tail, output wire [7:0] tap_cell, output wire [7:0] tap_src,      // xmem6: the stream at the selected sink, and the source cell of the route
    output wire tap_kid_we, output wire [7:0] tap_kid_cell, output wire [8:0] tap_kid);                                     // xmem6: the sink IDs as the sweep hands them out""")
sub("wire k_vld_s = k_vld[ksel],", "assign tap_clr = rst | start; assign tap_vld = k_vld[ksel]; assign tap_bit = k_bit[ksel]; assign tap_tail = k_tail[ksel]; assign tap_cell = ksel;   // xmem6\nreg [7:0] tap_sr = 8'd0; always @(posedge clk) if (sx_kld) tap_sr <= sx_src; else if (eng_go) tap_sr <= eng_src; assign tap_src = tap_sr;   // xmem6\nwire k_vld_s = k_vld[ksel],")
sub("\nendmodule", "\nassign tap_kid_we = |cfg_kid_we; assign tap_kid_cell = sci; assign tap_kid = cfg_kid;   // xmem6\nendmodule")
os.makedirs(dst, exist_ok=True)
for f in os.listdir(src):
    if f.endswith((".v", ".vh")) and f != "board_top_wfgrid.v": shutil.copy(os.path.join(src, f), dst)
open(os.path.join(dst, "board_top_wfgrid.v"), "w").write(s); print("tapped grid written to", dst)
