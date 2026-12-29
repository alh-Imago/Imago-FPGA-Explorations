// workshop_gateway_bench.v: made by gen_bridge_v1.py: the bridge with the test player, for the simulation and for a card without wires.
`default_nettype none
module workshop_gateway_bench (input wire clk, input wire rst, input wire [7:0] rb_data, input wire rb_valid, output wire [7:0] tb_data, output wire tb_send, input wire tb_busy, output wire [15:0] n_lost, output wire quiet, output wire [2:0] go);
    wire [2:0] rx, bv; wire [23:0] b; wire [2:0] tx, obv, obr; wire [23:0] ob; wire we, ev, evr, lost, idle, pq; wire [2:0] k; wire [5:0] a; wire [15:0] d; wire [7:0] ek, ed; wire [3:0] used; assign quiet = idle && pq;
    brg_play_v1 #(.NI(3), .NO(3), .IN_SER(4'd3), .OUT_SER(4'd3), .IN_CPB({16'd0, 16'd0, 16'd1302, 16'd434}), .IN_BT({16'd0, 16'd2000, 16'd14322, 16'd4774}), .PAUSE({20'd0, 20'd16000, 20'd100254, 20'd33418}), .OUT_CPB({16'd0, 16'd0, 16'd434, 16'd217}), .OUT_BT({16'd0, 16'd1000, 16'd4340, 16'd2170}), .MARK(64'h8d0265bf6db6b18c)) play (.clk(clk), .rst(rst), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy),
        .in_rx(rx), .in_b(b), .in_bv(bv), .out_tx(tx), .out_go(go), .out_b(ob), .out_bv(obv), .out_br(obr), .cfg_we(we), .cfg_k(k), .cfg_a(a), .cfg_d(d), .ev(ev), .ev_k(ek), .ev_d(ed), .ev_r(evr), .lost(lost), .used(used), .idle(idle), .n_lost(n_lost), .quiet(pq));
    workshop_gateway_bridge bridge (.clk(clk), .rst(rst), .in_rx(rx), .in_b(b), .in_bv(bv), .out_tx(tx), .out_go(go), .out_b(ob), .out_bv(obv), .out_br(obr), .cfg_we(we), .cfg_k(k), .cfg_a(a), .cfg_d(d), .ev(ev), .ev_k(ek), .ev_d(ed), .ev_r(evr), .lost(lost), .used(used), .idle(idle));
endmodule
`default_nettype wire
