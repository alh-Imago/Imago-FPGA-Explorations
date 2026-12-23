// tb_adapter_v4_v1.v (build wfsens3): wf_sc_adapter_v4 against wf_sc_adapter_v3 (core), same stimulus, each with its own small far-RAM model and batch sequencer model (busy 40 clocks after bs_start, then done; the "job" writes nothing: the output words are put in the RAM by the testbench).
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
  wire ia, ib, ic; wire ob1, ob2, ob3, ot1, ot2, ot3;
  wire fv1, fw1, fr1, fa1, fv2, fw2, fr2, fa2, fv3, fw3, fr3, fa3; wire [20:0] fad1, fad2, fad3; wire [31:0] fwd1, fwd2, fwd3, fd1, fd2, fd3;
  wire bs1, bs2, bs3; wire [20:0] ba1, ba2, ba3; reg bb1 = 0, bd1 = 0, bb2 = 0, bd2 = 0, bb3 = 0, bd3 = 0;
  wire busy1, busy2, busy3, rr1, rr2, rr3; wire [3:0] e1, e2, e3; wire [15:0] iw1, iw2, iw3;
  localparam [16*4-1:0] IDJ4 = {{12{4'd0}}, 4'd3, 4'd2, 4'd1, 4'd0};
  localparam [16*21-1:0] INB4 = {{12{21'd0}}, 21'd3000, 21'd2000, 21'd1000, 21'd500};
  localparam [16*21-1:0] LEN4 = {{12{21'd0}}, 21'd2999, 21'd1999, 21'd999, 21'd499};
  localparam [16*21-1:0] SCR4 = {{12{21'd0}}, 21'd384, 21'd320, 21'd256, 21'd192};
  wf_sc_adapter_v3 #(.IN_BASE(21'd500), .LEN_A(21'd499), .OUT_BASE(21'd4000), .SCRIPT_A(21'd192), .OUTMAX(4)) a3 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ia), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob1), .out_tail(ot1),
     .f_v(fv1), .f_we(fw1), .f_a(fad1), .f_wd(fwd1), .f_rdy(fr1), .f_ack(fa1), .f_ack_d(fd1), .bs_start(bs1), .bs_a(ba1), .bs_busy(bb1), .bs_done(bd1), .bs_err(4'd0), .busy(busy1), .res_ready(rr1), .err_code(e1), .in_words(iw1));
  wf_sc_adapter_v4 #(.IDJV(64'd0), .INBV({16{21'd500}}), .LENV({16{21'd499}}), .SCRV({16{21'd192}}), .OUT_BASE(21'd4000), .OUTMAX(4)) a4 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob2), .out_tail(ot2),
     .f_v(fv2), .f_we(fw2), .f_a(fad2), .f_wd(fwd2), .f_rdy(fr2), .f_ack(fa2), .f_ack_d(fd2), .bs_start(bs2), .bs_a(ba2), .bs_busy(bb2), .bs_done(bd2), .bs_err(4'd0), .busy(busy2), .res_ready(rr2), .err_code(e2), .in_words(iw2));
  wf_sc_adapter_v4 #(.IDJV(IDJ4), .INBV(INB4), .LENV(LEN4), .SCRV(SCR4), .OUT_BASE(21'd4000), .OUTMAX(4)) a5 (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ic), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob3), .out_tail(ot3),
     .f_v(fv3), .f_we(fw3), .f_a(fad3), .f_wd(fwd3), .f_rdy(fr3), .f_ack(fa3), .f_ack_d(fd3), .bs_start(bs3), .bs_a(ba3), .bs_busy(bb3), .bs_done(bd3), .bs_err(4'd0), .busy(busy3), .res_ready(rr3), .err_code(e3), .in_words(iw3));
  ram_model m1(clk, fv1, fw1, fad1, fwd1, fr1, fa1, fd1), m2(clk, fv2, fw2, fad2, fwd2, fr2, fa2, fd2), m3(clk, fv3, fw3, fad3, fwd3, fr3, fa3, fd3);
  // batch sequencer models: busy 40 clocks after the start, then done for one clock
  integer c1 = 0, c2 = 0, c3 = 0; reg [20:0] last3 = 0; integer nstart3 = 0;
  always @(posedge clk) begin
    bd1 <= 0; bd2 <= 0; bd3 <= 0;
    if (bs1) c1 <= 40; else if (c1 > 0) begin c1 <= c1 - 1; bb1 <= 1; if (c1 == 1) begin bb1 <= 0; bd1 <= 1; end end
    if (bs2) c2 <= 40; else if (c2 > 0) begin c2 <= c2 - 1; bb2 <= 1; if (c2 == 1) begin bb2 <= 0; bd2 <= 1; end end
    if (bs3) begin c3 <= 40; last3 <= ba3; nstart3 <= nstart3 + 1; end else if (c3 > 0) begin c3 <= c3 - 1; bb3 <= 1; if (c3 == 1) begin bb3 <= 0; bd3 <= 1; end end
  end
  integer seed = 4242, k, w, errs = 0, errsB = 0, clocks = 0, jj; reg [31:0] word; reg [31:0] y1, y3;
  always @(negedge clk) begin clocks = clocks + 1;
    if ({ia, ob1, ot1, fv1, fw1, fad1, fwd1, bs1, ba1, busy1, rr1, e1, iw1} !== {ib, ob2, ot2, fv2, fw2, fad2, fwd2, bs2, ba2, busy2, rr2, e2, iw2}) begin errs = errs + 1; if (errs < 5) $display("DIFF A at clock %0d", clocks); end end
  initial begin
    // each job j in part B: header in_len word (LENV+1... LEN_A holds in_len; LEN_A+2 holds out_len): in_len 1, out_len 1; answer word at OUT_BASE 4000
    for (jj = 0; jj < 4; jj = jj + 1) begin m3.m[(jj == 0 ? 499 : (1000 * jj) - 1)] = 1; m3.m[(jj == 0 ? 499 : (1000 * jj) - 1) + 2] = 1; end
    m1.m[499] = 1; m1.m[501] = 1; m2.m[499] = 1; m2.m[501] = 1; m1.m[4000] = 32'hCAFE0001; m2.m[4000] = 32'hCAFE0001; m3.m[4000] = 32'hCAFE0001;
    #40 rst = 0;
    for (w = 0; w < 24; w = w + 1) begin
      word = $random(seed); word[31:28] = w % 4;
      for (k = 0; k < 32; k = k + 1) begin @(posedge clk); #1 in_vld = 1; in_bit = word[k]; in_tail = (k == 31); out_rewind = 0; out_adv = 0; end
      @(posedge clk); #1 in_vld = 0; in_tail = 0;
      repeat (140) @(posedge clk);
      // part B checks: the word is in the window of its job, the batch was started at its script
      #1 if (m3.m[(word[31:28] == 0 ? 500 : 1000 * word[31:28])] !== word) begin errsB = errsB + 1; if (errsB < 5) $display("B: word %0d id %0d not in window: %h", w, word[31:28], m3.m[(word[31:28] == 0 ? 500 : 1000 * word[31:28])]); end
      if (last3 !== (word[31:28] == 0 ? 21'd192 : (21'd192 + 21'd64 * word[31:28]))) begin errsB = errsB + 1; if (errsB < 5) $display("B: word %0d id %0d script %0d", w, word[31:28], last3); end
      // take the result of v3 and of the table adapter (rewind, read 32 bits)
      @(posedge clk); #1 out_rewind = 1; @(posedge clk); #1 out_rewind = 0;
      for (k = 0; k < 32; k = k + 1) begin @(negedge clk); y1[k] = ob1; y3[k] = ob3; @(posedge clk); #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; end
      if (y3 !== 32'hCAFE0001 || y1 !== 32'hCAFE0001) begin errsB = errsB + 1; if (errsB < 5) $display("B: result %h / %h", y1, y3); end
    end
    $display("ADAPTER V4 words=24 clocks=%0d diffsA(v3 vs v4 one-job)=%0d errsB(four-job table)=%0d starts=%0d err_codes %0d %0d %0d", clocks, errs, errsB, nstart3, e1, e2, e3); $finish;
  end
endmodule
