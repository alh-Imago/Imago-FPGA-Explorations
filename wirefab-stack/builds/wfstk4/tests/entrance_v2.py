#!/usr/bin/env python3
"""entrance_v2.py: closes the gap of entrance_v1.py and of the whole chip's test: do ANSWERS go in while the S-Core's queue is shut? Again the entrance as gen_stack_v4.py writes it, alone (iverilog), but now in a closed circle:
the words that go in for the S-Core come to its queue (the real wf_joint_v1), it works on one after the other, and its answers, with their copies, go back in at the entrance.
Watched: every word once and in order; an answer never waits for the S-Core while the wirefab is free; and that the circle never stands still. Tables with 0 to 16 copies of an answer. Then with faults."""
import os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); D = tempfile.mkdtemp()
subprocess.run([sys.executable, B + "/build/gen_stack_v4.py", B + "/build/wfstk4.json", D + "/g"], check=True, stdout=subprocess.DEVNULL)
t = open(D + "/g/wfstk4_top.v").read(); i = t.index("    wire ent_v, pc_v, ent_r"); j = t.index("    // ---- the lines: a word that arrives"); CUT = t[i:j].replace("wire ent_v, pc_v,", "reg ent_v = 0; wire pc_v = 0; wire").replace("wire [31:0] ent_w, pc_w;", "reg [31:0] ent_w = 0; wire [31:0] pc_w = 0;")
m = re.search(r"wire fab_idle = (.*?);", t); REST = m[1]; b0 = re.search(r"always @\(posedge clk\) [^\n]*?busy\[0\][^\n]*", t)      # what the chip calls "at rest"
SHORT = REST.replace(" && !bv && !av && !abz && !bbz", ""); assert SHORT != REST
TB = """`timescale 1ns/1ps
module tb; reg clk = 0; always #5 clk = !clk; reg rst = 1; integer s = 11, k, bad = 0, copies, JOB, SLOW = 0, pause = 0, rests = 0; reg tw = 0; reg [2:0] sel = 5; reg [5:0] twa = 0, tra = 0; reg [31:0] twd = 0; wire [255:0] trd; reg ans_v = 0; reg [31:0] ans_w = 0; wire ans_r; wire sc_room; reg [1:0] take = 0; wire [1:0] iv, room, over; wire [63:0] iw; wire [9:0] peak;
""" + CUT + """
    // names: 0.0 = for the S-Core, 1.1 = its answers, copies 2.0 to 2.15; values: running numbers
    reg run = 0; integer n_in = 0, n_a = 0, n_sc = 0, n_out = 0, exp_c = 0, still = 0, c = 0, wait_a = 0, worst = 0, shut_took = 0, stuck = 0;
    // the wirefab takes and delivers word by word with the very clocks of live_grid_v1.py: h_on while a word is under way; lv_done comes two clocks after h_on has gone, and in the clock between the next word may be taken already.
    // So one word can be under way that the S-Core's queue does not count yet when the next is taken: the queue can fill up to 16, not further.
    reg h_on = 0, h_on_q = 0, lv_done = 0; reg [31:0] h_w = 0, lv_ow = 0; integer tr = 0; wire sv, so; wire [31:0] sq; reg pop = 0; wire [4:0] top;
    wf_joint_v1 #(.AW(4)) scq (.clk(clk), .rst(rst), .wr(lv_done && lv_ow[27:24] == 0), .wd(lv_ow), .room(sc_room), .v(sv), .q(sq), .rd(pop), .peak(top), .over(so));
    reg [1:0] busy = 0; reg [2:0] uv = 0; wire sc_active; integer early = 0, early_s = 0, late = 0; always @(posedge clk) if (rst) busy <= 0; else begin if (take[0]) busy[0] <= 1; else if (lv_done) busy[0] <= 0; end
    assign iv[1] = 1'b0;                                                       // the second wirefab is not here
    wire idle_chip = REST_; wire idle_short = SHORT_; wire work = abz || bbz || av || bv || h_on || h_on_q || lv_done || sv || job > 0 || ans_v || pop;
    integer job = 0; reg [31:0] cur = 0; localparam LAT = 40;
    initial begin void_ = $value$plusargs("copies=%d", copies); void_ = $value$plusargs("job=%d", JOB); void_ = $value$plusargs("slow=%d", SLOW); repeat (5) @(posedge clk); rst <= 0; @(posedge clk);
        for (k = 0; k < 16; k = k + 1) begin twa <= k; twd <= k < copies ? {16'h8000, 8'h11, 4'h2, k[3:0]} : 0; tw <= 1; @(posedge clk); end tw <= 0; @(posedge clk); run <= 1; end
    integer void_; wire a_waits = av; assign sc_active = job > 0 || sv || ans_v;
    always @(posedge clk) if (run) begin c <= c + 1; pop <= 0; h_on_q <= h_on; lv_done <= h_on_q && !h_on; lv_ow <= h_w; take[0] <= 0;
        if (!ent_v || ent_r) begin if (ent_v) begin n_in = n_in + 1; pause = SLOW; end ent_v <= n_in < NW && pause == 0; ent_w <= {4'd0, 4'd0, n_in[23:0]}; end      // the lines never pause; SLOW: the next word only some time after all is at rest
        if (pause > 0 && !work && !ent_v) begin pause = pause - 1; rests = rests + 1; if (idle_chip !== 1) late = late + 1; end
        if (h_on) begin tr <= tr - 1; if (tr == 0) h_on <= 0; end
        else if (iv[0] && !take[0] && !lv_done) begin take[0] <= 1; h_on <= 1; h_w <= iw[31:0]; tr <= LAT + ($random(s) & 7); still = 0; if (!sc_room) shut_took = shut_took + 1;
            if (iw[27:24] == 0) begin if (iw[23:0] != n_sc) bad = bad + 1; n_sc = n_sc + 1; if (!sc_room) bad = bad + 1; end
            else begin n_out = n_out + 1; if (iw[31:0] !== (exp_c == 0 ? {8'h11, 1'b1, 23'd0} | (n_a & 24'h7FFFFF) : {exp_c[3:0] - 4'd1, 4'd2, 1'b1, 23'd0} | (n_a & 24'h7FFFFF))) bad = bad + 1; if (exp_c == copies) begin exp_c = 0; n_a = n_a + 1; end else exp_c = exp_c + 1; end end
        // "at rest" may only be said when no word is anywhere: neither in the splitters, nor in a queue, nor under way, nor with the S-Core. (short: the same without the four signs of the splitters and queues)
        if (n_a < NW) begin if (idle_chip && work) early = early + 1; if (idle_short && work) early_s = early_s + 1; end 
        // an answer in the queue and the wirefab free: how long is it left there?
        if (a_waits && !h_on && !take[0] && !lv_done) begin wait_a = wait_a + 1; if (wait_a > worst) worst = wait_a; end else wait_a = 0;
        // the S-Core: as wf_score_port_v1: a new job only when the last answer has been taken
        if (ans_v && ans_r) ans_v <= 0;
        if (job > 0) begin job <= job - 1; if (job == 1) begin ans_v <= 1; ans_w <= {8'h11, 1'b1, cur[22:0]}; end end
        else if (sv && !pop && !ans_v) begin cur <= sq; pop <= 1; job <= JOB + ($random(s) & 63); end
        if (over[0] || so) bad = bad + 1; still = still + 1; if (still > 40 * JOB + 20000 && !stuck) stuck = 1;
        if (stuck || n_a == NW) begin $display("%0d of %0d answers out, wrong %0d, %0d words taken while the S-Core's queue was shut, an answer left waiting %0d clocks at most, that queue up to %0d, rest: %0d clocks, said too early %0d times (%0d without the four signs), not said %0d: %s", n_a, NW, bad, shut_took, worst, top, rests, early, early_s, late, stuck ? "STANDSTILL" : bad || early || late > 2 * NW ? "WRONG" : worst > 3 ? "ANSWERS WAIT" : "right"); $finish(0); end end
endmodule
""".replace("NW", "1500").replace("REST_", REST).replace("SHORT_", SHORT)
def build(change=None, split=None):
    x = TB; v = open(B + "/rtl/wf_split_v1.v").read(); d = tempfile.mkdtemp(dir=D)
    if change: assert x.count(change[0]) == 1, change; x = x.replace(*change)
    if split: assert v.count(split[0]) == 1, split; v = v.replace(*split)
    open(d + "/tb.v", "w").write(x); open(d + "/s.v", "w").write(v); subprocess.run(["iverilog", "-g2012", "-o", d + "/a", d + "/tb.v", d + "/s.v", B + "/../wfstk1/rtl/wf_joint_v1.v"], check=True); return d + "/a"
