// brg_fan_v1.v (bridges, build brg2): one word in, up to four copies out (Alan, 28 Dec: one Modbus unit may have to feed several CAN units or buses).
//   A STAND-IN for the wirefab in this test chip: there, copies to different outputs are the wirefab's fork (core ledger #2038, #2042: one result to two sinks, proven on the Tang);
//   only the second use, several unit numbers on one line, would stay with the OUT half.
//   Route list: four entries for each channel, {use, output[1:0], new channel[3:0]}. Each used entry sends a copy of the word to that output, under the new channel number,
//   so one reading can go to several outputs, and more than once to the same output under different numbers. The value and protocol code are not changed.
//   A queue of 32 words for each output: a slow output does not hold up the others. If its queue is full only its own copy is lost: ev_lost pulse.
//   ev_none pulse with ev_ch: the channel has no used entry, the word went nowhere.
`default_nettype none
module brg_fan_v1 #(parameter integer NP = 3) (
    input  wire clk, input wire rst,
    input  wire rt_we, input wire [5:0] rt_a, input wire [6:0] rt_d,                        // route list: address {channel, entry}
    input  wire [31:0] word, input wire wv, output wire wr,
    output wire [32*NP-1:0] q, output wire [NP-1:0] qv, input wire [NP-1:0] qr,
    output reg  ev_none, output reg [3:0] ev_ch, output reg ev_lost);
    reg [6:0] rt [0:63]; integer i; initial for (i = 0; i < 64; i = i + 1) rt[i] = 7'd0;
    reg [31:0] w = 0; reg [2:0] k = 0; reg run = 0, any = 0; assign wr = !run;
    wire [6:0] e = rt[{w[31:28], k[1:0]}]; wire go = run && !k[2] && e[6]; wire [NP-1:0] full;
    always @(posedge clk) begin
        if (rt_we) rt[rt_a] <= rt_d;
        ev_none <= 0; ev_lost <= 0;
        if (rst) run <= 0;
        else if (!run) begin if (wv) begin w <= word; run <= 1; k <= 0; any <= 0; end end
        else if (k[2]) begin run <= 0; ev_none <= !any; ev_ch <= w[31:28]; end
        else begin k <= k + 3'd1; if (e[6]) any <= 1; if (go && (e[5:4] >= NP || full[e[5:4]])) ev_lost <= 1; end
    end
    genvar g; generate for (g = 0; g < NP; g = g + 1) begin : out
        reg [31:0] m [0:31]; reg [5:0] a = 0, r = 0; wire push = go && (e[5:4] == g) && !full[g];
        assign full[g] = (a - r) == 6'd32; assign qv[g] = (a != r); assign q[32*g +: 32] = m[r[4:0]];
        always @(posedge clk) if (rst) begin a <= 0; r <= 0; end else begin
            if (push) begin m[a[4:0]] <= {e[3:0], w[27:0]}; a <= a + 6'd1; end
            if (qv[g] && qr[g]) r <= r + 6'd1;
        end
    end endgenerate
endmodule
`default_nettype wire
