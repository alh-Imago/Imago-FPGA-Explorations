// brg_events_v1.v (bridges, picker): all reports of a bridge as one stream of {kind, data}, held until taken (ev_r). What comes as a pulse waits in a register of its own.
//   "X" {line, 0, why}  a frame refused by a protocol IN block       "J" {line, number}  the sender's sequence number jumped
//   "U" {line, number}  a reading whose number has no channel        "N" {line, number}  a reading refused by a protocol OUT block: the value does not fit
//   and what the buffer reports ("W" "G" "F" "Q"), see brg_obuf_v2.v.      lost: a report came while the one before of the same kind and line still waited
`default_nettype none
module brg_events_v1 #(parameter integer NI = 3, parameter integer NO = 2) (input wire clk, input wire rst,
    input wire [NI-1:0] xb, input wire [3*NI-1:0] xw, input wire [NI-1:0] xj, input wire [4*NI-1:0] xn, input wire un, input wire [5:0] ua, input wire [NO-1:0] no, input wire [4*NO-1:0] nn,
    input wire be, input wire [7:0] bk, input wire [7:0] bd, output wire br, output reg ev, output reg [7:0] ev_k, output reg [7:0] ev_d, input wire ev_r, output reg lost);
    localparam integer NP = 2 * NI + 1 + NO; reg [NP-1:0] p = 0; reg [7:0] k [0:NP-1]; reg [7:0] d [0:NP-1]; wire [NP-1:0] in = {no, un, xj, xb}; reg any; reg [3:0] s; integer j; wire free = !ev || ev_r;
    always @* begin any = 0; s = 0; for (j = NP - 1; j >= 0; j = j - 1) if (p[j]) begin any = 1; s = j; end end
    assign br = free && !any;
    always @(posedge clk) begin
        lost <= 0; if (ev_r) ev <= 0;
        if (rst) begin p <= 0; ev <= 0; end
        else begin
            if (free && any) begin ev <= 1; ev_k <= k[s]; ev_d <= d[s]; p[s] <= 0; end else if (free && be) begin ev <= 1; ev_k <= bk; ev_d <= bd; end
            for (j = 0; j < NI; j = j + 1) begin
                if (xb[j]) begin p[j] <= 1; k[j] <= "X"; d[j] <= {2'd0, j[1:0], 1'b0, xw[3*j +: 3]}; end
                if (xj[j]) begin p[NI+j] <= 1; k[NI+j] <= "J"; d[NI+j] <= {2'd0, j[1:0], xn[4*j +: 4]}; end
            end
            if (un) begin p[2*NI] <= 1; k[2*NI] <= "U"; d[2*NI] <= {2'd0, ua}; end
            for (j = 0; j < NO; j = j + 1) if (no[j]) begin p[2*NI+1+j] <= 1; k[2*NI+1+j] <= "N"; d[2*NI+1+j] <= {2'd0, j[1:0], nn[4*j +: 4]}; end
            if ((in & p & ~((free && any) ? ({{(NP-1){1'b0}}, 1'b1} << s) : {NP{1'b0}})) != 0) lost <= 1;
        end
    end
endmodule
`default_nettype wire
