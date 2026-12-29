// out_nmea_v1.v (bridges, build brg4): OUT block, NMEA text. wf_nmea_tx_v1 behind the plugs that every OUT block has (the same as wf_can_tx_v1):
//   value, ident, seq, wv, wr   a reading from the buffer: ident is the address on this line from the out list, here the number in the sentence (0 to 15). The sentence has no place for seq.
//   b, bv, blast, br            bytes to the line; they stay until br
`default_nettype none
module out_nmea_v1 (input wire clk, input wire rst, input wire [23:0] value, input wire [10:0] ident, input wire [15:0] seq, input wire wv, output wire wr,
    output wire [7:0] b, output wire bv, output wire blast, input wire br, output wire [15:0] n_ok);
    wf_nmea_tx_v1 tx (.clk(clk), .rst(rst), .word({ident[3:0], 4'b0110, value}), .wv(wv), .wr(wr), .t_id(), .t_entry(3'b001), .b(b), .bv(bv), .blast(blast), .br(br), .ev_no(), .ev_why(), .ev_id(), .n_ok(n_ok), .n_none(), .n_fit());
endmodule
`default_nettype wire
