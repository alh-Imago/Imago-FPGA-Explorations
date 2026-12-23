// tb_front_v4_v1.v (build wfsens4): wf_id_front_v4 + wf_idtable_v2 against the build-time front ends. Table A = wfsens3's values (ids 0..3 kind 1 slot 0; ids 4..15 kind 0, mb 1, slot = id) vs wf_id_front_v3 (MB 1, JOBMASK 0x000F, JSLOT 0): every output equal at every clock over 400 random words.
// Table B (a different table, loaded by the same writes): ids 0..7 kind 0 mb 2 slot = id vs wf_id_front_v2 MB 2 (words with ids 0..7 only). Then: kind 3 words counted in n_drop and keyed with the catch-all slot; protocol mismatches counted in n_prot and routed as the entry says.
`timescale 1ns/1ps
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1;
  reg in_vld = 0, in_bit = 0, in_tail = 0, out_rewind = 0, out_adv = 0;
  reg we = 0; reg [5:0] wa = 0; reg [31:0] wd = 0; wire [3:0] t_id; wire [31:0] t_entry;
  wf_idtable_v2 tb_ (.clk(clk), .rst(rst), .we(we), .wa(wa), .wd(wd), .ra(6'd0), .rd(), .q_id(t_id), .q_entry(t_entry), .q_id2(4'd0), .q_entry2(), .q_job(4'd0), .q_in_base(), .q_len_a(), .q_script());
  wire r4, ib4, ob4, ot4; wire [15:0] nw4, nc4, nb4, nd4, np4;
  wf_id_front_v4 f4 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib4), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob4), .out_tail(ot4), .t_id(t_id), .t_entry(t_entry), .res_ready(r4), .n_win(nw4), .n_cfg(nc4), .n_bad(nb4), .n_drop(nd4), .n_prot(np4));
  wire r3, ib3, ob3, ot3; wire [15:0] nw3, nc3, nb3;
  wf_id_front_v3 #(.MB(1), .JOBMASK(16'h000F), .JSLOT(5'd0)) f3 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib3), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob3), .out_tail(ot3), .res_ready(r3), .n_win(nw3), .n_cfg(nc3), .n_bad(nb3));
  wire r2, ib2, ob2, ot2; wire [15:0] nw2, nc2, nb2;
  wf_id_front_v2 #(.MB(2)) f2 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib2), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob2), .out_tail(ot2), .res_ready(r2), .n_win(nw2), .n_cfg(nc2), .n_bad(nb2));
  integer seed = 99, k, w, errs = 0, errsB = 0, errsC = 0, clocks = 0, cmpA = 0; reg [31:0] word; reg phase_cmp = 0; reg cmp3 = 1, cmp2 = 0;
  always @(negedge clk) begin clocks = clocks + 1;
    if (cmp3 && {r4, ib4, ob4, ot4, nw4, nc4, nb4} !== {r3, ib3, ob3, ot3, nw3, nc3, nb3}) begin errs = errs + 1; if (errs < 5) $display("DIFF A (v4+table vs v3) at clock %0d", clocks); end
    if (cmp2 && {r4, ib4, ob4, ot4, nw4, nc4, nb4} !== {r2, ib2, ob2, ot2, nw2, nc2, nb2}) begin errsB = errsB + 1; if (errsB < 5) $display("DIFF B (v4+table vs v2 MB2) at clock %0d", clocks); end
  end
  task tw(input [5:0] a, input [31:0] v); begin @(posedge clk); #1 we = 1; wa = a; wd = v; @(posedge clk); #1 we = 0; end endtask
  task sendword(input [31:0] x); integer j; begin for (j = 0; j < 32; j = j + 1) begin @(posedge clk); #1 in_vld = 1; in_bit = x[j]; in_tail = (j == 31); end @(posedge clk); #1 in_vld = 0; in_tail = 0; repeat (3) @(posedge clk);
     // read the key and data frame out, as the grid does
     #1 out_rewind = 1; @(posedge clk); #1 out_rewind = 0; repeat (130) begin #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; @(posedge clk); end end endtask
  reg [31:0] kf;
  task keyof(input [31:0] x, output [31:0] key); integer j; begin for (j = 0; j < 32; j = j + 1) begin @(posedge clk); #1 in_vld = 1; in_bit = x[j]; in_tail = (j == 31); end @(posedge clk); #1 in_vld = 0; in_tail = 0; repeat (3) @(posedge clk);
     #1 out_rewind = 1; @(posedge clk); #1 out_rewind = 0; key = 0; for (j = 0; j < 32; j = j + 1) begin @(negedge clk); key[j] = ob4; @(posedge clk); #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; end
     for (j = 0; j < 32; j = j + 1) begin @(posedge clk); #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; end end endtask
  integer i;
  initial begin
    #40 rst = 0; repeat (3) @(posedge clk);
    // table A
    for (i = 0; i < 16; i = i + 1) tw(i, (i < 4) ? ((32'd1 << 30) | (i << 26) | 32'd0) : ((32'd0 << 30) | (32'd1 << 24) | i << 16));
    for (w = 0; w < 400; w = w + 1) begin word = $random(seed); sendword(word); end
    $display("A: v4 + table equals v3 at every clock: diffs=%0d (%0d clocks)", errs, clocks);
    // table B: ids 0..7 kind 0, mb 2, slot = id
    rst = 1; repeat (3) @(posedge clk); #1 rst = 0; repeat (3) @(posedge clk); cmp3 = 0; cmp2 = 1;
    for (i = 0; i < 16; i = i + 1) tw(i, (32'd0 << 30) | (32'd2 << 24) | (i << 16));
    for (w = 0; w < 400; w = w + 1) begin word = $random(seed); word[31] = 0; sendword(word); end
    $display("B: v4 + table (mb 2) equals v2 MB 2 at every clock for ids 0..7: diffs=%0d", errsB); cmp2 = 0;
    // C: catch-all and protocol counters
    rst = 1; repeat (3) @(posedge clk); #1 rst = 0; repeat (3) @(posedge clk);
    tw(3, (32'd3 << 30) | (32'd9 << 16));                       // id 3: kind 3, catch-all slot 9
    tw(5, (32'd1 << 30) | (32'd2 << 21) | (32'd12 << 16) | (32'd1 << 15));    // id 5: kind 1 job 0, protocol 2 expected, slot 12, check on
    word = 32'h30000000 | 32'h00001234; keyof(word, kf); if (kf[4:0] !== 5'd9 || nd4 !== 16'd1) begin errsC = errsC + 1; $display("C: drop key %0d n_drop %0d", kf[4:0], nd4); end
    word = 32'h50000000 | (32'd2 << 25) | 32'h00000042; keyof(word, kf); if (kf[4:0] !== 5'd12 || np4 !== 16'd0) begin errsC = errsC + 1; $display("C: proto match key %0d n_prot %0d", kf[4:0], np4); end
    word = 32'h50000000 | (32'd1 << 25) | 32'h00000042; keyof(word, kf); if (kf[4:0] !== 5'd12 || np4 !== 16'd1 || nd4 !== 16'd1) begin errsC = errsC + 1; $display("C: proto mismatch key %0d n_prot %0d n_drop %0d", kf[4:0], np4, nd4); end
    word = 32'h70000000; keyof(word, kf); if (kf[4:0] !== 5'd0 || nd4 !== 16'd2) begin errsC = errsC + 1; $display("C: untouched id 7 (entry reset = kind 3 slot 0): key %0d n_drop %0d", kf[4:0], nd4); end
    $display("C: catch-all and protocol counters: errors=%0d", errsC);
    $display("FRONT V4 diffsA=%0d diffsB=%0d errsC=%0d", errs, errsB, errsC); $finish;
  end
endmodule
