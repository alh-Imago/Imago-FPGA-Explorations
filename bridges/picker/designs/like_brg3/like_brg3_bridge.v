// like_brg3_bridge.v: made by gen_bridge_v1.py from the spec 'like_brg3'. Do not edit: change the spec and make it again.
//   in  0 'meters': protocol modbus_rtu, link uart 115200 baud
//   out 0 'bus_a': protocol sensorpack_can, link can_fields
//   out 1 'bus_b': protocol sensorpack_can, link can_fields
// Serial lines use in_rx, out_tx, out_go (0 = the other side is not ready). Lines without a serial link use bytes: in_b, in_bv and out_b, out_bv, out_br.
// Settings: the ones of the spec are written at power-up; cfg_* changes them: kind 0 table of a line in {line, number}, 1 map {line, number} -> {use, channel}, 2 out list {channel, entry} -> {use, line, address}, 3 newest only, 4 slots, 5 longest wait (256 clocks), 6 sequence numbers to 0.
`default_nettype none
module like_brg3_bridge (input wire clk, input wire rst,
    input wire [0:0] in_rx, input wire [7:0] in_b, input wire [0:0] in_bv, output wire [1:0] out_tx, input wire [1:0] out_go, output wire [15:0] out_b, output wire [1:0] out_bv, input wire [1:0] out_br,
    input wire cfg_we, input wire [2:0] cfg_k, input wire [5:0] cfg_a, input wire [15:0] cfg_d, output wire ev, output wire [7:0] ev_k, output wire [7:0] ev_d, input wire ev_r, output wire lost, output wire [3:0] used, output wire idle);
    // the settings of the spec, one a clock after reset
    reg [7:0] bp = 0; wire boot = (bp != 8'd51); reg [24:0] rom; always @(posedge clk) if (rst) bp <= 0; else if (boot) bp <= bp + 8'd1;
    always @* case (bp)
        8'd0: rom = {3'd0, 6'd0, 16'h0001};
        8'd1: rom = {3'd0, 6'd1, 16'h0001};
        8'd2: rom = {3'd0, 6'd2, 16'h0001};
        8'd3: rom = {3'd0, 6'd3, 16'h0001};
        8'd4: rom = {3'd0, 6'd4, 16'h0001};
        8'd5: rom = {3'd0, 6'd5, 16'h0001};
        8'd6: rom = {3'd0, 6'd6, 16'h0001};
        8'd7: rom = {3'd0, 6'd7, 16'h0001};
        8'd8: rom = {3'd1, 6'd0, 16'h0010};
        8'd9: rom = {3'd1, 6'd1, 16'h0011};
        8'd10: rom = {3'd1, 6'd2, 16'h0012};
        8'd11: rom = {3'd1, 6'd3, 16'h0013};
        8'd12: rom = {3'd1, 6'd4, 16'h0014};
        8'd13: rom = {3'd1, 6'd5, 16'h0015};
        8'd14: rom = {3'd1, 6'd6, 16'h0016};
        8'd15: rom = {3'd1, 6'd7, 16'h0017};
        8'd16: rom = {3'd2, 6'd0, 16'h2100};
        8'd17: rom = {3'd2, 6'd1, 16'h2200};
        8'd18: rom = {3'd2, 6'd2, 16'h2c55};
        8'd19: rom = {3'd2, 6'd3, 16'h2ff0};
        8'd20: rom = {3'd2, 6'd4, 16'h2101};
        8'd21: rom = {3'd2, 6'd5, 16'h2201};
        8'd22: rom = {3'd2, 6'd6, 16'h2c56};
        8'd23: rom = {3'd2, 6'd7, 16'h2ff1};
        8'd24: rom = {3'd2, 6'd8, 16'h2102};
        8'd25: rom = {3'd2, 6'd9, 16'h2202};
        8'd26: rom = {3'd2, 6'd10, 16'h2c57};
        8'd27: rom = {3'd2, 6'd11, 16'h2ff2};
        8'd28: rom = {3'd2, 6'd12, 16'h2103};
        8'd29: rom = {3'd2, 6'd13, 16'h2203};
        8'd30: rom = {3'd2, 6'd14, 16'h2c58};
        8'd31: rom = {3'd2, 6'd15, 16'h2ff3};
        8'd32: rom = {3'd2, 6'd16, 16'h2104};
        8'd33: rom = {3'd2, 6'd17, 16'h2204};
        8'd34: rom = {3'd2, 6'd18, 16'h2c59};
        8'd35: rom = {3'd2, 6'd19, 16'h2ff4};
        8'd36: rom = {3'd2, 6'd20, 16'h2105};
        8'd37: rom = {3'd2, 6'd21, 16'h2205};
        8'd38: rom = {3'd2, 6'd22, 16'h2c5a};
        8'd39: rom = {3'd2, 6'd23, 16'h2ff5};
        8'd40: rom = {3'd2, 6'd24, 16'h2106};
        8'd41: rom = {3'd2, 6'd25, 16'h2206};
        8'd42: rom = {3'd2, 6'd26, 16'h2c5b};
        8'd43: rom = {3'd2, 6'd27, 16'h2ff6};
        8'd44: rom = {3'd2, 6'd28, 16'h2107};
        8'd45: rom = {3'd2, 6'd29, 16'h2207};
        8'd46: rom = {3'd2, 6'd30, 16'h2c5c};
        8'd47: rom = {3'd2, 6'd31, 16'h2ff7};
        8'd48: rom = {3'd3, 6'd0, 16'h0000};
        8'd49: rom = {3'd4, 6'd0, 16'h0008};
        8'd50: rom = {3'd5, 6'd0, 16'h9896};
        default: rom = 25'd0;
    endcase
    reg we = 0; reg [2:0] k = 0; reg [5:0] ad = 0; reg [15:0] d = 0; always @(posedge clk) begin we <= !rst && (boot || cfg_we); {k, ad, d} <= boot ? rom : {cfg_k, cfg_a, cfg_d}; end
    reg [15:0] newest = 0, tmax = 16'hFFFF; reg [3:0] limit = 4'd8; reg anew = 0; always @(posedge clk) begin anew <= we && k == 3'd6; if (we && k == 3'd3) newest <= d; if (we && k == 3'd4) limit <= (d == 0 || d > 16'd8) ? 4'd8 : d[3:0]; if (we && k == 3'd5) tmax <= d; end
    wire [0:0] wv, xb, xj; wire [31:0] word; wire [2:0] xw; wire [3:0] xn;
    // line in 0 'meters'
    wire [7:0] b0; wire bv0; board_uart_rx #(.CPB(434)) link_in0 (.clk(clk), .rx(in_rx[0]), .valid(bv0), .data(b0));
    in_modbus_v1 #(.GAP(16'd16709)) prot_in0 (.clk(clk), .rst(rst), .cfg_we(we && k == 3'd0 && ad[5:4] == 2'd0), .cfg_a(ad[3:0]), .cfg_d(d[11:0]), .b(b0), .bv(bv0), .wv(wv[0]), .word(word[31:0]), .ev_bad(xb[0]), .ev_why(xw[2:0]), .ev_jump(xj[0]), .ev_jn(xn[3:0]));
    // merge, buffer, reports
    wire mv, mr, un, ml, el; wire [31:0] mw; wire [5:0] ua; wire [23:0] ov; wire [10:0] oi; wire [15:0] os; wire [1:0] ovv, ord, no; wire [7:0] nn; wire be, br_; wire [7:0] bk, bd; wire bempty;
    brg_merge_v1 #(.NI(1)) merge (.clk(clk), .rst(rst), .m_we(we && k == 3'd1), .m_a(ad), .m_d(d[4:0]), .wv(wv), .word(word), .ov(mv), .ow(mw), .ordy(mr), .ev_un(un), .ev_ua(ua), .ev_lost(ml));
    brg_obuf_v2 #(.NS(8), .NB(2)) buffer (.clk(clk), .rst(rst), .zero(anew), .l_we(we && k == 3'd2), .l_a(ad), .l_d(d[13:0]), .newest(newest), .limit(limit), .tmax(tmax), .word(mw), .wv(mv), .wr(mr), .o_value(ov), .o_ident(oi), .o_seq(os), .o_v(ovv), .o_r(ord),
        .ev(be), .ev_kind(bk), .ev_data(bd), .ev_r(br_), .n_new(), .n_gave(), .n_full(), .n_none(), .peak(), .empty(bempty), .used(used));
    brg_events_v1 #(.NI(1), .NO(2)) reports (.clk(clk), .rst(rst), .xb(xb), .xw(xw), .xj(xj), .xn(xn), .un(un), .ua(ua), .no(no), .nn(nn), .be(be), .bk(bk), .bd(bd), .br(br_), .ev(ev), .ev_k(ev_k), .ev_d(ev_d), .ev_r(ev_r), .lost(el));
    assign lost = ml | el; assign idle = !boot && !mv && bempty && (&ord);
    // line out 0 'bus_a'
    wire [7:0] ob0; wire obv0, obr0;
    wf_can_tx_v1 prot_out0 (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[0]), .wr(ord[0]), .b(ob0), .bv(obv0), .blast(), .br(obr0), .n_ok());
    assign no[0] = 1'b0; assign nn[3:0] = 4'd0;
    assign out_b[7:0] = ob0; assign out_bv[0] = obv0; assign obr0 = out_br[0]; assign out_tx[0] = 1'b1;
    // line out 1 'bus_b'
    wire [7:0] ob1; wire obv1, obr1;
    wf_can_tx_v1 prot_out1 (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[1]), .wr(ord[1]), .b(ob1), .bv(obv1), .blast(), .br(obr1), .n_ok());
    assign no[1] = 1'b0; assign nn[7:4] = 4'd0;
    assign out_b[15:8] = ob1; assign out_bv[1] = obv1; assign obr1 = out_br[1]; assign out_tx[1] = 1'b1;
endmodule
`default_nettype wire
