// test bench of brg_port_v2, from tb_brg_port_v1.v (build brg1): stim.txt lines "c n b0 .." = bytes from the PC, "i" = wait until all is quiet; prints every byte to the PC and checks the timing of the outgoing lines
`timescale 1ns/1ps
module tb; parameter GAP = 160, BT = 40, BTN = 30; reg clk = 0; always #10 clk = ~clk; reg rst = 1; reg [7:0] rb = 0; reg rbv = 0; wire [7:0] tb_; wire ts; reg [2:0] busy = 0; wire [15:0] lost;
brg_port_v2 #(.GAP(GAP), .BT(BT), .BTN(BTN)) u(.clk(clk), .rst(rst), .rb_data(rb), .rb_valid(rbv), .tb_data(tb_), .tb_send(ts), .tb_busy(busy != 0), .n_lost(lost));
integer f, r, n, x, k, p, still, t = 0, short_byte = 0, short_gap = 0; integer t_o [0:2]; reg last = 0; reg [7:0] op; initial for (p = 0; p < 3; p = p + 1) t_o[p] = -100000;
always @(posedge clk) begin t <= t + 1; if (ts) begin busy <= 3; $display("%02x", tb_); end else if (busy != 0) busy <= busy - 1;
  for (p = 0; p < 3; p = p + 1) if (u.obr[p]) begin if (t - t_o[p] < (p == 0 ? BT : BTN)) short_byte = short_byte + 1; if (p == 0) begin if (last && t - t_o[0] < GAP + BT) short_gap = short_gap + 1; last <= u.ol[0]; end t_o[p] <= t; end end
wire idle = u.lw == u.lr && u.lt == 0 && !u.lpush && !u.ibv && !u.mwv && !u.fan.run && u.qv == 0 && u.tx0.st == 0 && u.tx1.st == 0 && u.tx2.st == 0 && u.qw == u.qrp && u.pp == 0 && u.st == 0;
initial begin f = $fopen("stim.txt", "r"); repeat (5) @(negedge clk); rst = 0;
  while ($fscanf(f, " %c", op) == 1) begin
    if (op == "i") begin still = 0; while (still < 12) begin @(negedge clk); still = idle ? still + 1 : 0; end end
    else begin r = $fscanf(f, "%d", n); for (k = 0; k < n; k = k + 1) begin r = $fscanf(f, "%h", x); rb = x; rbv = 1; @(negedge clk); rbv = 0; repeat ((k == n / 2) ? 3 * GAP : 9) @(negedge clk); end end end
  repeat (50) @(negedge clk); $display("T %0d %0d %0d", short_byte, short_gap, t); $finish; end
endmodule