def go(name, exe, copies, job, slow=0): r = subprocess.run([exe, "+slow=%d" % slow, "+copies=%d" % copies, "+job=%d" % job], capture_output=True, text=True).stdout.strip().split("\\n")[-1]; print("%-58s %2d copies, job %4d: %s" % (name, copies, job, r), flush=True); return r.endswith("right"), "STANDSTILL" in r
ok = True; good = build()
K = (0, 1, 2, 6, 7, 8, 15, 16)
for k in K:
    for job in (1000, 100, 30): ok &= go("the entrance as generated", good, k, job)[0]
for k in (0, 1, 2, 16):
    for job in (1000, 30, 2): ok &= go("slow: a word, then rest", good, k, job, 9)[0]
f = build(("assign iv[0] = av || (bv && sc_room);", "assign iv[0] = (av || bv) && sc_room;")); stands = []; seen = []
for k in K: x, st = go("fault: answers wait for the S-Core's queue like all others", f, k, 1000); seen += [k] * (not x); stands += [k] * st
print("   that fault: noticed with %s copies; the circle stands still with %s" % (seen or "none of these", "%s copies" % stands if stands else "none of these tables")); ok &= seen == list(K)
ok &= not go("fault: rest does not ask for the S-Core", build(("wire idle_chip = " + REST, "wire idle_chip = " + REST.replace("!sc_active && ", ""))), 2, 1000, 9)[0]
for n, c, q in (("fault: group and channel of a copy changed over", None, ("{t[3:0], t[7:4], h[23:0]}", "{t[7:4], t[3:0], h[23:0]}")), ("fault: an answer is not split", ("wf_split_v1 splita (.clk(clk), .rst(rst), .tab(tab)", "wf_split_v1 splita (.clk(clk), .rst(rst), .tab(272'd0)"), None)): ok &= not go(n, build(c, q), 2, 1000)[0]
print("ENTRANCE, CLOSED CIRCLE %s" % ("PASS" if ok else "FAIL")); sys.exit(not ok)
