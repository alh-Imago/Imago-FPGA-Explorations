// wf_joint_v1.v (build wfstk1): the joint between two wirefabs: a small queue. room = 0 while fewer than two places are free: the wirefab in front then takes no new word (it can have one on its way), so the queue can not overflow and no word is lost.
`default_nettype none
module wf_joint_v1 #(parameter integer AW = 4) (input wire clk, input wire rst, input wire wr, input wire [31:0] wd, output wire room, output wire v, output wire [31:0] q, input wire rd, output reg [AW:0] peak, output reg over);
    reg [31:0] m [0:(1<<AW)-1]; reg [AW:0] w = 0, r = 0; wire [AW:0] n = w - r; assign v = (n != 0); assign q = m[r[AW-1:0]]; assign room = (n < (1 << AW) - 1); initial begin peak = 0; over = 0; end
    always @(posedge clk) if (rst) begin w <= 0; r <= 0; peak <= 0; over <= 0; end else begin
        if (wr) begin if (n[AW]) over <= 1; else begin m[w[AW-1:0]] <= wd; w <= w + 1'b1; end end
        if (rd && v) r <= r + 1'b1; if (n > peak) peak <= n;
    end
endmodule
`default_nettype wire
