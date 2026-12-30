#!/usr/bin/env python3
"""entrance_v1.py [clocks]: the entrance with its two splitters and two queues, cut out of the chip that gen_stack_v4.py writes, alone in a fast simulation (iverilog): words of the lines, the PC and the S-Core at random moments, a wirefab that takes them at random moments,
the S-Core's queue open or shut at random. Every word must come out once, each copy once, each kind in order; answers also while the S-Core's queue is shut, other words only while it is open. Then the same with faults, which must be noticed."""
import os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); n = int(sys.argv[1]) if len(sys.argv) > 1 else 400000; D = tempfile.mkdtemp()
subprocess.run([sys.executable, B + "/build/gen_stack_v4.py", B + "/build/wfstk4.json", D + "/g"], check=True, stdout=subprocess.DEVNULL)
t = open(D + "/g/wfstk4_top.v").read(); i = t.index("    wire ent_v, pc_v, ent_r"); j = t.index("    // ---- the lines: a word that arrives"); CUT = t[i:j].replace("wire ent_v, pc_v,", "reg ent_v = 0, pc_v = 0; wire").replace("wire [31:0] ent_w, pc_w;", "reg [31:0] ent_w = 0, pc_w = 0;")
TB = """`timescale 1ns/1ps
module tb; reg clk = 0; always #5 clk = !clk; reg rst = 1; integer s = 7, c = 0, k, bad = 0, sent = 0, got = 0, heavy;
    reg tw = 0; reg [2:0] sel = 5; reg [5:0] twa = 0, tra = 0; reg [31:0] twd = 0; wire [255:0] trd; reg ans_v = 0; reg [31:0] ans_w = 0; wire ans_r; reg sc_room = 1; reg [1:0] take = 0; wire [1:0] iv, room, over; wire [63:0] iw; wire [9:0] peak;
""" + CUT + """
    // what must come out, per queue: names 0.0 (one word), 1.0 (also 2.0 and 3.0), 1.1 (also 4.4)
    reg [31:0] qb [0:65535], qa [0:65535]; integer wb = 0, rb = 0, wa = 0, ra = 0;
    function [31:0] w; input [3:0] g, x; input [23:0] v; w = {x, g, v}; endfunction
    task due; input a; input [31:0] x; begin sent = sent + 1; if (a) begin qa[wa & 65535] = x; wa = wa + 1; end else begin qb[wb & 65535] = x; wb = wb + 1; end end endtask
    task all; input a; input [31:0] x; begin due(a, x); if (x[31:24] == 8'h01) begin due(a, w(2, 0, x[23:0])); due(a, w(3, 0, x[23:0])); end if (x[31:24] == 8'h11) due(a, w(4, 4, x[23:0])); end endtask
    function [31:0] any; input integer z; any = {(z[4] ? 8'h01 : z[5] ? 8'h11 : 8'h00), z[29:6]}; endfunction
    reg run = 0; integer wait_ = 0; reg was_a;
    initial begin repeat (5) @(posedge clk); rst <= 0; @(posedge clk);
        for (k = 0; k < 16; k = k + 1) begin twa <= k; twd <= k == 0 ? 32'h80001020 : k == 9 ? 32'h80001144 : k == 15 ? 32'h80001030 : 0; tw <= 1; @(posedge clk); end tw <= 0; tra <= 9; @(posedge clk); #1 if (trd[191:160] !== 32'h80001144) begin bad = bad + 1; $display("the table reads back wrong"); end run <= 1; end
    always @(posedge clk) if (run) begin c <= c + 1; heavy = (c >> 12) & 3;
        // the three sources: a word stays until it is taken
        if (ent_v && ent_r) all(0, ent_w); if (pc_v && pc_take) all(0, pc_w); if (ans_v && ans_r) all(1, ans_w);
        if (!ent_v || ent_r) begin ent_v <= c < NCLK && $random(s) % (heavy * 8 + 1) == 0; ent_w <= any($random(s)); end
        if (!pc_v || pc_take) begin pc_v <= c < NCLK && $random(s) % (heavy * 8 + 1) == 0; pc_w <= any($random(s)); end
        if (!ans_v || ans_r) begin ans_v <= c < NCLK && $random(s) % 23 == 0; ans_w <= any($random(s)); end
        if ($random(s) % 40 == 0) sc_room <= c >= NCLK || !sc_room;
        // the wirefab: looks when it is free, says 'taken' a clock later (live_grid_v1.py)
        take[0] <= 0; if (wait_ > 0) wait_ <= wait_ - 1; else if (iv[0] && !take[0]) begin take[0] <= 1; wait_ <= 1 + ($random(s) & 7); got = got + 1;
            if (ra < wa && iw[31:0] === qa[ra & 65535]) ra = ra + 1;
            else if (rb < wb && iw[31:0] === qb[rb & 65535]) begin rb = rb + 1; if (!sc_room) bad = bad + 1; end
            else begin bad = bad + 1; end end
        if (over[0]) bad = bad + 1;
        if (c == NCLK + 4000) begin $display("%0d words due, %0d came, left %0d, wrong %0d: %s", sent, got, wa - ra + wb - rb, bad, bad == 0 && ra == wa && rb == wb && got == sent && sent > NCLK / 40 ? "right" : "WRONG"); $finish(0); end end
endmodule
""".replace("NCLK", str(n))
def one(name, change=None, split=None):
    x = TB; v = open(B + "/rtl/wf_split_v1.v").read()
    if change: assert x.count(change[0]) == 1, name; x = x.replace(*change)
    if split: assert v.count(split[0]) == 1, name; v = v.replace(*split)
    open(D + "/tb.v", "w").write(x); open(D + "/s.v", "w").write(v); subprocess.run(["iverilog", "-g2012", "-o", D + "/a", D + "/tb.v", D + "/s.v", B + "/../wfstk1/rtl/wf_joint_v1.v"], check=True); r = subprocess.run([D + "/a"], capture_output=True, text=True).stdout.strip().split("\\n")[-1]
    print("%-66s %s" % (name, r), flush=True); return r.endswith("right")
ok = one("the entrance as generated")
for q in (("fault: the queue is looked up a clock too late", ("reg pick = 0; always @(posedge clk) pick <= av;", "wire pick = av;"), None), ("fault: other words do not wait for the S-Core's queue", ("(bv && sc_room)", "bv"), None), ("fault: a copy does not wait for room", None, ("(hit && room)", "hit")), ("fault: the last line of the table is not looked at", None, ("i == M - 1", "i == M - 2")), ("fault: a word is taken without room", None, ("r = !on && room", "r = !on"))): ok &= not one(*q)
print("ENTRANCE %s" % ("PASS" if ok else "FAIL")); sys.exit(not ok)
