// wf_servo_v1.v (front, block route): a value turns a servo: one pulse in every FRAME clocks, its width worked out from the newest value: (value * K + O) / 2^16 clocks, never below LO or above HI (the end stops).
//   It takes a word at every clock and never holds anything up. Other names are left out. The width changes only between two pulses.
//   Before the first value there is no pulse: the servo stays loose. When no value has come for QUIET clocks: MODE 0 stays where it is, 1 no more pulses (loose), 2 goes to SAFE. With the next value it goes on. live is 1 while values come.
`default_nettype none
module wf_servo_v1 #(parameter [7:0] NAME = 0, parameter [31:0] K = 0, parameter NEG = 0, parameter [63:0] O = 0, parameter [19:0] LO = 13500, HI = 67500, SAFE = 40500, parameter [19:0] FRAME = 540000, parameter [31:0] QUIET = 27000000, parameter [1:0] MODE = 2) (
    input wire clk, input wire rst, input wire v, input wire [31:0] w, output reg pwm, output wire live);
    reg h = 0; reg [31:0] hw = 0; reg fresh = 0; reg [23:0] kept = 0;                         // the newest value, until the sum takes it
    reg [1:0] st = 0; reg [23:0] m = 0; reg [55:0] a = 0, p = 0; reg neg = 0; reg signed [63:0] x = 0;
    reg have = 0; reg [19:0] want = 0, now = 0, f = 0; reg [31:0] c = 0; reg quiet = 0; initial pwm = 0;
    wire hit = h && ({hw[27:24], hw[31:28]} == NAME); wire signed [63:0] part = {8'd0, p}; wire signed [47:0] r = x[63:16]; assign live = have && !quiet;
    wire [19:0] next = !have ? 20'd0 : !quiet || MODE == 0 ? want : MODE == 1 ? 20'd0 : SAFE;
    always @(posedge clk) begin
        h <= v; hw <= w; if (hit) kept <= hw[23:0];
        pwm <= !rst && (f < now);
        if (rst) begin fresh <= 0; st <= 0; have <= 0; quiet <= 0; c <= 0; f <= 0; now <= 0; end
        else begin
            if (hit) begin fresh <= 1'b1; c <= 0; quiet <= 1'b0; end
            else begin if (st == 0) fresh <= 1'b0; if (c == QUIET) quiet <= 1'b1; else c <= c + 1'b1; end
            case (st)
                0: if (fresh) begin m <= kept[23] ? -kept : kept; neg <= kept[23] ^ NEG; a <= {24'd0, K}; p <= 0; st <= 1; end
                1: if (m == 0) begin x <= $signed(O) + (neg ? -part : part); st <= 2; end else begin if (m[0]) p <= p + a; a <= a << 1; m <= m >> 1; end
                default: begin want <= (r < $signed({28'd0, LO})) ? LO : (r > $signed({28'd0, HI})) ? HI : r[19:0]; have <= 1'b1; st <= 0; end
            endcase
            if (f == FRAME - 1) begin f <= 0; now <= next; end else f <= f + 1'b1;
        end
    end
endmodule
`default_nettype wire
