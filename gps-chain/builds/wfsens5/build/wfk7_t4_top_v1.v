// wfk7_t4_top_v1.v (build wfsens5, step 1): the SMALLEST design that runs the Modbus RTU parser on the Kintex card with no wiring: the card's JTAG user register 4 (BSCANE2 chain 4, IR 0x23) is used as the "Modbus wire" (every byte the host sends is a byte on the wire); the results come back as events on the same link (see rtl/wf_modbus_port_v1.v).
// jtag_link_v2 (core, unchanged) on chain 4 -> wf_modbus_port_v1 (GAP 5000 clocks = 100 us at 50 MHz). Leds: 0 heartbeat, 1 link in use, 2 an event was lost (queue full).
`default_nettype none
module wfk7_t4_top_v1 #(parameter integer JK = 32, parameter integer RXGAP = 64, parameter [15:0] GAP = 16'd5000) (input wire SYS_CLK, output wire [2:0] led);
    wire clk = SYS_CLK;
    reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1;
    wire j_drck, j_capture, j_shift, j_sel, j_tdi, j_tdo;
    BSCANE2 #(.JTAG_CHAIN(4)) bscan4 (.CAPTURE(j_capture), .DRCK(j_drck), .RESET(), .RUNTEST(), .SEL(j_sel), .SHIFT(j_shift), .TCK(), .TDI(j_tdi), .TMS(), .UPDATE(), .TDO(j_tdo));
    wire [7:0] rb_data, tb_data; wire rb_valid, tb_send, tb_busy, link_act;
    jtag_link_v2 #(.K(JK), .RXGAP(RXGAP)) jl4 (.clk(clk), .rst(!por_done), .j_drck(j_drck), .j_capture(j_capture), .j_shift(j_shift), .j_sel(j_sel), .j_tdi(j_tdi), .j_tdo(j_tdo),
        .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .act(link_act));
    wire wv; wire [31:0] word; wire [15:0] n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap, n_lost;
    wf_modbus_port_v1 #(.GAP(GAP)) mb (.clk(clk), .rst(!por_done), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .wv(wv), .word(word),
        .n_ok(n_ok), .n_crc(n_crc), .n_fmt(n_fmt), .n_addr(n_addr), .n_trunc(n_trunc), .n_sat(n_sat), .n_gap(n_gap), .n_lost(n_lost));
    reg [25:0] hb = 0; always @(posedge clk) hb <= hb + 1'b1;
    // the counters are not read back by this test; they are kept so that the parser is not optimised away
    wire keep = ^n_ok ^ ^n_crc ^ ^n_fmt ^ ^n_addr ^ ^n_trunc ^ ^n_sat ^ ^n_gap;
    assign led = {(n_lost != 16'd0), link_act, hb[25] ^ (keep & 1'b0)};
endmodule
