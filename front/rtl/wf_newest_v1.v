// wf_newest_v1.v (front, block route): in front of a line out. Of each of M names it keeps the newest word until the line has room; other names are left out. It takes a word at every clock and so never holds up what comes before it.
//   NAME: entry 0 in the lowest bits, {group, channel}. What comes out is {number of the entry, 4'd0, value}: the numbers of a line out are its own, because two names may share a channel.
//   EVERY: 0 = each word, as far as the line can follow; else clocks: each name at most once in that time. n_over counts words that a newer one replaced before they were sent.
`default_nettype none
module wf_newest_v1 #(parameter integer M = 2, parameter [8*M-1:0] NAME = 0, parameter [31:0] EVERY = 0) (
    input wire clk, input wire rst, input wire v, input wire [31:0] w, output reg qv, output reg [31:0] q, input wire qr, output reg [15:0] n_over);
    reg [23:0] kept [0:M-1]; reg [M-1:0] fresh = 0, due = {M{1'b1}}; reg [3:0] i = 0; reg h = 0; reg [31:0] hw = 0; reg [31:0] c = 0; integer j, k; initial begin qv = 0; q = 0; n_over = 0; end
    reg hit; reg [3:0] at; always @* begin hit = 0; at = 0; for (j = 0; j < M; j = j + 1) if (NAME[8*j +: 8] == {hw[27:24], hw[31:28]}) begin hit = h; at = j[3:0]; end end
    // a word is chosen only when the line is ready (it says so by itself, not waiting for qv), so it is the newest at that moment
    wire go = fresh[i] && due[i] && !qv && qr; wire tick = (EVERY != 0) && (c == EVERY - 1);
    always @(posedge clk) begin
        h <= v; hw <= w; c <= (rst || tick || EVERY == 0) ? 32'd0 : c + 1'b1;
        if (hit) kept[at] <= hw[23:0];
        if (go) q <= {i, 4'd0, kept[i]};
        if (rst) begin fresh <= 0; due <= {M{1'b1}}; i <= 0; qv <= 0; n_over <= 0; end
        else begin
            if (go) qv <= 1'b1; else if (qr) qv <= 1'b0;
            if (!qv) i <= (i == M - 1) ? 4'd0 : i + 1'b1;
            for (k = 0; k < M; k = k + 1) begin
                if (hit && at == k) fresh[k] <= 1'b1; else if (go && i == k) fresh[k] <= 1'b0;
                if (tick || EVERY == 0) due[k] <= 1'b1; else if (go && i == k) due[k] <= 1'b0;
            end
            if (hit && fresh[at] && !(go && i == at)) n_over <= n_over + 1'b1;
        end
    end
endmodule
`default_nettype wire
