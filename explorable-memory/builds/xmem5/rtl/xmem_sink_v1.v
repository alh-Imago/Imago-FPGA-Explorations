// xmem_sink_v1 - from the wirefab's 1-bit sinks to the explorable memory's 32-bit cells
//
// Each sink has a double buffer: a 32-bit shift register that fills one bit a clock, and a holding register behind it that
// waits for the memory. While one word waits the next can already come in. Only if that one is complete too does in_ready
// go low; the sink then takes no more bits and the path waits, so nothing is lost. The sinks take turns at the memory.
//
// Sink side, as wf_det_adapter and wf_sc_adapter in the core repository (port-form sink, wf_sinkp): in_vld, in_bit (lowest
// bit first), in_tail, in_ready. A word ends at its 32nd bit; one cut short by an early tail is dropped and counted.
//
// Which row a word goes to: the ID the sink holds, kid = {valid, id[7:0]} exactly as cfg_kid in wf_mut2 (written from the
// sink table: 0x10 + channel, or + 16 per group member), of which the low four bits are the channel. A sink without an ID
// (valid = 0) uses the channel in bits 31:28 of the word. The value is bits 23:0. The protocol code (bits 27:25) is not kept.
`default_nettype none
module xmem_sink_v1 #(parameter N = 16) (
    input  wire             clk, input wire rst,
    input  wire [N-1:0]     in_vld, input wire [N-1:0] in_bit, input wire [N-1:0] in_tail, output wire [N-1:0] in_ready,
    input  wire [9*N-1:0]   kid,
    output reg              out_valid, input wire out_ready, output reg [3:0] out_sensor, output reg [23:0] out_value,
    output reg  [15:0]      n_short,
    output wire             empty              // no whole word is waiting anywhere in here
);
    wire [N-1:0] hv, pend, shrt; wire [28*N-1:0] held; reg [N-1:0] take;
    genvar g;
    generate for (g = 0; g < N; g = g + 1) begin : s
        reg [31:0] sh; reg [4:0] bc; reg h, p, e; reg [27:0] w;
        wire [31:0] full = {in_bit[g], sh[31:1]};
        wire bitin = in_vld[g] && in_ready[g], last = bitin && (bc == 5'd31), room = !h || take[g];
        wire [8:0] k = kid[9*g +: 9];
        assign in_ready[g] = !p; assign hv[g] = h; assign pend[g] = p; assign held[28*g +: 28] = w; assign shrt[g] = e;
        function [27:0] pick(input [31:0] x, input [8:0] id); pick = {id[8] ? id[3:0] : x[31:28], x[23:0]}; endfunction
        always @(posedge clk) begin
            e <= 0;
            if (rst) begin bc <= 0; h <= 0; p <= 0; end
            else begin
                if (take[g]) h <= 0;
                if (p && room) begin w <= pick(sh, k); h <= 1; p <= 0; end
                if (bitin) begin
                    sh <= full; bc <= bc + 5'd1;
                    if (last) begin if (room) begin w <= pick(full, k); h <= 1; end else p <= 1; end
                    else if (in_tail[g]) begin bc <= 0; e <= 1; end
                end
            end
        end
    end endgenerate

    // take the held words in turn, one sink looked at each clock
    reg [3:0] t; integer i; reg [4:0] ns;
    always @* begin ns = 0; for (i = 0; i < N; i = i + 1) ns = ns + shrt[i]; end
    wire [3:0] tn = (t == N - 1) ? 4'd0 : t + 4'd1;
    always @* begin take = 0; if (hv[t] && (!out_valid || out_ready)) take[t] = 1'b1; end
    always @(posedge clk) begin
        if (rst) begin t <= 0; out_valid <= 0; n_short <= 0; end
        else begin
            if (out_valid && out_ready) out_valid <= 0;
            if (|take) begin out_valid <= 1; {out_sensor, out_value} <= held[28*t +: 28]; end
            if (!out_valid || out_ready) t <= tn;
            n_short <= n_short + ns;
        end
    end
    assign empty = !(|hv) && !(|pend) && !out_valid;
endmodule
`default_nettype wire
