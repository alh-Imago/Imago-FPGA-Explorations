// wf_scale_v1.v (front, block route): a raw number becomes a number in the unit wanted: (raw * K + O) / 2^SH, rounded, for each of M names; other words go through as they came.
//   One entry for each name, entry 0 in the lowest bits: NAME and NEW = {group, channel} before and after, K without sign, NEG its sign, O with the half for rounding in it. The PC works them out (units_v1.py); here it is one multiplication, one addition and a shift, done bit by bit: small, and about 110 clocks a word at most.
//   A result that does not fit 24 bits with sign stays at the end of the range, and clip is 1 for a clock.
`default_nettype none
module wf_scale_v1 #(parameter integer M = 1, parameter [8*M-1:0] NAME = 0, parameter [8*M-1:0] NEW = 0, parameter [32*M-1:0] K = 0, parameter [M-1:0] NEG = 0, parameter [6*M-1:0] SH = 0, parameter [64*M-1:0] O = 0) (
    input wire clk, input wire rst, input wire v, input wire [31:0] w, output wire r, output wire qv, output wire [31:0] q, input wire qr, output reg clip);
    localparam IDLE = 0, FIND = 1, MUL = 2, ADD = 3, SHIFT = 4, END = 5, OUT = 6;
    reg [2:0] st = IDLE; reg [31:0] h = 0; reg [4:0] i = 0; reg [23:0] m = 0; reg [55:0] a = 0, p = 0; reg neg = 0; reg [5:0] s = 0; reg signed [63:0] x = 0;
    assign r = (st == IDLE) && !rst; assign qv = (st == OUT); assign q = h; initial clip = 0;
    wire signed [63:0] part = {8'd0, p}; wire fits = (x[63:23] == {41{x[63]}});
    always @(posedge clk) begin clip <= 0;
        if (rst) st <= IDLE;
        else case (st)
            IDLE: if (v) begin h <= w; i <= 0; st <= FIND; end
            FIND: if (NAME[8*i +: 8] == {h[27:24], h[31:28]}) begin m <= h[23] ? -h[23:0] : h[23:0]; a <= {24'd0, K[32*i +: 32]}; p <= 0; neg <= h[23] ^ NEG[i]; s <= SH[6*i +: 6]; st <= MUL; end
                  else if (i == M - 1) st <= OUT; else i <= i + 1'b1;
            MUL: if (m == 0) st <= ADD; else begin if (m[0]) p <= p + a; a <= a << 1; m <= m >> 1; end
            ADD: begin x <= $signed(O[64*i +: 64]) + (neg ? -part : part); st <= SHIFT; end
            SHIFT: if (s == 0) st <= END; else begin x <= x >>> 1; s <= s - 1'b1; end
            END: begin h <= {NEW[8*i +: 4], NEW[8*i+4 +: 4], fits ? x[23:0] : {x[63], {23{!x[63]}}}}; clip <= !fits; st <= OUT; end
            default: if (qr) st <= IDLE;
        endcase end
endmodule
`default_nettype wire
