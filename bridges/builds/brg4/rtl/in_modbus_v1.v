// in_modbus_v1.v (bridges, build brg4): IN block, Modbus RTU. wf_modbus_rx_v2 behind the plugs that every IN block has:
//   cfg_we, cfg_a, cfg_d   table, 16 entries, one for each of the line's own numbers (here: unit address - 1). Here {two bytes, function 4, in use}
//   b, bv                  bytes from the line
//   wv, word               a reading: {own number[3:0], protocol code[2:0], 0, value[23:0]}
//   ev_bad, ev_why         something refused: 1 check sum, 2 format, 3 unknown number, 4 cut short, 5 value over 24 bits, 6 not as the table says
//   ev_jump, ev_jn         the sender's sequence number jumped: readings of this number were missed (never for Modbus, which has none)
`default_nettype none
module in_modbus_v1 #(parameter [15:0] GAP = 16'd16709) (input wire clk, input wire rst, input wire cfg_we, input wire [3:0] cfg_a, input wire [11:0] cfg_d, input wire [7:0] b, input wire bv,
    output wire wv, output wire [31:0] word, output wire ev_bad, output wire [2:0] ev_why, output wire ev_jump, output wire [3:0] ev_jn);
    reg [2:0] t [0:15]; integer i; initial for (i = 0; i < 16; i = i + 1) t[i] = 0; always @(posedge clk) if (cfg_we) t[cfg_a] <= cfg_d[2:0];
    wire [3:0] ti; assign ev_jump = 1'b0; assign ev_jn = 4'd0;
    wf_modbus_rx_v2 #(.GAP(GAP)) rx (.clk(clk), .rst(rst), .b(b), .bv(bv), .t_id(ti), .t_entry(t[ti]), .wv(wv), .word(word), .ev_bad(ev_bad), .ev_why(ev_why), .n_ok(), .n_crc(), .n_fmt(), .n_addr(), .n_trunc(), .n_sat(), .n_gap(), .n_tab());
endmodule
`default_nettype wire
