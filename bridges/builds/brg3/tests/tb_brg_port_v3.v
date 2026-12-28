// test bench of brg_port_v3: stim.txt lines "c n b0 .." = bytes from the PC, "i" = wait until all is quiet, "w n" = wait n clocks; prints every byte to the PC and checks the pace of the two buses
`timescale 1ns/1ps
module tb; parameter GAP = 1400, BT = 400; reg clk = 0; always #10 clk = ~clk; reg rst = 1; reg [7:0] rb = 0; reg rbv = 0; wire [7:0] tb_; wire ts; reg [2:0] busy = 0; wire [15:0] lost;
brg_port_v3 #(.GAP(GAP), .BT(BT), .PACE(84), .WAIT(3250)) u(.clk(clk), .rst(rst), .rb_data(rb), .rb_valid(rbv), .tb_data(tb_), .tb_send(ts), .tb_busy(busy != 0), .n_lost(lost));
integer f, r, n, x, k, p, still, t = 0, bad = 0; integer t_o [0:1]; reg [7:0] op; initial for (p = 0; p < 2; p = p + 1) t_o[p] = -100000;
always @(posedge clk) begin t <= t + 1; if (ts) begin busy <= 3; $display("%02x", tb_); end else if (busy != 0) busy <= busy - 1;
  for (p = 0; p < 2; p = p + 1) if (u.obr[p]) begin if (t - t_o[p] < 80 || u.hold[p]) bad = bad + 1; t_o[p] <= t; end end
wire idle = u.lw == u.lr && u.lt == 0 && !u.lpush && !u.ibv && !u.mwv && u.bempty && u.ord == 2'b11 && u.qw == u.qr && !u.xp && u.st == 0;
initial begin f = $fopen("stim.txt", "r"); repeat (5) @(negedge clk); rst = 0;
  while ($fscanf(f, " %c", op) == 1) begin
    if (op == "i") begin still = 0; while (still < 12) begin @(negedge clk); still = idle ? still + 1 : 0; end end
    else if (op == "w") begin r = $fscanf(f, "%d", n); repeat (n) @(negedge clk); end
    else begin r = $fscanf(f, "%d", n); for (k = 0; k < n; k = k + 1) begin r = $fscanf(f, "%h", x); rb = x; rbv = 1; @(negedge clk); rbv = 0; repeat (9) @(negedge clk); end end end
  repeat (50) @(negedge clk); $display("T %0d %0d", bad, t); $finish; end
endmodule
