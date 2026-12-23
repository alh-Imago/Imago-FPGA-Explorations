// tb_front_v3_v1.v (build wfsens3): wf_id_front_v3 against wf_id_front_v2 (build wfsens2), MB 1, random words. (a) JOBMASK 0: every output equal at every clock. (b) JOBMASK 16'h000F, JSLOT 5'd7: for words of ids 0..3 the key frame must be 7 (data frame the word), for the other ids equal to v2.
`timescale 1ns/1ps
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1;
  reg in_vld = 0, in_bit = 0, in_tail = 0, out_rewind = 0, out_adv = 0;
  wire r1, r2, r3, ib1, ib2, ib3, ob1, ob2, ob3, ot1, ot2, ot3; wire [15:0] nw1, nw2, nw3, nc1, nc2, nc3, nb1, nb2, nb3;
  wf_id_front_v2 #(.MB(1)) a (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib1), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob1), .out_tail(ot1), .res_ready(r1), .n_win(nw1), .n_cfg(nc1), .n_bad(nb1));
  wf_id_front_v3 #(.MB(1), .JOBMASK(16'h0000), .JSLOT(5'd7)) b (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib2), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob2), .out_tail(ot2), .res_ready(r2), .n_win(nw2), .n_cfg(nc2), .n_bad(nb2));
  wf_id_front_v3 #(.MB(1), .JOBMASK(16'h000F), .JSLOT(5'd7)) c (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib3), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob3), .out_tail(ot3), .res_ready(r3), .n_win(nw3), .n_cfg(nc3), .n_bad(nb3));
  integer seed = 777, k, w, errs = 0, errs2 = 0, clocks = 0, words = 0, jobw = 0, plainw = 0; reg [31:0] word;
  always @(negedge clk) begin clocks = clocks + 1; if ({r1, ib1, ob1, ot1, nw1, nc1, nb1} !== {r2, ib2, ob2, ot2, nw2, nc2, nb2}) begin errs = errs + 1; if (errs < 5) $display("DIFF (a) at clock %0d", clocks); end end
  // read out the key and the data frame of c and of a after each word (rewind, then take 64 bits)
  reg [31:0] ka, da, kc, dc; integer j;
  task readout; begin
    @(posedge clk); #1 out_rewind = 1; @(posedge clk); #1 out_rewind = 0; out_adv = 0;
    for (j = 0; j < 32; j = j + 1) begin @(negedge clk); ka[j] = ob1; kc[j] = ob3; @(posedge clk); #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; end
    for (j = 0; j < 32; j = j + 1) begin @(negedge clk); da[j] = ob1; dc[j] = ob3; @(posedge clk); #1 out_adv = 1; @(posedge clk); #1 out_adv = 0; end
  end endtask
  initial begin
    #40 rst = 0;
    for (w = 0; w < 300; w = w + 1) begin
      word = $random(seed); words = words + 1;
      for (k = 0; k < 32; k = k + 1) begin @(posedge clk); #1 in_vld = 1; in_bit = word[k]; in_tail = (k == 31); end
      @(posedge clk); #1 in_vld = 0; in_tail = 0;
      repeat (3) @(posedge clk);
      readout;
      if (dc !== word || da !== word) begin errs2 = errs2 + 1; if (errs2 < 5) $display("DATA word %0d: %h a %h c %h", w, word, da, dc); end
      if (word[31:28] <= 4'd3) begin jobw = jobw + 1; if (kc !== {16'd0, 8'd0, 3'd0, 5'd7}) begin errs2 = errs2 + 1; if (errs2 < 5) $display("JOB KEY word %0d id %0d: %h", w, word[31:28], kc); end end
      else begin plainw = plainw + 1; if (kc !== ka) begin errs2 = errs2 + 1; if (errs2 < 5) $display("PLAIN KEY word %0d id %0d: c %h a %h", w, word[31:28], kc, ka); end end
      // finish the result handshake of the three (a reads twice: key frame and data frame were taken; the res_ready drops after the data frame)
    end
    $display("FRONT V3 words=%0d jobwords=%0d plainwords=%0d diffs(a)=%0d errs(b)=%0d clocks=%0d", words, jobw, plainw, errs, errs2, clocks); $finish;
  end
endmodule
