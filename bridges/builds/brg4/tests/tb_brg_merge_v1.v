// test bench of brg_merge_v1 alone: readings on three lines, often in the same clock, into a buffer that is often not ready; an IN never sends while its own word still waits, as in the bridge (its readings are far apart).
`timescale 1ns/1ps
module tb; reg clk = 0; always #10 clk = ~clk; reg rst = 1; reg m_we = 0; reg [5:0] m_a = 0; reg [4:0] m_d = 0; reg [2:0] wv = 0; reg [95:0] word = 0; reg ordy = 0; wire ov, un, lost; wire [31:0] ow; wire [5:0] ua;
brg_merge_v1 #(.NI(3)) u(.clk(clk), .rst(rst), .m_we(m_we), .m_a(m_a), .m_d(m_d), .wv(wv), .word(word), .ov(ov), .ow(ow), .ordy(ordy), .ev_un(un), .ev_ua(ua), .ev_lost(lost));
integer i, k, sent = 0, got = 0, unm = 0, bad = 0, wait_[0:2]; reg [23:0] sq [0:47]; reg [23:0] gq [0:47]; reg [3:0] num; reg [31:0] x = 32'h1234567; integer s;
function [31:0] rnd(input [31:0] y); begin rnd = y ^ (y << 13); rnd = rnd ^ (rnd >> 17); rnd = rnd ^ (rnd << 5); end endfunction
always @(posedge clk) if (!rst) begin
  if (ov && ordy) begin got = got + 1; s = -1; for (i = 0; i < 48; i = i + 1) if (map(i) == {1'b1, ow[31:28]}) s = i; if (s < 0 || ow[23:0] != gq[s] || ow[27:25] != 3'd1 + s / 16) bad = bad + 1; if (s >= 0) gq[s] = gq[s] + 1; end
  if (un) begin unm = unm + 1; if (map(ua) != 0) bad = bad + 1; end
  if (lost) bad = bad + 1;
end
function [4:0] map(input integer a); map = (a % 16 < 5) ? 5'd16 + (a / 16) * 5 + (a % 16) : 5'd0; endfunction     // numbers 0 to 4 of each line have a channel
initial begin
  for (i = 0; i < 48; i = i + 1) begin sq[i] = 0; gq[i] = 0; end
  repeat (3) @(negedge clk); rst = 0; for (i = 0; i < 48; i = i + 1) begin m_we = 1; m_a = i; m_d = map(i); @(negedge clk); end m_we = 0;
  for (k = 0; k < 20000; k = k + 1) begin
    x = rnd(x); ordy = x[1:0] == 0; wv = 0;
    for (i = 0; i < 3; i = i + 1) if (!u.hv[i] && x[4 + 2*i +: 2] == 0) begin num = x[12 + 4*i +: 4] % 6; wv[i] = 1; word[32*i +: 32] = {num, 3'd1 + i[2:0], 1'b0, sq[16*i + num]}; sq[16*i + num] = sq[16*i + num] + 1; sent = sent + 1; end
    @(negedge clk);
  end
  wv = 0; ordy = 1; repeat (20) @(negedge clk); $display("%0d sent, %0d out, %0d without a channel, %0d wrong: %s", sent, got, unm, bad, (bad == 0 && sent == got + unm && unm > 0) ? "PASS" : "FAIL"); $finish; end
endmodule
