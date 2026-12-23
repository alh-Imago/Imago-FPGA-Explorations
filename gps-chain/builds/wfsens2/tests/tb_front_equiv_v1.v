// tb_front_equiv_v1.v (build wfsens2): wf_id_front_v1 against wf_id_front_v2 with MB 0, same random stimulus (words as bit streams, random pauses of in_vld, random out_adv): every output signal must be equal in every clock.
`timescale 1ns/1ps
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1;
  reg in_vld = 0, in_bit = 0, in_tail = 0, out_rewind = 0, out_adv = 0;
  wire r1, r2, ib1, ib2, ob1, ob2, ot1, ot2; wire [15:0] nw1, nw2, nc1, nc2, nb1, nb2;
  wf_id_front_v1 a (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib1), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob1), .out_tail(ot1), .res_ready(r1), .n_win(nw1), .n_cfg(nc1), .n_bad(nb1));
  wf_id_front_v2 #(.MB(0)) b (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(ib2), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob2), .out_tail(ot2), .res_ready(r2), .n_win(nw2), .n_cfg(nc2), .n_bad(nb2));
  integer seed = 12345, k, w, errs = 0, clocks = 0, words = 0; reg [31:0] word;
  always @(negedge clk) begin clocks = clocks + 1; if ({r1, ib1, ob1, ot1, nw1, nc1, nb1} !== {r2, ib2, ob2, ot2, nw2, nc2, nb2}) begin errs = errs + 1; if (errs < 5) $display("DIFF at clock %0d", clocks); end end
  initial begin
    #40 rst = 0;
    for (w = 0; w < 400; w = w + 1) begin
      word = $random(seed); words = words + 1;
      for (k = 0; k < 32; k = k + 1) begin
        @(posedge clk); #1 in_vld = ($random(seed) & 3) != 0; in_bit = word[k]; in_tail = (k == 31);
        if (!in_vld) begin k = k - 1; end
        out_adv = $random(seed); out_rewind = (($random(seed) & 63) == 0);
      end
      @(posedge clk); #1 in_vld = 0; in_tail = 0;
      repeat (70) begin @(posedge clk); #1 out_adv = ($random(seed) & 1); out_rewind = (($random(seed) & 31) == 0); end
    end
    $display("EQUIV words=%0d clocks=%0d errs=%0d", words, clocks, errs); $finish;
  end
endmodule
