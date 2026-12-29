// test bench of brg_port_v4: stim.txt lines "c n b0 .." = bytes from the PC, "i" = wait until all is quiet, "w n" = wait n clocks; prints every byte to the PC
`timescale 1ns/1ps
module tb; parameter GAP = 1540, CPB = 40; reg clk = 0; always #10 clk = ~clk; reg rst = 1; reg [7:0] rb = 0; reg rbv = 0; wire [7:0] tb_; wire ts; reg [2:0] busy = 0; wire [15:0] lost;
brg_port_v4 #(.GAP(GAP), .CPB(CPB), .CANB(92), .WAIT(3600)) u(.clk(clk), .rst(rst), .rb_data(rb), .rb_valid(rbv), .tb_data(tb_), .tb_send(ts), .tb_busy(busy != 0), .n_lost(lost));
integer f, r, n, x, k, still, t = 0, bad = 0; reg [7:0] op;
always @(posedge clk) begin t <= t + 1; if (ts) begin busy <= 3; $display("%02x", tb_); end else if (busy != 0) busy <= busy - 1; if (u.obr && u.hold) bad <= bad + 1; end
wire idle = (&u.lquiet) && u.lpush == 0 && u.merge.hv == 0 && !u.mv && u.bempty && u.ord && !u.lo.busy && u.qw == u.qr && u.pp == 0 && u.st == 0;
initial begin f = $fopen("stim.txt", "r"); repeat (5) @(negedge clk); rst = 0;
  while ($fscanf(f, " %c", op) == 1) begin
    if (op == "i") begin still = 0; while (still < 60) begin @(negedge clk); still = idle ? still + 1 : 0; end end
    else if (op == "w") begin r = $fscanf(f, "%d", n); repeat (n) @(negedge clk); end
    else begin r = $fscanf(f, "%d", n); for (k = 0; k < n; k = k + 1) begin r = $fscanf(f, "%h", x); rb = x; rbv = 1; @(negedge clk); rbv = 0; repeat (9) @(negedge clk); end end end
  repeat (50) @(negedge clk); $display("T %0d %0d", bad, t); $finish; end
endmodule
