// out_modbus_v1.v (bridges, picker): protocol OUT block, Modbus RTU response frames. wf_modbus_tx_v1 behind the plugs of every OUT block (see out_nmea_v1.v).
//   ident: bits 3:0 unit address - 1, bit 4 function 4, bit 5 two-byte value.
//   One more plug, for blocks that can refuse a reading: ev_no with ev_num (ident[3:0]): the value does not fit two bytes.
`default_nettype none
module out_modbus_v1 #(parameter [15:0] GAP = 16'd21049) (input wire clk, input wire rst, input wire [23:0] value, input wire [10:0] ident, input wire [15:0] seq, input wire wv, output wire wr,
    output wire [7:0] b, output wire bv, output wire blast, input wire br, output wire [15:0] n_ok, output wire ev_no, output wire [3:0] ev_num);
    reg [1:0] f = 0; always @(posedge clk) if (wv && wr) f <= ident[5:4];
    wf_modbus_tx_v1 #(.GAP(GAP)) tx (.clk(clk), .rst(rst), .word({ident[3:0], 4'b0100, value}), .wv(wv), .wr(wr), .t_id(), .t_entry({f, 1'b1}), .b(b), .bv(bv), .blast(blast), .br(br), .ev_no(ev_no), .ev_why(), .ev_id(ev_num), .n_ok(n_ok), .n_none(), .n_fit());
endmodule
`default_nettype wire
