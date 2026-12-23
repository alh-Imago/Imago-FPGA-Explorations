// tb_front_rot_v1.v (build wfsens2): wf_id_front_v2 with MB = 1, 2, 3 (parameter MBT of this testbench): sends 300 random words, reads the key frame and the data frame back through the output stream, and checks against a behavioural model: key low 5 bits = {member, id} with member = how many earlier words had the same id (modulo 2**MB), data frame = the word, key bits above 4 zero.
`timescale 1ns/1ps
module tb;
  parameter MBT = 1;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1; reg in_vld = 0, in_bit = 0, in_tail = 0, out_rewind = 0, out_adv = 0;
  wire rr, inr, ob, ot; wire [15:0] nw, nc, nb;
  wf_id_front_v2 #(.MB(MBT)) d (.clk(clk), .rst(rst), .in_vld(in_vld), .in_bit(in_bit), .in_tail(in_tail), .in_ready(inr), .out_rewind(out_rewind), .out_adv(out_adv), .out_bit(ob), .out_tail(ot), .res_ready(rr), .n_win(nw), .n_cfg(nc), .n_bad(nb));
  localparam IDB = (MBT <= 1) ? 4 : (5 - MBT);
  integer seed = 777, k, w, errs = 0; reg [31:0] word, key, dat; reg [4:0] exp_k; reg [7:0] cnt [0:15]; integer i, idv, mem;
  initial begin
    for (i = 0; i < 16; i = i + 1) cnt[i] = 0;
    #40 rst = 0;
    for (w = 0; w < 300; w = w + 1) begin
      word = $random(seed); idv = word[28 +: IDB]; mem = cnt[idv] % (1 << MBT); cnt[idv] = cnt[idv] + 1; exp_k = (mem << IDB) | idv;
      for (k = 0; k < 32; k = k + 1) begin @(posedge clk); #1 in_vld = 1; in_bit = word[k]; in_tail = (k == 31); end
      @(posedge clk); #1 in_vld = 0; in_tail = 0;
      @(posedge clk); #1 out_rewind = 1; @(posedge clk); #1 out_rewind = 0;
      for (k = 0; k < 32; k = k + 1) begin out_adv = 1; #2 key[k] = ob; @(posedge clk); #1; end
      for (k = 0; k < 32; k = k + 1) begin out_adv = 1; #2 dat[k] = ob; @(posedge clk); #1; end
      out_adv = 0; @(posedge clk); #1;
      if (key[4:0] !== exp_k || key[31:5] !== 27'd0 || dat !== word) begin errs = errs + 1; if (errs < 6) $display("word %0d: key %h want low %h, data %h want %h", w, key, exp_k, dat, word); end
    end
    $display("ROT MB=%0d words=300 errs=%0d", MBT, errs); $finish;
  end
endmodule
