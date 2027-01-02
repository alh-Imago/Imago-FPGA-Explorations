// wf_servo_v2.v (front, block route): a servo whose real place comes back (block "joint"). After wf_servo_v1: a value (NAME) says where to, another (SEES) where the arm is; both become a width in clocks, (value * K + O) / 2^16.
//   It starts from where the arm is, and goes no further than STEP clocks of width in a frame: it glides. Never below LO or above HI (the end stops).
//   If it is told to be somewhere and is more than WITHIN away from there for AFTER clocks, something is wrong: state 1. If no place has come for QUIET clocks: state 2. Else 0.
//   LOOSE 1: in state 1 and 2 there are no pulses, the servo lets go. From 1 it comes back when the value asks for a place within WITHIN of where the arm is, from 2 when the place comes again; it starts from the arm each time. LOOSE 0: it only tells.
//   No value for QUIET clocks: MODE 0 stays, 1 lets go, 2 glides to SAFE. The state goes out as a word of the name OUT when it changes, and every TELL clocks.
`default_nettype none
module wf_servo_v2 #(parameter [7:0] NAME = 0, SEES = 1, OUT = 8'hF0, parameter [31:0] K = 0, K2 = 0, parameter NEG = 0, NEG2 = 0, parameter [63:0] O = 0, O2 = 0, parameter [19:0] LO = 13500, HI = 67500, SAFE = 40500, FRAME = 540000, STEP = 270, WITHIN = 6000, parameter [31:0] QUIET = 27000000, AFTER = 54000000, TELL = 13500000, parameter [1:0] MODE = 2, parameter LOOSE = 1) (
    input wire clk, input wire rst, input wire v, input wire [31:0] w, output reg pwm, output reg ov, output reg [31:0] ow, input wire ord);
    reg h = 0; reg [31:0] hw = 0; reg fw = 0, fs = 0; reg [23:0] kw = 0, ks = 0;                 // the newest of both, until the sum takes them
    reg [1:0] st = 0; reg sel = 0, neg = 0; reg [23:0] m = 0; reg [55:0] a = 0, p = 0; reg signed [63:0] x = 0;
    reg hw_ = 0, hs_ = 0; reg [19:0] want = 0, act = 0, told = 0, now = 0, f = 0; reg [31:0] cw = 0, cs = 0, t = 0, tt = 0; reg qw = 0, qs = 0, on = 0, stuck = 0, far = 0, met = 0; reg [1:0] last = 3; initial begin pwm = 0; ov = 0; ow = 0; end
    wire [7:0] nm = {hw[27:24], hw[31:28]}; wire hitw = h && nm == NAME, hits = h && nm == SEES; wire [23:0] pick = fw ? kw : ks; wire signed [63:0] part = {8'd0, p}; wire signed [47:0] r = x[63:16];
    wire [19:0] target = !qw || MODE == 0 ? want : SAFE; wire blind = !hs_ || qs; wire off = !hw_ || (qw && MODE == 1) || (LOOSE && (blind || stuck));
    wire [19:0] here = act < LO ? LO : act > HI ? HI : act; wire tick = f == FRAME - 1; wire [1:0] state = blind ? 2'd2 : stuck ? 2'd1 : 2'd0;
    wire [19:0] next = !on ? (blind ? target : here) : target > told ? (target - told > STEP ? told + STEP : target) : (told - target > STEP ? told - STEP : target);
    always @(posedge clk) begin
        h <= v; hw <= w; if (hitw) kw <= hw[23:0]; if (hits) ks <= hw[23:0];
        pwm <= !rst && (f < now);
        far <= on && !blind && ((told > act ? told - act : act - told) > WITHIN); met <= hw_ && !blind && ((target > act ? target - act : act - target) <= WITHIN);
        if (rst) begin fw <= 0; fs <= 0; st <= 0; hw_ <= 0; hs_ <= 0; qw <= 0; qs <= 0; cw <= 0; cs <= 0; t <= 0; tt <= 0; on <= 0; stuck <= 0; f <= 0; now <= 0; ov <= 0; last <= 3; end
        else begin
            if (hitw) begin fw <= 1'b1; cw <= 0; qw <= 1'b0; end else begin if (st == 0) fw <= 1'b0; if (cw == QUIET) qw <= 1'b1; else cw <= cw + 1'b1; end
            if (hits) begin fs <= 1'b1; cs <= 0; qs <= 1'b0; end else begin if (st == 0 && !fw) fs <= 1'b0; if (cs == QUIET) qs <= 1'b1; else cs <= cs + 1'b1; end
            case (st)
                0: if (fw || fs) begin sel <= !fw; m <= pick[23] ? -pick : pick; neg <= pick[23] ^ (fw ? NEG : NEG2); a <= {24'd0, fw ? K : K2}; p <= 0; st <= 1; end
                1: if (m == 0) begin x <= $signed(sel ? O2 : O) + (neg ? -part : part); st <= 2; end else begin if (m[0]) p <= p + a; a <= a << 1; m <= m >> 1; end
                default: begin
                    if (sel) begin act <= r < 0 ? 20'd0 : r > 48'sd1048575 ? 20'hFFFFF : r[19:0]; hs_ <= 1'b1; end
                    else begin want <= (r < $signed({28'd0, LO})) ? LO : (r > $signed({28'd0, HI})) ? HI : r[19:0]; hw_ <= 1'b1; end
                    st <= 0; end
            endcase
            if (!far) begin t <= 0; if (!LOOSE) stuck <= 1'b0; end else if (t == AFTER) stuck <= 1'b1; else t <= t + 1'b1;
            if (LOOSE && stuck && met) stuck <= 1'b0;
            if (tick) begin f <= 0; on <= !off; told <= off ? here : next; now <= off ? 20'd0 : next; end else f <= f + 1'b1;
            if (ord) ov <= 1'b0;
            tt <= tt == TELL ? tt : tt + 1'b1;
            if ((state != last || tt == TELL) && !ov) begin ov <= 1'b1; ow <= {OUT[3:0], OUT[7:4], 22'd0, state}; last <= state; tt <= 0; end
        end
    end
endmodule
`default_nettype wire
