// in_frame_v1.v (bridges, picker): protocol IN block that follows a DESCRIPTION: the layout of a message is a list of steps (PROG), made by library_v1.py from the user's answers. No new Verilog for a new protocol.
//   Plugs as in in_modbus_v1. Table entry {in use, address[10:0]}. A protocol without an address has the address 0.
//   One step for each byte: {op[3:0], summed, last, 2'b0, arg[7:0]}, first step in the lowest bits:
//     0 fixed byte arg   1 address byte arg (0 = lowest)   2 value byte arg   3 counter byte arg   4 any byte   5 check byte arg   6 decimal address (1 to 4 digits)   7 decimal value (PLACES digits after the point)   8 check as hex digit arg (0 = lowest)
//   Steps 6 and 7 take characters until one that does not belong to a number; that one must fit the next step (a fixed one).
//   Refused: 1 check, 2 format, 3 address not in the table, 4 cut short (silence of GAP clocks, or a new start mark), 5 value over 24 bits. ev_jump: the counter in the message jumped.
//   MARK: the message begins with a fixed byte; after an error the next such byte is taken as a new start. UNIQ: this byte occurs nowhere else in a message, so it always is a new start. Without MARK an error ends with silence.
`default_nettype none
module in_frame_v1 #(parameter [23:0] GAP = 24'd16709, parameter integer N = 9, parameter [639:0] PROG = 0, parameter integer CK = 0, parameter [15:0] POLY = 0, parameter [15:0] INIT = 0, parameter [15:0] XOROUT = 0,
    parameter integer VBYTES = 4, parameter SIGNED = 1, parameter TEXT = 0, parameter integer PLACES = 0, parameter integer CBYTES = 0, parameter MARK = 0, parameter UNIQ = 0) (
    input wire clk, input wire rst, input wire cfg_we, input wire [3:0] cfg_a, input wire [11:0] cfg_d, input wire [7:0] b, input wire bv,
    output reg wv, output reg [31:0] word, output reg ev_bad, output reg [2:0] ev_why, output reg ev_jump, output reg [3:0] ev_jn);
    // CK: 0 none, 1 xor, 2 sum, 3 CRC-16 lowest bit first (POLY mirrored), 4 CRC-16 highest bit first
    function [15:0] ckf(input [15:0] c, input [7:0] d); integer i; reg [15:0] x; begin
        case (CK) 1: x = {8'd0, c[7:0] ^ d}; 2: x = {8'd0, c[7:0] + d};
            3: begin x = c ^ {8'd0, d}; for (i = 0; i < 8; i = i + 1) x = x[0] ? (x >> 1) ^ POLY : x >> 1; end
            4: begin x = c ^ {d, 8'd0}; for (i = 0; i < 8; i = i + 1) x = x[15] ? (x << 1) ^ POLY : x << 1; end
            default: x = 16'd0; endcase ckf = x; end endfunction
    reg [11:0] t [0:15]; reg [15:0] last [0:15]; reg [15:0] seen = 0; integer i; initial for (i = 0; i < 16; i = i + 1) begin t[i] = 0; last[i] = 0; end always @(posedge clk) if (cfg_we) t[cfg_a] <= cfg_d;
    reg act = 0, hunt = 0, look = 0; reg [5:0] p = 0; reg [15:0] ck = 0, cr = 0, id = 0, sq = 0; reg [31:0] v = 0; reg [3:0] nd = 0, np = 0; reg neg = 0, over = 0, pt = 0; reg [23:0] quiet = 0;
    // the step for this byte; a number that is complete gives the byte to the next step
    wire [5:0] p0 = act ? p : 6'd0; wire [15:0] s0 = PROG[16*p0 +: 16]; wire dig = (b >= "0" && b <= "9"); wire [3:0] n0 = act ? nd : 4'd0, np0 = act ? np : 4'd0; wire neg0 = act && neg, pt0 = act && pt; wire da = s0[15:12] == 4'd6, dv = s0[15:12] == 4'd7;
    wire mine = da ? dig : dv ? (dig || (b == "-" && n0 == 0 && !neg0) || (b == "." && PLACES != 0 && n0 != 0 && !pt0)) : 1'b1;
    wire full = da ? (n0 != 0) : (PLACES == 0) ? (n0 != 0) : (pt0 && np0 == PLACES);
    wire [5:0] pe = mine ? p0 : p0 + 6'd1; wire [15:0] s = PROG[16*pe +: 16]; wire [3:0] op = s[15:12]; wire hexl = (b >= "A" && b <= "F");
    wire ok = (!mine && !full) ? 1'b0 : (op == 4'd0) ? (b == s[7:0]) : (op == 4'd6) ? (n0 != 4'd4) : (op == 4'd7) ? !(dig && pt0 && np0 == PLACES) : (op == 4'd8) ? (dig || hexl) : 1'b1;
    wire mark = MARK && b == PROG[7:0]; wire begins = mark && (!act || UNIQ); wire [15:0] ck0 = act && !begins ? ck : INIT; wire [15:0] sb = begins ? PROG[15:0] : s;
    // the end of a message
    wire [15:0] cx = ck ^ XOROUT; wire ck_ok = (CK == 0) || ((CK <= 2) ? cr[7:0] == cx[7:0] : cr == cx);
    reg hit; reg [3:0] hn; always @* begin hit = 0; hn = 0; for (i = 15; i >= 0; i = i - 1) if (t[i] == {1'b1, id[10:0]} && id[15:11] == 0) begin hit = 1; hn = i; end end
    wire sg = SIGNED && !TEXT && v[8*VBYTES-1]; wire [32:0] mask = (33'd1 << (8 * VBYTES)) - 33'd1; wire [32:0] vx = TEXT ? (neg ? 33'd0 - {1'b0, v} : {1'b0, v}) : sg ? ({1'b0, v} | ~mask) : {1'b0, v}; wire big = over || !(vx[32:23] == 10'd0 || vx[32:23] == 10'h3FF);
    wire [15:0] cm = (CBYTES == 1) ? 16'h00FF : 16'hFFFF;
    always @(posedge clk) begin
        wv <= 0; ev_bad <= 0; ev_jump <= 0; look <= 0;
        if (rst) begin act <= 0; hunt <= 0; quiet <= 0; seen <= 0; end
        else begin
            if (cfg_we) seen[cfg_a] <= 0;
            if (bv) quiet <= 0; else if (quiet != GAP) quiet <= quiet + 24'd1;
            if (!bv && quiet == GAP - 24'd1) begin if (act) begin ev_bad <= 1; ev_why <= 3'd4; end act <= 0; hunt <= 0; end
            if (bv && (begins || !hunt)) begin
                if (begins || (ok && !act)) begin id <= 0; v <= 0; sq <= 0; nd <= 0; np <= 0; neg <= 0; over <= 0; pt <= 0; end
                if (begins) begin if (act) begin ev_bad <= 1; ev_why <= 3'd4; end act <= 1; hunt <= 0; p <= 6'd1; ck <= sb[11] ? ckf(INIT, b) : INIT; end
                else if (!ok) begin ev_bad <= 1; ev_why <= 3'd2; if (mark) begin act <= 1; p <= 6'd1; id <= 0; v <= 0; sq <= 0; nd <= 0; np <= 0; neg <= 0; over <= 0; pt <= 0; ck <= PROG[11] ? ckf(INIT, b) : INIT; end else begin act <= 0; hunt <= 1; end end
                else begin
                    act <= !s[10]; look <= s[10]; ck <= s[11] ? ckf(ck0, b) : ck0; p <= (op == 4'd6 || op == 4'd7) ? pe : pe + 6'd1; if (!mine) begin nd <= 0; np <= 0; pt <= 0; end
                    case (op)
                        4'd1: id[8*s[0] +: 8] <= b;
                        4'd2: v[8*s[1:0] +: 8] <= b;
                        4'd3: sq[8*s[0] +: 8] <= b;
                        4'd5: cr[8*s[0] +: 8] <= b;
                        4'd8: cr[4*s[1:0] +: 4] <= dig ? b[3:0] : b[3:0] + 4'd9;
                        4'd6: begin id <= (act ? id : 16'd0) * 16'd10 + {12'd0, b[3:0]}; nd <= n0 + 4'd1; end
                        4'd7: if (dig) begin v <= {8'd0, (act ? v[23:0] : 24'd0)} * 32'd10 + {28'd0, b[3:0]}; if (n0 == 4'd7) over <= 1; else nd <= n0 + 4'd1; if (pt0) np <= np0 + 4'd1; end else if (b == "-") neg <= 1; else pt <= 1;
                        default: ;
                    endcase
                end
            end
            if (look) begin
                if (!ck_ok) begin ev_bad <= 1; ev_why <= 3'd1; end
                else if (!hit) begin ev_bad <= 1; ev_why <= 3'd3; end
                else begin
                    if (CBYTES != 0) begin last[hn] <= sq; seen[hn] <= 1; if (seen[hn] && ((sq ^ (last[hn] + 16'd1)) & cm) != 0) begin ev_jump <= 1; ev_jn <= hn; end end
                    if (big) begin ev_bad <= 1; ev_why <= 3'd5; end else begin wv <= 1; word <= {hn, 3'b100, 1'b0, vx[23:0]}; end
                end
            end
        end
    end
endmodule
`default_nettype wire
