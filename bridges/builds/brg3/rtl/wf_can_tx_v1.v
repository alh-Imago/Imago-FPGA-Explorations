// wf_can_tx_v1.v (bridges, build brg3): the OUT half for CAN: a value, an identifier and a sequence number in, one classic CAN data frame out, as bytes (sensorpack's form):
//   identifier high (3 bits), identifier low, length 6, value (4 bytes, high first, sign extended), sequence number (2 bytes, high first), CRC-15 high (7 bits), CRC-15 low.
//   The CRC is the one of the CAN bus, over start bit, identifier, three zero control bits, length and data, one bit a clock (67 clocks).
//   These are the frame's fields, not the bits on a bus: no bit stuffing, no arbitration, no acknowledge.
//   b, bv stay until br (byte taken); blast marks the last byte.
`default_nettype none
module wf_can_tx_v1 (
    input  wire clk, input wire rst,
    input  wire [23:0] value, input wire [10:0] ident, input wire [15:0] seq, input wire wv, output wire wr,
    output wire [7:0] b, output wire bv, output wire blast, input wire br,
    output reg  [15:0] n_ok);
    localparam IDLE = 0, SUM = 1, SEND = 2;
    reg [1:0] st = IDLE; reg [66:0] sh = 0; reg [14:0] crc = 0; reg [6:0] k = 0; reg [71:0] out = 0; reg [3:0] left = 0;
    assign wr = (st == IDLE); assign bv = (st == SEND); assign blast = (left == 4'd1);
    assign b = (left > 4'd2) ? out[71:64] : (left == 4'd2) ? {1'b0, crc[14:8]} : crc[7:0];
    wire fb = sh[66] ^ crc[14];
    always @(posedge clk) begin
        if (rst) begin st <= IDLE; n_ok <= 0; end
        else case (st)
            IDLE: if (wv) begin
                sh <= {1'b0, ident, 3'd0, 4'd6, {8{value[23]}}, value, seq}; out <= {5'd0, ident, 8'd6, {8{value[23]}}, value, seq}; crc <= 0; k <= 7'd67; left <= 4'd11; st <= SUM;
            end
            SUM: begin crc <= {crc[13:0], 1'b0} ^ (fb ? 15'h4599 : 15'd0); sh <= sh << 1; k <= k - 7'd1; if (k == 7'd1) st <= SEND; end
            SEND: if (br) begin out <= out << 8; left <= left - 4'd1; if (left == 4'd1) begin st <= IDLE; n_ok <= n_ok + 16'd1; end end
            default: st <= IDLE;
        endcase
    end
endmodule
`default_nettype wire
