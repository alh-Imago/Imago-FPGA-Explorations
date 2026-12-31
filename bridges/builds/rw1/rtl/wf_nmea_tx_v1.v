// wf_nmea_tx_v1.v (bridges, build brg2): the OUT half for NMEA text: a 32-bit word in, one sentence out, as bytes. Same connections as wf_modbus_tx_v1.
//   $PSNS,<channel>,<value>*HH<CR><LF>     (sensorpack's own sentence: decimal numbers without leading zeros, HH = XOR of the characters between $ and *, in capitals)
//   Table entry bit 0 = channel in use; bits 1 and 2 are not used. Channel not in use: ev_no, ev_why 1. Every 24-bit value fits, so there is no why 2 (n_fit stays 0).
//   No pause is needed between sentences: each starts with $ and ends with a line end.
`default_nettype none
module wf_nmea_tx_v1 (
    input  wire clk, input wire rst,
    input  wire [31:0] word, input wire wv, output wire wr,
    output wire [3:0] t_id, input wire [2:0] t_entry,
    output reg  [7:0] b, output wire bv, output wire blast, input wire br,
    output reg  ev_no, output reg [1:0] ev_why, output reg [3:0] ev_id,
    output reg  [15:0] n_ok, n_none, output wire [15:0] n_fit
);
    localparam IDLE = 0, LOOK = 1, DEC = 2, HEAD = 3, ID1 = 4, ID0 = 5, COM = 6, SIGN = 7, DIG = 8, STAR = 9, H1 = 10, H0 = 11, CR = 12, LF = 13;
    reg [3:0] st = IDLE; reg [31:0] w = 0; reg [23:0] m = 0; reg [27:0] d = 0; reg [4:0] k = 0; reg [2:0] p = 0; reg [7:0] cs = 0;
    assign n_fit = 16'd0; assign wr = (st == IDLE); assign t_id = w[31:28]; assign bv = (st >= HEAD); assign blast = (st == LF);
    wire neg = w[23]; wire [3:0] id = w[31:28]; wire [3:0] dg = d[27:24];
    // decimal by shift and add 3, one bit a clock
    function [27:0] add3(input [27:0] x); integer i; begin for (i = 0; i < 7; i = i + 1) add3[4*i +: 4] = (x[4*i +: 4] > 4'd4) ? x[4*i +: 4] + 4'd3 : x[4*i +: 4]; end endfunction
    wire [27:0] a3 = add3(d);
    function [7:0] hex(input [3:0] x); hex = (x > 4'd9) ? 8'd55 + x : 8'd48 + x; endfunction
    localparam [47:0] HD = "$PSNS,";
    always @* case (st)
        HEAD: b = HD[8*(3'd5 - p) +: 8];
        ID1:  b = "1";
        ID0:  b = 8'd48 + ((id > 4'd9) ? id - 4'd10 : id);
        COM:  b = ",";
        SIGN: b = "-";
        DIG:  b = 8'd48 + dg;
        STAR: b = "*";
        H1:   b = hex(cs[7:4]);
        H0:   b = hex(cs[3:0]);
        CR:   b = 8'd13;
        default: b = 8'd10;
    endcase
    wire summed = (st == HEAD && p != 3'd0) || (st > HEAD && st < STAR);
    always @(posedge clk) begin
        ev_no <= 1'b0;
        if (rst) begin st <= IDLE; n_ok <= 0; n_none <= 0; end
        else begin
            if (bv && br && summed) cs <= cs ^ b;
            case (st)
                IDLE: if (wv) begin w <= word; st <= LOOK; end
                LOOK: begin
                    ev_id <= id; m <= neg ? 24'd0 - w[23:0] : w[23:0]; d <= 0; k <= 5'd24; p <= 0; cs <= 0;
                    if (t_entry[0]) st <= DEC; else begin ev_no <= 1'b1; ev_why <= 2'd1; n_none <= n_none + 16'd1; st <= IDLE; end
                end
                DEC: if (k != 0) begin d <= {a3[26:0], m[23]}; m <= {m[22:0], 1'b0}; k <= k - 5'd1; end
                     else if (dg == 0 && p != 3'd6) begin d <= {d[23:0], 4'd0}; p <= p + 3'd1; end       // leading zeros away; p counts the digits dropped
                     else begin k <= {2'd0, 3'd6 - p}; p <= 0; st <= HEAD; end                             // k = digits after the first
                HEAD: if (br) begin p <= p + 3'd1; if (p == 3'd5) st <= (id > 4'd9) ? ID1 : ID0; end
                ID1: if (br) st <= ID0;
                ID0: if (br) st <= COM;
                COM: if (br) st <= neg ? SIGN : DIG;
                SIGN: if (br) st <= DIG;
                DIG: if (br) begin d <= {d[23:0], 4'd0}; k <= k - 5'd1; if (k == 0) st <= STAR; end
                STAR: if (br) st <= H1;
                H1: if (br) st <= H0;
                H0: if (br) st <= CR;
                CR: if (br) st <= LF;
                LF: if (br) begin n_ok <= n_ok + 16'd1; st <= IDLE; end
                default: st <= IDLE;
            endcase
        end
    end
endmodule
`default_nettype wire
