// wf_taps_v1.v (front, block route): listens at N places (a word passes there when p is 1) and hands all that was heard on, one word after another, with the number of its place. It never holds anything up: a place has a queue of 16; what finds no room is counted in n_lost.
//   EVERY: 0 = every word; else clocks: of each channel one word in that time, the first that comes.
`default_nettype none
module wf_taps_v1 #(parameter integer N = 2, parameter [32*N-1:0] EVERY = 0) (input wire clk, input wire rst, input wire [N-1:0] p, input wire [32*N-1:0] w, output wire qv, output wire [3:0] at, output wire [31:0] q, input wire qr, output reg [15:0] n_lost);
    wire [N-1:0] v, room, want; wire [32*N-1:0] h; reg [3:0] sel; reg some; integer i, j; initial n_lost = 0;
    always @* begin sel = 0; some = 0; for (i = N - 1; i >= 0; i = i - 1) if (v[i]) begin sel = i[3:0]; some = 1; end end
    assign qv = some; assign at = sel; assign q = h[32*sel +: 32]; wire [N-1:0] lost = p & want & ~room; reg [3:0] many; initial many = 0; always @* begin many = 0; for (j = 0; j < N; j = j + 1) many = many + lost[j]; end
    always @(posedge clk) if (rst) n_lost <= 0; else n_lost <= n_lost + many;
    genvar g; generate for (g = 0; g < N; g = g + 1) begin : t
        if (EVERY[32*g +: 32] == 0) assign want[g] = 1'b1;
        else begin : e reg [31:0] c = 0; reg [15:0] had = 0; wire end_ = (c == EVERY[32*g +: 32] - 1); wire [3:0] ch = w[32*g+28 +: 4]; assign want[g] = !had[ch];
            always @(posedge clk) begin c <= (rst || end_) ? 32'd0 : c + 1'b1; if (rst || end_) had <= 0; else if (p[g] && room[g]) had[ch] <= 1'b1; end end
        wf_joint_v1 #(.AW(4)) k (.clk(clk), .rst(rst), .wr(p[g] && want[g] && room[g]), .wd(w[32*g +: 32]), .room(room[g]), .v(v[g]), .q(h[32*g +: 32]), .rd(qr && some && sel == g), .peak(), .over());
    end endgenerate
endmodule
`default_nettype wire
