#!/usr/bin/env python3
"""live_grid_v1.py GRIDDIR OUTDIR MODULE: a grid made by gen_grid_v54.py -> a copy named MODULE with a LIVE WAY IN and a way out.
In (plan bridges/docs/PLAN_JOIN_v1.md, step 1): while lv_on is 1 and the grid is at rest it takes the word at lv_w (lv_v says there is one, lv_take pulses when it is taken) and works through it exactly as through one word of an uploaded list (command 'h' with n = 1). Uploaded lists still work while lv_on is 0.
Out: lv_done pulses when the word is finished: lv_ow = the word as it was delivered, lv_cell = the sink cell, lv_first = its route was searched, lv_clk = clocks it took. lv_bad = 1: it could NOT be delivered; lv_ow is then the word as it came in, so that nothing vanishes.
The serial link must be silent while lv_on is 1 (the host sets a grid up first)."""
import os, shutil, sys
src, dst, name = sys.argv[1:4]; s = open(os.path.join(src, "board_top_wfgrid.v")).read()
def sub(a, b, n=1):
    global s
    if s.count(a) != n: raise SystemExit("this is not the grid expected: %r found %d times, not %d" % (a[:80], s.count(a), n))
    s = s.replace(a, b)
sub("module board_top_wfgrid #", "module %s #" % name)
sub("output wire ad_run_start, input wire ad_res_i);", """output wire ad_run_start, input wire ad_res_i,
    input wire lv_on, input wire lv_v, input wire [31:0] lv_w, output reg lv_take, output reg lv_done, output reg lv_bad, output reg [31:0] lv_ow, output reg [7:0] lv_cell, output reg lv_first, output reg [15:0] lv_clk);   // live way in and out""")
sub("reg h_on = 1'b0, h_go = 1'b0,", "reg h_live = 1'b0; reg [31:0] h_lw = 32'd0; reg h_on = 1'b0, h_go = 1'b0,")
sub("    F_IDLE: if (h_go) begin h_go <= 1'b0; fs <= H_RD; end", """    F_IDLE: if (lv_on && lv_v && !lv_take && !lv_done && !h_on && !h_go && !d_arm && !a_arm && !rx_v && rs == R_IDLE) begin
                lv_take <= 1'b1; h_lw <= lv_w; h_live <= 1'b1; h_n <= 9'd1; h_i <= 9'd0; h_on <= 1'b1; h_to <= 16'd0; d_g <= 1'b1; d_h <= 1'b1; d_f <= 1'b1; a_done <= 1'b0; a_bad <= 1'b0; a_cnt <= 10'd0; a_sst <= 3'd0; fs <= H_RD; end
            else if (h_go) begin h_go <= 1'b0; fs <= H_RD; end""")
sub("h_i <= 9'd0; h_on <= 1'b1; h_go <= 1'b1;", "h_i <= 9'd0; h_live <= 1'b0; h_on <= 1'b1; h_go <= 1'b1;")
sub("h_wd <= sx_wq; h_we <= 1'b1; fs <= H_R1;", "h_wd <= h_live ? h_lw : sx_wq; h_we <= 1'b1; fs <= H_R1;")
i = s.index("    F_IDLE: if (lv_on"); j = s.rindex("always @(posedge clk)", 0, i); k = s.index("\n", j)      # the block that holds the state machine: the pulse goes back to 0 by itself
b = s.index("begin", j) + 5; s = s[:b] + " lv_take <= 1'b0;" + s[b:]
i = s.rindex("\nendmodule"); s = s[:i] + """
reg h_on_q = 1'b0; initial begin lv_take = 0; lv_done = 0; lv_bad = 0; lv_ow = 0; lv_cell = 0; lv_first = 0; lv_clk = 0; end
always @(posedge clk) begin h_on_q <= h_on; lv_done <= 1'b0; if (h_on_q && !h_on && h_live) begin lv_done <= 1'b1; lv_bad <= a_bad; lv_ow <= a_bad ? h_lw : h_w; lv_cell <= h_k; lv_first <= h_first; lv_clk <= h_clk; end end""" + s[i:]
os.makedirs(dst, exist_ok=True); open(os.path.join(dst, name + ".v"), "w").write(s); [shutil.copy(os.path.join(src, f), dst) for f in os.listdir(src) if f.endswith(".vh")]; print("live grid %s written to %s" % (name, dst))
