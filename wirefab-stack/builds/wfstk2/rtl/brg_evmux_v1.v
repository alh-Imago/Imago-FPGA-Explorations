// brg_evmux_v1.v (build wfstk2): the reports of several OUT buffers as one stream. The buffer's number goes into bits 7 and 5 of the kind, which are 0 in "W" "G" "F" "Q". One buffer at a time; the others keep their report until it is their turn.
`default_nettype none
module brg_evmux_v1 #(parameter integer N = 3) (input wire [N-1:0] be, input wire [8*N-1:0] bk, input wire [8*N-1:0] bd, output wire [N-1:0] br, output reg e, output reg [7:0] k, output reg [7:0] d, input wire r);
    integer i; reg [1:0] s; always @* begin e = 0; s = 0; for (i = N - 1; i >= 0; i = i - 1) if (be[i]) begin e = 1; s = i; end k = bk[8*s +: 8] | {s[1], 1'b0, s[0], 5'd0}; d = bd[8*s +: 8]; end
    assign br = (e && r) ? ({{(N-1){1'b0}}, 1'b1} << s) : {N{1'b0}};
endmodule
`default_nettype wire
