// tb_adapter_v5_v1.v (build wfsens4): NOTE the compare looks at the address outputs only while they are used (f_a while f_v, bs_a at bs_start); v5's idle values follow the table, v4's are fixed. wf_sc_adapter_v5 + wf_idtable_v2 (loaded by writes, here with the four-job values of wfsens3) against wf_sc_adapter_v4 (build wfsens3, fixed table), same stimulus, same stimulus, each with its own small far-RAM model and batch sequencer model (busy 40 clocks after bs_start, then done; the "job" writes nothing: the output words are put in the RAM by the testbench).
//  Part A: v4 with a ONE-job table (all ids -> job 0, the v3 addresses) must give every output equal at every clock. Part B: v4 with a FOUR-job table (ids 0..3 -> jobs 0..3 with different IN/LEN/SCRIPT addresses): each word must be written to the IN_BASE of its job, the length read from its LEN_A and the batch started at its script address.
`timescale 1ns/1ps
module ram_model(input wire clk, input wire v, input wire we, input wire [20:0] a, input wire [31:0] wd, output reg rdy, output reg ack, output reg [31:0] ad);
  reg [31:0] m [0:8191]; integer i; reg pend; reg [20:0] pa;
  initial begin for (i = 0; i < 8192; i = i + 1) m[i] = 0; rdy = 1; ack = 0; ad = 0; pend = 0; end
  always @(posedge clk) begin ack <= 0; if (v && rdy) begin if (we) m[a[12:0]] <= wd; else ad <= m[a[12:0]]; ack <= 1; end end
endmodule
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1;
  reg in_vld = 0, in_bit = 0, in_tail = 0, out_rewind = 0, out_adv = 0;
  wire ia, ib, ob1, ob2, ot1, ot2; wire fv1, fw1, fr1, fa1, fv2, fw2, fr2, fa2; wire [20:0] fad1, fad2, ba1, ba2; wire [31:0] fwd1, fwd2, fd1, fd2; wire bs1, bs2; reg bb1 = 0, bd1 = 0, bb2 = 0, bd2 = 0;
  wire busy1, busy2, rr1, rr2; wire [3:0] e1, e2; wire [15:0] iw1, iw2;
  localparam [16*4-1:0] IDJ4 = {{12{4'd0}}, 4'd3, 4'd2, 4'd1, 4'd0};
  localparam [16*21-1:0] INB4 = {{12{21'd0}}, 21'd3000, 21'd2000, 21'd1000, 21'd500};
  localparam [16*21-1:0] LEN4 = {{12{21'd0}}, 21'd2999, 21'd1999, 21'd999, 21'd499};
  localparam [16*21-1:0] SCR4 = {{12{21'd0}}, 21'd384, 21'd320, 21'd256, 21'd192};
  wire [3:0] tid5, tjob5; wire [31:0] tent5; wire [20:0] tin5, tlen5, tscr5; reg tw = 0; reg [5:0] twa = 0; reg [31:0] twd = 0;
  wf_idtable_v2 tabl (.clk(clk), .rst(rst), .we(tw), .wa(twa), .wd(twd), .ra(6'd0), .rd(), .q_id(4'd0), .q_entry(), .q_id2(tid5), .q_entry2(tent5), .q_job(tjob5), .q_in_base(tin5), .q_len_a(tlen5), .q_script(tscr5));
  wf_sc_adapter_v4 #(.IDJV(IDJ4), .INBV(INB4), .LENV(LEN4), .SCRV(SCR4), .OUT_BASE(21'd4000), .OUTMAX(4)) a3 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ia), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob1), .out_tail(ot1),
     .f_v(fv1), .f_we(fw1), .f_a(fad1), .f_wd(fwd1), .f_rdy(fr1), .f_ack(fa1), .f_ack_d(fd1), .bs_start(bs1), .bs_a(ba1), .bs_busy(bb1), .bs_done(bd1), .bs_err(4'd0), .busy(busy1), .res_ready(rr1), .err_code(e1), .in_words(iw1));
  wf_sc_adapter_v5 #(.OUT_BASE(21'd4000), .OUTMAX(4)) a4 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob2), .out_tail(ot2),
     .f_v(fv2), .f_we(fw2), .f_a(fad2), .f_wd(fwd2), .f_rdy(fr2), .f_ack(fa2), .f_ack_d(fd2), .bs_start(bs2), .bs_a(ba2), .bs_busy(bb2), .bs_done(bd2), .bs_err(4'd0), .t_id(tid5), .t_entry2(tent5), .t_job(tjob5), .t_in_base(tin5), .t_len_a(tlen5), .t_script(tscr5), .busy(busy2), .res_ready(rr2), .err_code(e2), .in_words(iw2));
  ram_model m1(clk, fv1, fw1, fad1, fwd1, fr1, fa1, fd1), m2(clk, fv2, fw2, fad2, fwd2, fr2, fa2, fd2);
  integer c1 = 0, c2 = 0; reg [20:0] last2 = 0;
  always @(posedge clk) begin
    bd1 <= 0; bd2 <= 0;
    if (bs1) c1 <= 40; else if (c1 > 0) begin c1 <= c1 - 1; bb1 <= 1; if (c1 == 1) begin bb1 <= 0; bd1 <= 1; end end
    if (bs2) begin c2 <= 40; last2 <= ba2; end else if (c2 > 0) begin c2 <= c2 - 1; bb2 <= 1; if (c2 == 1) begin bb2 <= 0; bd2 <= 1; end end
  end
  task tww(input [5:0] a, input [31:0] v); begin @(posedge clk); #1 tw = 1; twa = a; twd = v; @(posedge clk); #1 tw = 0; end endtask
  integer errsA = 0; integer seed = 4242, k, w, errs = 0, errsB = 0, clocks = 0, jj, ph; reg [31:0] word; reg [31:0] y1, y2;
  reg cmpoff = 0;
  always @(negedge clk) begin clocks = clocks + 1;
    if (!cmpoff && {ia, ob1, ot1, fv1, fw1, (fv1 ? fad1 : 21'd0), fwd1, bs1, (bs1 ? ba1 : 21'd0), busy1, rr1, e1, iw1} !== {ib, ob2, ot2, fv2, fw2, (fv2 ? fad2 : 21'd0), fwd2, bs2, (bs2 ? ba2 : 21'd0), busy2, rr2, e2, iw2}) begin errs = errs + 1; if (errs < 5) $display("DIFF at clock %0d", clocks); end end
  task phase(input integer perm); begin
    // perm 0: the table of wfsens3 (id i -> job i); perm 1: a different table (id i -> job 3 - i): v5 must follow it WITHOUT a rebuild, checked on the memory of v5 only
    for (jj = 0; jj < 4; jj = jj + 1) begin tww(jj, (32'd1 << 30) | ((perm ? 3 - jj : jj) << 26)); end
    for (jj = 0; jj < 4; jj = jj + 1) begin tww(16 + 3 * jj, (jj == 0) ? 21'd500 : (1000 * jj)); tww(17 + 3 * jj, (jj == 0) ? 21'd499 : (1000 * jj) - 1); tww(18 + 3 * jj, 21'd192 + 21'd64 * jj); end
    for (w = 0; w < 24; w = w + 1) begin
      word = $random(seed); word[31:28] = w % 4;
      for (k = 0; k < 32; k = k + 1) begin @(posedge clk); #1 in_vld = 1; in_bit = word[k]; in_tail = (k == 31); out_rewind = 0; out_adv = 0; end
      @(posedge clk); #1 in_vld = 0; in_tail = 0; repeat (140) @(posedge clk);
      begin : chk integer jb; jb = perm ? 3 - word[31:28] : word[31:28];
        #1 if (m2.m[(jb == 0 ? 500 : 1000 * jb)] !== word) begin errsB = errsB + 1; if (errsB < 5) $display("B perm %0d: word %0d id %0d not in the window of job %0d", perm, w, word[31:28], jb); end
        if (last2 !== 21'd192 + 21'd64 * jb) begin errsB = errsB + 1; if (errsB < 5) $display("B perm %0d: word %0d id %0d script %0d", perm, w, word[31:28], last2); end
      end
      @(posedge clk); #1 out_rewind = 1; @(posedge clk); #1 out_rewind = 0;
      for (k = 0; k < 32; k = k + 1) begin @(negedge clk); y1[k] = ob1; y2[k] = ob2; @(posedge clk); #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; end
      if (y2 !== 32'hCAFE0001) begin errsB = errsB + 1; if (errsB < 5) $display("B: result %h", y2); end
    end
  end endtask
  initial begin
    for (jj = 0; jj < 4; jj = jj + 1) begin m1.m[(jj == 0 ? 499 : (1000 * jj) - 1)] = 1; m1.m[(jj == 0 ? 499 : (1000 * jj) - 1) + 2] = 1; m2.m[(jj == 0 ? 499 : (1000 * jj) - 1)] = 1; m2.m[(jj == 0 ? 499 : (1000 * jj) - 1) + 2] = 1; end
    m1.m[4000] = 32'hCAFE0001; m2.m[4000] = 32'hCAFE0001;
    #40 rst = 0; repeat (3) @(posedge clk);
    phase(0);
    $display("A (table = wfsens3 values): v5 + table equals v4 at every clock: diffs=%0d", errs);
    errsA = errs; cmpoff = 1; phase(1);       // from here v4 (fixed table) no longer matches by design: only part B counts
    $display("ADAPTER V5 diffsA(first 24 words, same table)=%0d errsB(both tables, windows and scripts)=%0d", errsA, errsB); $finish;
  end
endmodule
