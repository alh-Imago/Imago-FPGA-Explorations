// out_frame_v1.v (bridges, picker): protocol OUT block that follows a description, the counterpart of in_frame_v1 with the same steps. Plugs as in out_modbus_v1; ident = the address (0 to 2047).
//   Step 4 (any byte) sends arg. The counter is the buffer's sequence number. A value that does not fit the message is refused (ev_no). After a message PAUSE clocks pass, from the moment its last byte is taken.
`default_nettype none
module out_frame_v1 #(parameter [23:0] PAUSE = 24'd0, parameter integer N = 9, parameter [639:0] PROG = 0, parameter integer CK = 0, parameter [15:0] POLY = 0, parameter [15:0] INIT = 0, parameter [15:0] XOROUT = 0,
    parameter integer VBYTES = 4, parameter SIGNED = 1, parameter TEXT = 0, parameter integer PLACES = 0) (
    input wire clk, input wire rst, input wire [23:0] value, input wire [10:0] ident, input wire [15:0] seq, input wire wv, output wire wr,
    output reg [7:0] b, output wire bv, output wire blast, input wire br, output reg [15:0] n_ok, output reg ev_no, output reg [3:0] ev_num);
    function [15:0] ckf(input [15:0] c, input [7:0] d); integer i; reg [15:0] x; begin
        case (CK) 1: x = {8'd0, c[7:0] ^ d}; 2: x = {8'd0, c[7:0] + d};
            3: begin x = c ^ {8'd0, d}; for (i = 0; i < 8; i = i + 1) x = x[0] ? (x >> 1) ^ POLY : x >> 1; end
            4: begin x = c ^ {d, 8'd0}; for (i = 0; i < 8; i = i + 1) x = x[15] ? (x << 1) ^ POLY : x << 1; end
            default: x = 16'd0; endcase ckf = x; end endfunction
    function [27:0] add3(input [27:0] x); integer i; begin for (i = 0; i < 7; i = i + 1) add3[4*i +: 4] = (x[4*i +: 4] > 4'd4) ? x[4*i +: 4] + 4'd3 : x[4*i +: 4]; end endfunction
    localparam IDLE = 0, FIT = 1, CONV = 2, ENTER = 3, SEND = 4, QUIET = 5;
    reg [2:0] st = IDLE; reg [23:0] v = 0, m = 0, q = 0; reg [10:0] id = 0; reg [15:0] sq = 0, ck = 0; reg [27:0] d = 0, vd = 0; reg [15:0] ad = 0; reg [4:0] k = 0; reg second = 0; reg [5:0] p = 0; reg [2:0] dk = 0; reg sign = 0, point = 0;
    wire [15:0] s = PROG[16*p +: 16]; wire [3:0] op = s[15:12]; wire [27:0] a3 = add3(d); wire [15:0] cx = ck ^ XOROUT; wire [31:0] vx = {{8{v[23]}}, v}; wire [3:0] hx = cx[4*s[1:0] +: 4];
    wire fits = TEXT || (SIGNED ? (VBYTES >= 3 || (VBYTES == 2 ? (&v[23:15] || ~|v[23:15]) : (&v[23:7] || ~|v[23:7]))) : (!v[23] && (VBYTES >= 3 || (VBYTES == 2 ? ~|v[22:16] : ~|v[22:8]))));
    assign wr = (st == IDLE); assign bv = (st == SEND); wire num = (op == 4'd6 || op == 4'd7); wire more = num && (sign || point || dk != 0); assign blast = bv && s[10] && !more;
    reg [2:0] top; integer i; always @* begin top = (op == 4'd7) ? PLACES : 0; for (i = 0; i < 7; i = i + 1) if (((op == 4'd7) ? vd[4*i +: 4] : (i < 4 ? ad[4*(i & 3) +: 4] : 4'd0)) != 0 && i > top) top = i; end          // first digit to send
    always @* case (op)
        4'd1: b = s[0] ? {5'd0, id[10:8]} : id[7:0];
        4'd2: b = vx[8*s[1:0] +: 8];
        4'd3: b = sq[8*s[0] +: 8];
        4'd5: b = cx[8*s[0] +: 8];
        4'd6: b = {4'h3, ad[4*dk[1:0] +: 4]};
        4'd7: b = sign ? "-" : point ? "." : {4'h3, vd[4*dk +: 4]};
        4'd8: b = (hx > 4'd9) ? 8'd55 + hx : 8'd48 + hx;
        default: b = s[7:0];
    endcase
    initial begin n_ok = 0; ev_no = 0; ev_num = 0; end
    always @(posedge clk) begin
        ev_no <= 0;
        if (rst) begin st <= IDLE; n_ok <= 0; end
        else case (st)
            IDLE: if (wv) begin v <= value; id <= ident; sq <= seq; st <= FIT; end
            FIT: begin ck <= INIT; p <= 0; d <= 0; k <= 5'd24; second <= 0; m <= {13'd0, id}; if (!fits) begin ev_no <= 1; ev_num <= id[3:0]; st <= IDLE; end else st <= TEXT ? CONV : ENTER; end
            CONV: if (k != 0) begin d <= {a3[26:0], m[23]}; m <= {m[22:0], 1'b0}; k <= k - 5'd1; end          // first the address, then the value
                  else if (!second) begin ad <= d[15:0]; second <= 1; d <= 0; k <= 5'd24; m <= v[23] ? 24'd0 - v : v; end else begin vd <= d; st <= ENTER; end
            ENTER: begin dk <= top; sign <= (op == 4'd7) && v[23]; point <= 0; st <= SEND; end
            SEND: if (br) begin
                if (s[11]) ck <= ckf(ck, b);
                if (more) begin if (sign) sign <= 0; else if (point) begin point <= 0; dk <= dk - 3'd1; end else if (op == 4'd7 && PLACES != 0 && dk == PLACES) point <= 1; else dk <= dk - 3'd1; end
                else if (s[10]) begin n_ok <= n_ok + 16'd1; q <= PAUSE; st <= QUIET; end
                else begin p <= p + 6'd1; st <= ENTER; end
            end
            QUIET: if (q == 0) st <= IDLE; else q <= q - 24'd1;
            default: st <= IDLE;
        endcase
    end
endmodule
`default_nettype wire
