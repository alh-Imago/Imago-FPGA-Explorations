// brg_obuf_v3.v (bridges, picker): brg_obuf_v2.v (left as it ran on the card) with ONE change (Alan, 29 Dec 2026): on a channel set to 'newest' the last reading is kept for as long as it takes.
//   It is given up only if it is older than tmax AND a new reading needs its slot. So a stopped line still can not keep the other lines from working. For all other channels nothing changed.
// Was: brg_obuf_v2.v (bridges, picker): brg_obuf_v1.v (build brg3, left as it ran on the card) for 1 to 4 lines out (NB) instead of 2. Out list entry {use, line[1:0], identifier[10:0]}.
// The buffer on the way out (Alan, 28 Dec 2026): a reading is kept ONCE, with a mark for each out it still has to go to; the slot is free when no mark is left.
//   Out list: four entries for each channel, {use, line[1:0], identifier[10:0]}. So a reading can go to several buses and to several units on one bus.
//   With the wirefab the split to different buses is the fork's work and each bus has a buffer of its own; here one buffer serves both buses.
//   Slots stay in order of arrival, 0 = oldest. A bus takes the oldest slot that has a mark for it, lowest entry first. The mark goes when the OUT half takes the reading.
//   Sequence number: every reading of a channel gets the next one, also when it is not sent. A receiver thus sees from a gap that it missed one.
//   What can go wrong, always reported (ev, ev_kind, ev_data; held until ev_r):
//     "W" {marks, channel}  a newer reading of the channel came, the marks still left on the older one are dropped (only for channels set to 'newest', otherwise every reading is sent)
//     "G" {marks, channel}  a reading waited longer than tmax ticks: given up for the outs still marked (on a 'newest' channel only when its slot is needed). So a stopped bus can not hold the slots for ever
//     "F" channel           all slots (limit) in use: the new reading is not kept
//     "Q" channel           the channel has no out
//   peak = most slots in use at one time. A tick is 256 clocks.
`default_nettype none
module brg_obuf_v3 #(parameter integer NS = 8, parameter integer NB = 2) (
    input  wire clk, input wire rst, input wire zero,                                       // zero: counters and sequence numbers to 0
    input  wire l_we, input wire [5:0] l_a, input wire [13:0] l_d,                          // out list: address {channel, entry}
    input  wire [15:0] newest, input wire [3:0] limit, input wire [15:0] tmax,
    input  wire [31:0] word, input wire wv, output wire wr,
    output reg  [23:0] o_value, output reg [10:0] o_ident, output reg [15:0] o_seq, output reg [NB-1:0] o_v, input wire [NB-1:0] o_r,   // to the OUT blocks
    output reg  ev, output reg [7:0] ev_kind, output reg [7:0] ev_data, input wire ev_r,
    output reg  [15:0] n_new, n_gave, n_full, n_none, output reg [3:0] peak, output wire empty, output wire [3:0] used);
    reg [13:0] list [0:63]; reg [63:0] use_ = 0; reg [127:0] bus_ = 0; always @(posedge clk) if (l_we) begin list[l_a] <= l_d; use_[l_a] <= l_d[13]; bus_[{l_a, 1'b0} +: 2] <= l_d[12:11]; end
    reg [15:0] sq [0:15];
    // slots
    reg [27:0] sw [0:NS-1]; reg [15:0] ss [0:NS-1]; reg [3:0] sm [0:NS-1]; reg [7:0] sb [0:NS-1]; reg [15:0] sa [0:NS-1]; reg [3:0] n = 0;
    reg [31:0] w = 0; reg hw = 0; assign wr = !hw; wire [3:0] ch = w[31:28]; wire [3:0] cu = use_[{ch, 2'd0} +: 4]; assign used = n; assign empty = (n == 0) && !hw && !ev && (o_v == 0);
    reg [7:0] tk = 0; wire tick = (tk == 8'hFF);
    // what is waiting: found by looking from the newest slot down, so that the oldest one is left standing
    integer i, e; reg f0, fn, fg, fs; reg [3:0] i0, in_, ig, is; reg [1:0] es; reg [1:0] sbus; reg [1:0] turn = 0; reg [NB-1:0] go; reg [3:0] mk; integer b;
    function [3:0] at(input [7:0] x, input [1:0] y); at = {x[7:6] == y, x[5:4] == y, x[3:2] == y, x[1:0] == y}; endfunction          // which of the four entries go to line y
    function [2:0] ones(input [3:0] x); ones = {2'd0, x[0]} + {2'd0, x[1]} + {2'd0, x[2]} + {2'd0, x[3]}; endfunction
    reg fc; always @* begin fc = 0; for (i = 0; i < NS; i = i + 1) if (i < n && sm[i] != 0 && sw[i][27:24] == ch) fc = 1; end                  // this channel has a slot already
    wire need = hw && cu != 0 && n >= limit && !(newest[ch] && fc);                        // a new reading that finds no slot
    always @* begin
        f0 = 0; fn = 0; fg = 0; i0 = 0; in_ = 0; ig = 0;
        for (i = NS - 1; i >= 0; i = i - 1) if (i < n) begin
            if (sm[i] == 0) begin f0 = 1; i0 = i; end
            else begin if (sw[i][27:24] == ch) begin fn = 1; in_ = i; end if (sa[i] >= tmax && (need || !newest[sw[i][27:24]])) begin fg = 1; ig = i; end end
        end
        // a bus that can take a frame and has a mark; the lines in turn
        go = 0;
        for (b = 0; b < NB; b = b + 1) for (i = 0; i < NS; i = i + 1) if (i < n && (sm[i] & at(sb[i], b)) != 0) go[b] = 1;
        go = go & o_r & ~o_v; sbus = 0; fs = (go != 0); is = 0; mk = 0; es = 0;
        for (b = NB - 1; b >= 0; b = b - 1) if (go[b]) sbus = b;
        for (b = NB - 1; b >= 0; b = b - 1) if (go[b] && b >= turn) sbus = b;
        for (i = NS - 1; i >= 0; i = i - 1) if (i < n && (sm[i] & at(sb[i], sbus)) != 0) begin is = i; mk = sm[i] & at(sb[i], sbus); end
        for (e = 3; e >= 0; e = e - 1) if (mk[e]) es = e;
    end
    wire free_ev = !ev || ev_r;
    always @(posedge clk) begin
        tk <= tk + 8'd1; if (ev_r) ev <= 0; o_v <= o_v & ~o_r;
        if (rst) begin n <= 0; hw <= 0; ev <= 0; o_v <= 0; tk <= 0; end
        else begin
            if (tick) for (i = 0; i < NS; i = i + 1) if (sa[i] != 16'hFFFF) sa[i] <= sa[i] + 16'd1;
            if (wv && !hw) begin w <= word; hw <= 1; end
            // one step a clock, first that applies
            if (f0) begin                                                                    // a slot without marks: close the gap
                for (i = 0; i < NS - 1; i = i + 1) if (i >= i0) begin sw[i] <= sw[i+1]; ss[i] <= ss[i+1]; sm[i] <= sm[i+1]; sb[i] <= sb[i+1]; sa[i] <= sa[i+1] + (tick && sa[i+1] != 16'hFFFF); end
                n <= n - 4'd1;
            end else if (fg) begin
                if (free_ev) begin sm[ig] <= 0; n_gave <= n_gave + ones(sm[ig]); ev <= 1; ev_kind <= "G"; ev_data <= {sm[ig], sw[ig][27:24]}; end
            end else if (hw && newest[ch] && fn && cu != 0) begin
                if (free_ev) begin sm[in_] <= 0; n_new <= n_new + ones(sm[in_]); ev <= 1; ev_kind <= "W"; ev_data <= {sm[in_], ch}; end
            end else if (hw && (cu == 0 || n >= limit)) begin
                if (free_ev) begin
                    hw <= 0; sq[ch] <= sq[ch] + 16'd1; ev <= 1; ev_kind <= (cu == 0) ? "Q" : "F"; ev_data <= {4'd0, ch};
                    if (cu == 0) n_none <= n_none + 16'd1; else n_full <= n_full + 16'd1;
                end
            end else if (hw) begin
                hw <= 0; sq[ch] <= sq[ch] + 16'd1; sw[n] <= {ch, w[23:0]}; ss[n] <= sq[ch]; sm[n] <= cu; sb[n] <= bus_[{ch, 3'd0} +: 8]; sa[n] <= 0; n <= n + 4'd1; if (n + 4'd1 > peak) peak <= n + 4'd1;
            end else if (fs) begin
                sm[is][es] <= 0; o_value <= sw[is][23:0]; o_seq <= ss[is]; o_ident <= list[{sw[is][27:24], es}][10:0]; o_v <= 1 << sbus; turn <= (sbus == NB - 1) ? 2'd0 : sbus + 2'd1;
            end
        end
        if (rst || zero) begin n_new <= 0; n_gave <= 0; n_full <= 0; n_none <= 0; peak <= 0; for (i = 0; i < 16; i = i + 1) sq[i] <= 0; end
    end
endmodule
`default_nettype wire
