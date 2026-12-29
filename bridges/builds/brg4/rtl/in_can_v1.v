// in_can_v1.v (bridges, build brg4): IN block, CAN data frames as bytes (sensorpack's form, as wf_can_tx_v1 makes them): identifier high, identifier low, length 6, value (4), sequence number (2), CRC-15 (2).
//   Plugs as in in_modbus_v1. Table entry: {in use, identifier[10:0]}; the entry's place is the own number, so any 16 of the 2,048 identifiers can be taken.
//   Refused: 1 CRC, 2 format (identifier over 11 bits, length not 6), 3 identifier not in the table, 4 cut short, 5 value over 24 bits.
//   Stripped: identifier (table), length, CRC (checked), sequence number: not in the word, but a jump is reported (ev_jump). The first frame of an identifier may have any number.
//   After 2 the bytes are thrown away until the line has been quiet for GAP clocks; after the others the frame was whole and the next is taken at once.
`default_nettype none
module in_can_v1 #(parameter [15:0] GAP = 16'd16709) (input wire clk, input wire rst, input wire cfg_we, input wire [3:0] cfg_a, input wire [11:0] cfg_d, input wire [7:0] b, input wire bv,
    output reg wv, output reg [31:0] word, output reg ev_bad, output reg [2:0] ev_why, output reg ev_jump, output reg [3:0] ev_jn);
    reg [11:0] t [0:15]; reg [15:0] last [0:15]; reg [15:0] seen = 0; integer i; initial for (i = 0; i < 16; i = i + 1) begin t[i] = 0; last[i] = 0; end
    always @(posedge clk) if (cfg_we) t[cfg_a] <= cfg_d;
    reg [3:0] k = 0; reg hunt = 0, look = 0; reg [14:0] crc = 0; reg [10:0] id = 0; reg [31:0] v = 0; reg [15:0] sq = 0; reg [7:0] ch = 0, cl = 0; reg [15:0] quiet = 0;
    function [14:0] step(input [14:0] c, input [7:0] d, input integer n); integer j; reg [14:0] x; begin x = c; for (j = 7; j >= 0; j = j - 1) if (j < n) x = {x[13:0], 1'b0} ^ ((d[j] ^ x[14]) ? 15'h4599 : 15'd0); step = x; end endfunction
    reg hit; reg [3:0] hn; always @* begin hit = 0; hn = 0; for (i = 15; i >= 0; i = i - 1) if (t[i] == {1'b1, id}) begin hit = 1; hn = i; end end
    wire over = (v[31:23] != 9'd0) && (v[31:23] != 9'h1FF);
    always @(posedge clk) begin
        wv <= 0; ev_bad <= 0; ev_jump <= 0; look <= 0;
        if (rst) begin k <= 0; hunt <= 0; quiet <= 0; seen <= 0; end
        else begin
            if (cfg_we) seen[cfg_a] <= 1'b0;
            if (bv) quiet <= 0; else if (quiet != GAP) quiet <= quiet + 16'd1;
            if (!bv && quiet == GAP - 16'd1) begin if (k != 0 && !hunt) begin ev_bad <= 1; ev_why <= 3'd4; end k <= 0; hunt <= 0; end
            if (bv && !hunt) begin
                k <= (k == 4'd10) ? 4'd0 : k + 4'd1;
                case (k)
                    0: begin id[10:8] <= b[2:0]; crc <= step(15'd0, b, 8); if (b > 8'd7) begin ev_bad <= 1; ev_why <= 3'd2; hunt <= 1; end end       // the five zero bits and the start bit do not change a CRC of 0
                    1: begin id[7:0] <= b; crc <= step(crc, b, 8); end
                    2: begin crc <= step(crc, b, 7); if (b != 8'd6) begin ev_bad <= 1; ev_why <= 3'd2; hunt <= 1; end end                         // three zero control bits and four bits of length
                    3, 4, 5, 6: begin v <= {v[23:0], b}; crc <= step(crc, b, 8); end
                    7, 8: begin sq <= {sq[7:0], b}; crc <= step(crc, b, 8); end
                    9: ch <= b;
                    default: begin cl <= b; look <= 1; end
                endcase
            end
            if (look) begin
                if ({ch, cl} != {1'b0, crc}) begin ev_bad <= 1; ev_why <= 3'd1; end
                else if (!hit) begin ev_bad <= 1; ev_why <= 3'd3; end
                else begin
                    last[hn] <= sq; seen[hn] <= 1; if (seen[hn] && sq != last[hn] + 16'd1) begin ev_jump <= 1; ev_jn <= hn; end
                    if (over) begin ev_bad <= 1; ev_why <= 3'd5; end else begin wv <= 1; word <= {hn, 3'b001, 1'b0, v[23:0]}; end
                end
            end
        end
    end
endmodule
`default_nettype wire
