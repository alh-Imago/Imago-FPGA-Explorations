// workshop_gateway_top.v: made by gen_bridge_v1.py: the bridge and the test player on the Kintex card, over JTAG user register 4 (BSCANE2 chain 4, IR 0x23). From brg4_top_v1.v (build brg4).
// Leds: 0 heartbeat, 1 link in use, 2 something was lost inside.
`default_nettype none
module workshop_gateway_top (input wire SYS_CLK, output wire [2:0] led);
    wire clk = SYS_CLK; reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1;
    wire j_drck, j_capture, j_shift, j_sel, j_tdi, j_tdo;
    BSCANE2 #(.JTAG_CHAIN(4)) bscan4 (.CAPTURE(j_capture), .DRCK(j_drck), .RESET(), .RUNTEST(), .SEL(j_sel), .SHIFT(j_shift), .TCK(), .TDI(j_tdi), .TMS(), .UPDATE(), .TDO(j_tdo));
    wire [7:0] rb_data, tb_data; wire rb_valid, tb_send, tb_busy, link_act; wire [15:0] n_lost;
    jtag_link_v2 #(.K(32), .RXGAP(64)) jl4 (.clk(clk), .rst(!por_done), .j_drck(j_drck), .j_capture(j_capture), .j_shift(j_shift), .j_sel(j_sel), .j_tdi(j_tdi), .j_tdo(j_tdo), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .act(link_act));
    workshop_gateway_bench bench (.clk(clk), .rst(!por_done), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .n_lost(n_lost), .quiet(), .go());
    reg [25:0] hb = 0; always @(posedge clk) hb <= hb + 1'b1; assign led = {(n_lost != 16'd0), link_act, hb[25]};
endmodule
`default_nettype wire
