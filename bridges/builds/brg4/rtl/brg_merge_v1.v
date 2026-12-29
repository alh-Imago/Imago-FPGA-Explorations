// brg_merge_v1.v (bridges, build brg4): several IN blocks, one stream of words (Alan, 29 Dec 2026: many different ins to one out).
//   Each IN has a waiting place for one word; they are taken in turn, so no IN can keep the others out.
//   Map: {IN, own number} -> {in use, channel}. Two lines may both have a unit 1: each gets a channel of its own here. The protocol code and the value are not changed.
//   ev_un, ev_ua: a reading whose number has no channel, {IN, own number}. ev_lost: a word came while the one before still waited.
`default_nettype none
module brg_merge_v1 #(parameter integer NI = 3) (
    input  wire clk, input wire rst, input wire m_we, input wire [5:0] m_a, input wire [4:0] m_d,
    input  wire [NI-1:0] wv, input wire [32*NI-1:0] word, output reg ov, output reg [31:0] ow, input wire ordy,
    output reg  ev_un, output reg [5:0] ev_ua, output reg ev_lost);
    reg [4:0] map [0:63]; integer i; initial for (i = 0; i < 64; i = i + 1) map[i] = 0; always @(posedge clk) if (m_we) map[m_a] <= m_d;
    reg [31:0] h [0:NI-1]; reg [NI-1:0] hv = 0; reg [1:0] turn = 0; reg any; reg [1:0] s; wire [31:0] w = h[s]; wire [4:0] e = map[{s, w[31:28]}]; wire take = any && (!ov || ordy);
    integer j; always @* begin any = 0; s = 0; for (j = NI - 1; j >= 0; j = j - 1) if (hv[j]) begin any = 1; s = j; end      // the first one waiting ...
        for (j = NI - 1; j >= 0; j = j - 1) if (hv[j] && j >= turn) s = j; end                                                      // ... from the one whose turn it is
    always @(posedge clk) begin
        ev_un <= 0; ev_lost <= 0; if (ov && ordy) ov <= 0;
        if (rst) begin hv <= 0; ov <= 0; turn <= 0; end
        else begin
            if (take) begin hv[s] <= 0; turn <= (s == NI - 1) ? 2'd0 : s + 2'd1; ev_ua <= {s, w[31:28]}; if (e[4]) begin ov <= 1; ow <= {e[3:0], w[27:0]}; end else ev_un <= 1; end
            for (i = 0; i < NI; i = i + 1) if (wv[i]) begin if (hv[i] && !(take && s == i)) ev_lost <= 1; else begin h[i] <= word[32*i +: 32]; hv[i] <= 1; end end
        end
    end
endmodule
`default_nettype wire
