// wf_two_in_v1.v (bridges, build rw4): two sources of 32-bit words become one stream. A: a word for one clock (a_v). B: a word that waits (b_v) until b_r. Both keep their own order; A goes first when both are there.
//   Out: (q_v, q) stays until q_r. 16 words can wait. n_lost counts words of A that found no room; B is never lost here, it waits.
`default_nettype none
module wf_two_in_v1 (input wire clk, input wire rst, input wire a_v, input wire [31:0] a, input wire b_v, input wire [31:0] b, output wire b_r, output wire q_v, output wire [31:0] q, input wire q_r, output reg [15:0] n_lost);
    reg [31:0] f [0:15]; reg [4:0] wp = 0, rp = 0; wire full = (wp - rp == 5'd16); wire in = !full && (a_v || b_v); initial n_lost = 0;
    assign b_r = !full && !a_v && b_v; assign q_v = (wp != rp); assign q = f[rp[3:0]];
    always @(posedge clk) begin if (in) f[wp[3:0]] <= a_v ? a : b;
        if (rst) begin wp <= 0; rp <= 0; n_lost <= 0; end else begin if (in) wp <= wp + 1'b1; if (q_v && q_r) rp <= rp + 1'b1; if (a_v && full) n_lost <= n_lost + 1'b1; end end
endmodule
`default_nettype wire
