// wf_modbus_tx_v1.v (bridges, build brg1): the OUT half for Modbus: a 32-bit word in, a Modbus RTU response frame out, as bytes.
//   word = {channel[3:0], protocol[2:0], 0, value[23:0] signed}. The protocol code is not looked at: the word may come from any IN half.
//   The channel's table entry (t_id -> t_entry = {two bytes, function 4, channel in use}) gives what the word does not carry.
//   Frame: address = channel + 1, function 3 or 4, byte count 4 or 2, value (high byte first), CRC-16 (low byte first), worked out here.
//   A word that cannot be sent rightly is not sent: ev_no pulse, ev_why 1 = channel not in use, 2 = value does not fit two bytes.
//   b, bv stay until br (byte taken); blast marks the last byte. After it GAP clocks pass, from the moment it is taken, before the next frame.
`default_nettype none
module wf_modbus_tx_v1 #(parameter [15:0] GAP = 16'd4000) (
    input  wire clk, input wire rst,
    input  wire [31:0] word, input wire wv, output wire wr,
    output wire [3:0] t_id, input wire [2:0] t_entry,
    output wire [7:0] b, output wire bv, output wire blast, input wire br,
    output reg  ev_no, output reg [1:0] ev_why, output reg [3:0] ev_id,
    output reg  [15:0] n_ok, n_none, n_fit
);
    localparam IDLE = 0, LOOK = 1, BODY = 2, CRCL = 3, CRCH = 4, QUIET = 5;
    reg [2:0] st = IDLE; reg [31:0] w = 0; reg [55:0] sh = 0; reg [2:0] left = 0; reg [15:0] crc = 16'hFFFF, q = 0;
    function [15:0] crc8(input [15:0] c, input [7:0] d); integer i; reg [15:0] x; begin x = c ^ {8'd0, d}; for (i = 0; i < 8; i = i + 1) x = x[0] ? ((x >> 1) ^ 16'hA001) : (x >> 1); crc8 = x; end endfunction
    assign wr = (st == IDLE); assign t_id = w[31:28];
    wire en = t_entry[0], fn4 = t_entry[1], two = t_entry[2]; wire fits = (w[23:15] == 9'd0) || (w[23:15] == 9'h1FF);
    wire [7:0] adr = {4'd0, w[31:28]} + 8'd1, fnc = fn4 ? 8'd4 : 8'd3;
    assign b = (st == BODY) ? sh[55:48] : (st == CRCL) ? crc[7:0] : crc[15:8];
    assign bv = (st == BODY) || (st == CRCL) || (st == CRCH); assign blast = (st == CRCH);
    always @(posedge clk) begin
        ev_no <= 1'b0;
        if (rst) begin st <= IDLE; n_ok <= 0; n_none <= 0; n_fit <= 0; end
        else case (st)
            IDLE: if (wv) begin w <= word; st <= LOOK; end
            LOOK: begin
                crc <= 16'hFFFF; ev_id <= w[31:28]; left <= two ? 3'd5 : 3'd7;
                sh <= two ? {adr, fnc, 8'd2, w[15:0], 16'd0} : {adr, fnc, 8'd4, {8{w[23]}}, w[23:0]};
                if (!en) begin ev_no <= 1'b1; ev_why <= 2'd1; n_none <= n_none + 16'd1; st <= IDLE; end
                else if (two && !fits) begin ev_no <= 1'b1; ev_why <= 2'd2; n_fit <= n_fit + 16'd1; st <= IDLE; end
                else st <= BODY;
            end
            BODY: if (br) begin crc <= crc8(crc, sh[55:48]); sh <= {sh[47:0], 8'd0}; left <= left - 3'd1; if (left == 3'd1) st <= CRCL; end
            CRCL: if (br) st <= CRCH;
            CRCH: if (br) begin n_ok <= n_ok + 16'd1; q <= GAP; st <= QUIET; end
            QUIET: if (q == 16'd0) st <= IDLE; else q <= q - 16'd1;
            default: st <= IDLE;
        endcase
    end
endmodule
`default_nettype wire
