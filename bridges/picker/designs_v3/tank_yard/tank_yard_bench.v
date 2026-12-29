// tank_yard_bench.v: made by gen_bridge_v2.py: the bridge with the test player, for the simulation and for a card without wires.
`default_nettype none
module tank_yard_bench (input wire clk, input wire rst, input wire [7:0] rb_data, input wire rb_valid, output wire [7:0] tb_data, output wire tb_send, input wire tb_busy, output wire [15:0] n_lost, output wire quiet, output wire [1:0] go);
    wire [1:0] rx, bv; wire [15:0] b; wire [1:0] tx, obv, obr; wire [15:0] ob; wire we, ev, evr, lost, idle, pq; wire [2:0] k; wire [5:0] a; wire [15:0] d; wire [7:0] ek, ed; wire [3:0] used; assign quiet = idle && pq;
    brg_play_v2 #(.NI(2), .NO(2), .IN_SER(4'd3), .OUT_SER(4'd3), .IN_CPB({16'd0, 16'd0, 16'd2604, 16'd5208}), .IN_BT({24'd0, 24'd0, 24'd28644, 24'd57288}), .PAUSE({26'd0, 26'd0, 26'd182280, 26'd520800}), .OUT_CPB({16'd0, 16'd0, 16'd434, 16'd10417}), .OUT_BT({16'd0, 16'd0, 16'd4340, 16'd104170}), .MARK(64'hd6d9ddface496d41)) play (.clk(clk), .rst(rst), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy),
        .in_rx(rx), .in_b(b), .in_bv(bv), .out_tx(tx), .out_go(go), .out_b(ob), .out_bv(obv), .out_br(obr), .cfg_we(we), .cfg_k(k), .cfg_a(a), .cfg_d(d), .ev(ev), .ev_k(ek), .ev_d(ed), .ev_r(evr), .lost(lost), .used(used), .idle(idle), .n_lost(n_lost), .quiet(pq));
    tank_yard_bridge bridge (.clk(clk), .rst(rst), .in_rx(rx), .in_b(b), .in_bv(bv), .out_tx(tx), .out_go(go), .out_b(ob), .out_bv(obv), .out_br(obr), .cfg_we(we), .cfg_k(k), .cfg_a(a), .cfg_d(d), .ev(ev), .ev_k(ek), .ev_d(ed), .ev_r(evr), .lost(lost), .used(used), .idle(idle));
endmodule
`default_nettype wire
