// brg_obuf_v1.v (bridges, build brg3): the buffer on the way out (Alan, 28 Dec 2026): a reading is kept ONCE, with a mark for each out it still has to go to; the slot is free when no mark is left.
//   Out list: four entries for each channel, {use, bus, identifier[10:0]}. So a reading can go to several buses and to several units on one bus.
//   With the wirefab the split to different buses is the fork's work and each bus has a buffer of its own; here one buffer serves both buses.
//   Slots stay in order of arrival, 0 = oldest. A bus takes the oldest slot that has a mark for it, lowest entry first. The mark goes when the OUT half takes the reading.
//   Sequence number: every reading of a channel gets the next one, also when it is not sent. A receiver thus sees from a gap that it missed one.
//   What can go wrong, always reported (ev, ev_kind, ev_data; held until ev_r):
//     "W" {marks, channel}  a newer reading of the channel came, the marks still left on the older one are dropped (only for channels set to 'newest', otherwise every reading is sent)
//     "G" {marks, channel}  a reading waited longer than tmax ticks: given up for the outs still marked. So a stopped bus can not hold the slots for ever
//     "F" channel           all slots (limit) in use: the new reading is not kept
//     "Q" channel           the channel has no out
//   peak = most slots in use at one time. A tick is 256 clocks.
`default_nettype none
module brg_obuf_v1 #(parameter integer NS = 8) (
    input  wire clk, input wire rst, input wire zero,                                       // zero: counters and sequence numbers to 0
    input  wire l_we, input wire [5:0] l_a, input wire [12:0] l_d,                          // out list: address {channel, entry}
    input  wire [15:0] newest, input wire [3:0] limit, input wire [15:0] tmax,
    input  wire [31:0] word, input wire wv, output wire wr,
    output reg  [23:0] o_value, output reg [10:0] o_ident, output reg [15:0] o_seq, output reg [1:0] o_v, input wire [1:0] o_r,   // to the OUT half of bus 0 and 1
    output reg  ev, output reg [7:0] ev_kind, output reg [7:0] ev_data, input wire ev_r,
    output reg  [15:0] n_new, n_gave, n_full, n_none, output reg [3:0] peak, output wire empty);
    reg [12:0] list [0:63]; reg [63:0] use_ = 0, bus_ = 0; always @(posedge clk) if (l_we) begin list[l_a] <= l_d; use_[l_a] <= l_d[12]; bus_[l_a] <= l_d[11]; end
    reg [15:0] sq [0:15];
    // slots
    reg [27:0] sw [0:NS-1]; reg [15:0] ss [0:NS-1]; reg [3:0] sm [0:NS-1]; reg [3:0] sb [0:NS-1]; reg [15:0] sa [0:NS-1]; reg [3:0] n = 0;
    reg [31:0] w = 0; reg hw = 0; assign wr = !hw; wire [3:0] ch = w[31:28]; wire [3:0] cu = use_[{ch, 2'd0} +: 4]; assign empty = (n == 0) && !hw && !ev && (o_v == 0);
    reg [7:0] tk = 0; wire tick = (tk == 8'hFF);
    // what is waiting: found by looking from the newest slot down, so that the oldest one is left standing
    integer i, e; reg f0, fn, fg, fs; reg [3:0] i0, in_, ig, is; reg [1:0] es; reg sbus; reg turn = 0; reg [1:0] go; reg [3:0] mk;
    function [2:0] ones(input [3:0] x); ones = {2'd0, x[0]} + {2'd0, x[1]} + {2'd0, x[2]} + {2'd0, x[3]}; endfunction
    always @* begin
        f0 = 0; fn = 0; fg = 0; i0 = 0; in_ = 0; ig = 0;
        for (i = NS - 1; i >= 0; i = i - 1) if (i < n) begin
            if (sm[i] == 0) begin f0 = 1; i0 = i; end
            else begin if (sw[i][27:24] == ch) begin fn = 1; in_ = i; end if (sa[i] >= tmax) begin fg = 1; ig = i; end end
        end
        // a bus that can take a frame and has a mark; the two buses in turn
        go = 0;
        for (i = 0; i < NS; i = i + 1) if (i < n) begin if ((sm[i] & sb[i]) != 0) go[1] = 1; if ((sm[i] & ~sb[i]) != 0) go[0] = 1; end
        go = go & o_r & ~o_v; sbus = go[turn] ? turn : !turn; fs = (go != 0); is = 0; mk = 0; es = 0;
        for (i = NS - 1; i >= 0; i = i - 1) if (i < n && (sm[i] & (sbus ? sb[i] : ~sb[i])) != 0) begin is = i; mk = sm[i] & (sbus ? sb[i] : ~sb[i]); end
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
                hw <= 0; sq[ch] <= sq[ch] + 16'd1; sw[n] <= {ch, w[23:0]}; ss[n] <= sq[ch]; sm[n] <= cu; sb[n] <= bus_[{ch, 2'd0} +: 4]; sa[n] <= 0; n <= n + 4'd1; if (n + 4'd1 > peak) peak <= n + 4'd1;
            end else if (fs) begin
                sm[is][es] <= 0; o_value <= sw[is][23:0]; o_seq <= ss[is]; o_ident <= list[{sw[is][27:24], es}][10:0]; o_v <= sbus ? 2'b10 : 2'b01; turn <= !sbus;
            end
        end
        if (rst || zero) begin n_new <= 0; n_gave <= 0; n_full <= 0; n_none <= 0; peak <= 0; for (i = 0; i < 16; i = i + 1) sq[i] <= 0; end
    end
endmodule
`default_nettype wire
