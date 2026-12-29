// tank_yard_bridge.v: made by gen_bridge_v3.py from the spec 'tank_yard'. Do not edit: change the spec and make it again.
//   in  0 'gauges': protocol example_tank_level, link uart 9600 baud
//   in  1 'pumps': protocol modbus_fn3_2byte, link uart 19200 baud
//   out 0 'display': protocol psns_text, link uart 4800 baud
//   out 1 'controller': protocol modbus_fn3_4byte, link uart 115200 baud
// Serial lines use in_rx, out_tx, out_go (0 = the other side is not ready). Lines without a serial link use bytes: in_b, in_bv and out_b, out_bv, out_br.
// Settings: the ones of the spec are written at power-up; cfg_* changes them: kind 0 table of a line in {line, number}, 1 map {line, number} -> {use, channel}, 2 out list {channel, entry} -> {use, line, address}, 3 newest only, 4 slots, 5 longest wait (256 clocks), 6 sequence numbers to 0.
`default_nettype none
module tank_yard_bridge (input wire clk, input wire rst,
    input wire [1:0] in_rx, input wire [15:0] in_b, input wire [1:0] in_bv, output wire [1:0] out_tx, input wire [1:0] out_go, output wire [15:0] out_b, output wire [1:0] out_bv, input wire [1:0] out_br,
    input wire cfg_we, input wire [2:0] cfg_k, input wire [5:0] cfg_a, input wire [15:0] cfg_d, output wire ev, output wire [7:0] ev_k, output wire [7:0] ev_d, input wire ev_r, output wire lost, output wire [3:0] used, output wire idle);
    // the settings of the spec, one a clock after reset
    reg [7:0] bp = 0; wire boot = (bp != 8'd16); reg [24:0] rom; always @(posedge clk) if (rst) bp <= 0; else if (boot) bp <= bp + 8'd1;
    always @* case (bp)
        8'd0: rom = {3'd0, 6'd0, 16'h0803};
        8'd1: rom = {3'd0, 6'd1, 16'h0804};
        8'd2: rom = {3'd0, 6'd16, 16'h0811};
        8'd3: rom = {3'd0, 6'd17, 16'h08c8};
        8'd4: rom = {3'd1, 6'd0, 16'h0010};
        8'd5: rom = {3'd1, 6'd1, 16'h0011};
        8'd6: rom = {3'd1, 6'd16, 16'h0012};
        8'd7: rom = {3'd1, 6'd17, 16'h0013};
        8'd8: rom = {3'd2, 6'd0, 16'h2000};
        8'd9: rom = {3'd2, 6'd1, 16'h2865};
        8'd10: rom = {3'd2, 6'd4, 16'h2001};
        8'd11: rom = {3'd2, 6'd8, 16'h2864};
        8'd12: rom = {3'd2, 6'd12, 16'h2021};
        8'd13: rom = {3'd3, 6'd0, 16'h0003};
        8'd14: rom = {3'd4, 6'd0, 16'h0004};
        8'd15: rom = {3'd5, 6'd0, 16'he4e2};
        default: rom = 25'd0;
    endcase
    reg we = 0; reg [2:0] k = 0; reg [5:0] ad = 0; reg [15:0] d = 0; always @(posedge clk) begin we <= !rst && (boot || cfg_we); {k, ad, d} <= boot ? rom : {cfg_k, cfg_a, cfg_d}; end
    reg [15:0] newest = 0, tmax = 16'hFFFF; reg [3:0] limit = 4'd4; reg anew = 0; always @(posedge clk) begin anew <= we && k == 3'd6; if (we && k == 3'd3) newest <= d; if (we && k == 3'd4) limit <= (d == 0 || d > 16'd4) ? 4'd4 : d[3:0]; if (we && k == 3'd5) tmax <= d; end
    wire [1:0] wv, xb, xj; wire [63:0] word; wire [5:0] xw; wire [7:0] xn;
    // line in 0 'gauges'
    wire [7:0] b0; wire bv0; board_uart_rx #(.CPB(5208)) link_in0 (.clk(clk), .rx(in_rx[0]), .valid(bv0), .data(b0));
    in_frame_v1 #(.GAP(24'd260400), .N(10), .PROG(640'h40a000d80008001002a7800082c6800084c0023), .CK(1), .POLY(16'h0000), .INIT(16'h0000), .XOROUT(16'h0000), .VBYTES(4), .SIGNED(1), .TEXT(1), .PLACES(2), .CBYTES(0), .MARK(1), .UNIQ(1)) prot_in0 (.clk(clk), .rst(rst), .cfg_we(we && k == 3'd0 && ad[5:4] == 2'd0), .cfg_a(ad[3:0]), .cfg_d(d[11:0]), .b(b0), .bv(bv0), .wv(wv[0]), .word(word[31:0]), .ev_bad(xb[0]), .ev_why(xw[2:0]), .ev_jump(xj[0]), .ev_jn(xn[3:0]));
    // line in 1 'pumps'
    wire [7:0] b1; wire bv1; board_uart_rx #(.CPB(2604)) link_in1 (.clk(clk), .rx(in_rx[1]), .valid(bv1), .data(b1));
    in_frame_v1 #(.GAP(24'd91140), .N(7), .PROG(640'h5401500028002801080208031800), .CK(3), .POLY(16'ha001), .INIT(16'hffff), .XOROUT(16'h0000), .VBYTES(2), .SIGNED(1), .TEXT(0), .PLACES(0), .CBYTES(0), .MARK(0), .UNIQ(0)) prot_in1 (.clk(clk), .rst(rst), .cfg_we(we && k == 3'd0 && ad[5:4] == 2'd1), .cfg_a(ad[3:0]), .cfg_d(d[11:0]), .b(b1), .bv(bv1), .wv(wv[1]), .word(word[63:32]), .ev_bad(xb[1]), .ev_why(xw[5:3]), .ev_jump(xj[1]), .ev_jn(xn[7:4]));
    // merge, buffer, reports
    wire mv, mr, un, ml, el; wire [31:0] mw; wire [5:0] ua; wire [23:0] ov; wire [10:0] oi; wire [15:0] os; wire [1:0] ovv, ord, no; wire [7:0] nn; wire be, br_; wire [7:0] bk, bd; wire bempty;
    brg_merge_v1 #(.NI(2)) merge (.clk(clk), .rst(rst), .m_we(we && k == 3'd1), .m_a(ad), .m_d(d[4:0]), .wv(wv), .word(word), .ov(mv), .ow(mw), .ordy(mr), .ev_un(un), .ev_ua(ua), .ev_lost(ml));
    brg_obuf_v3 #(.NS(4), .NB(2)) buffer (.clk(clk), .rst(rst), .zero(anew), .l_we(we && k == 3'd2), .l_a(ad), .l_d(d[13:0]), .newest(newest), .limit(limit), .tmax(tmax), .word(mw), .wv(mv), .wr(mr), .o_value(ov), .o_ident(oi), .o_seq(os), .o_v(ovv), .o_r(ord),
        .ev(be), .ev_kind(bk), .ev_data(bd), .ev_r(br_), .n_new(), .n_gave(), .n_full(), .n_none(), .peak(), .empty(bempty), .used(used));
    brg_events_v1 #(.NI(2), .NO(2)) reports (.clk(clk), .rst(rst), .xb(xb), .xw(xw), .xj(xj), .xn(xn), .un(un), .ua(ua), .no(no), .nn(nn), .be(be), .bk(bk), .bd(bd), .br(br_), .ev(ev), .ev_k(ev_k), .ev_d(ev_d), .ev_r(ev_r), .lost(el));
    assign lost = ml | el; assign idle = !boot && !mv && bempty && (&ord);
    // line out 0 'display'
    wire [7:0] ob0; wire obv0, obr0;
    out_frame_v1 #(.PAUSE(24'd0), .N(14), .PROG(640'h40a000d80008001002a7800082c6800082c0853084e085308500024), .CK(1), .POLY(16'h0000), .INIT(16'h0000), .XOROUT(16'h0000), .VBYTES(4), .SIGNED(1), .TEXT(1), .PLACES(0)) prot_out0 (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[0]), .wr(ord[0]), .b(ob0), .bv(obv0), .blast(), .br(obr0), .n_ok(), .ev_no(no[0]), .ev_num(nn[3:0]));
    line_uart_tx_v1 #(.CPB(10417)) link_out0 (.clk(clk), .go(out_go[0]), .b(ob0), .bv(obv0), .br(obr0), .tx(out_tx[0])); assign out_b[7:0] = 8'd0; assign out_bv[0] = 1'b0;
    // line out 1 'controller'
    wire [7:0] ob1; wire obv1, obr1;
    out_frame_v1 #(.PAUSE(24'd19530), .N(9), .PROG(640'h540150002800280128022803080408031800), .CK(3), .POLY(16'ha001), .INIT(16'hffff), .XOROUT(16'h0000), .VBYTES(4), .SIGNED(1), .TEXT(0), .PLACES(0)) prot_out1 (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[1]), .wr(ord[1]), .b(ob1), .bv(obv1), .blast(), .br(obr1), .n_ok(), .ev_no(no[1]), .ev_num(nn[7:4]));
    line_uart_tx_v1 #(.CPB(434)) link_out1 (.clk(clk), .go(out_go[1]), .b(ob1), .bv(obv1), .br(obr1), .tx(out_tx[1])); assign out_b[15:8] = 8'd0; assign out_bv[1] = 1'b0;
endmodule
`default_nettype wire
