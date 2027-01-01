// wf_join_v2.v (front, block route): wf_join_v1 without the divider it had for 3, 5, 6 or 7 streams. N streams of words become one, in turn, with a queue of 16 behind (wf_joint_v1). A word waits at its entrance until there is room: nothing is lost here. Each stream keeps its order.
`default_nettype none
module wf_join_v2 #(parameter integer N = 2) (input wire clk, input wire rst, input wire [N-1:0] v, input wire [32*N-1:0] w, output reg [N-1:0] r, output wire qv, output wire [31:0] q, input wire qr);
    reg [2:0] last = 0; reg [2:0] sel; reg some; integer i, j; wire room;
    always @* begin sel = 0; some = 0; for (i = N; i > 0; i = i - 1) begin j = last + i; if (j >= N) j = j - N; if (v[j]) begin sel = j[2:0]; some = 1; end end r = 0; if (some && room) r[sel] = 1'b1; end      // the one after the last that went comes first (no % here: for N = 3, 5, 6, 7 that would become dividers, 15,000 logic cells)
    always @(posedge clk) if (rst) last <= 0; else if (some && room) last <= sel;
    wf_joint_v1 #(.AW(4)) queue (.clk(clk), .rst(rst), .wr(some && room), .wd(w[32*sel +: 32]), .room(room), .v(qv), .q(q), .rd(qr), .peak(), .over());
endmodule
`default_nettype wire
