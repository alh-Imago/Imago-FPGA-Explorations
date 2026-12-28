// brg2_top_v1.v (bridges, build brg2): the bridge test on the Kintex card with no wiring: JTAG user register 4 (BSCANE2 chain 4, IR 0x23) -> jtag_link_v2 -> brg_port_v2.
// From brg1_top_v1.v (build brg1). Line timing as at 115,200 baud, 11 bits a byte: BT 4,774 clocks at 50 MHz, pause 3.5 bytes = 16,709; the NMEA lines 10 bits a byte, 4,340.
// Leds: 0 heartbeat, 1 link in use, 2 something was lost inside.
`default_nettype none
module brg2_top_v1 #(parameter integer JK = 32, parameter integer RXGAP = 64, parameter [15:0] GAP = 16'd16709, parameter [15:0] BT = 16'd4774) (input wire SYS_CLK, output wire [2:0] led);
    wire clk = SYS_CLK;
    reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1;
    wire j_drck, j_capture, j_shift, j_sel, j_tdi, j_tdo;
    BSCANE2 #(.JTAG_CHAIN(4)) bscan4 (.CAPTURE(j_capture), .DRCK(j_drck), .RESET(), .RUNTEST(), .SEL(j_sel), .SHIFT(j_shift), .TCK(), .TDI(j_tdi), .TMS(), .UPDATE(), .TDO(j_tdo));
    wire [7:0] rb_data, tb_data; wire rb_valid, tb_send, tb_busy, link_act; wire [15:0] n_lost;
    jtag_link_v2 #(.K(JK), .RXGAP(RXGAP)) jl4 (.clk(clk), .rst(!por_done), .j_drck(j_drck), .j_capture(j_capture), .j_shift(j_shift), .j_sel(j_sel), .j_tdi(j_tdi), .j_tdo(j_tdo),
        .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .act(link_act));
    brg_port_v2 #(.GAP(GAP), .BT(BT)) port (.clk(clk), .rst(!por_done), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .n_lost(n_lost));
    reg [25:0] hb = 0; always @(posedge clk) hb <= hb + 1'b1;
    assign led = {(n_lost != 16'd0), link_act, hb[25]};
endmodule
`default_nettype wire
