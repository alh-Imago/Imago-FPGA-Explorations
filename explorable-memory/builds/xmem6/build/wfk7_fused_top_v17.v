// wfk7_fused_top_v17.v (build xmem6): wfk7_fused_top_v16.v (build wfsens4, left as it ran on the card) plus the EXPLORABLE MEMORY: xmem_unit_v1 listens to the words arriving at the grid's sinks (ports tap_* of a grid treated with tap_grid_v1.py) and hands its blocks to the PC over JTAG user register 4 (BSCANE2 chain 4, IR 0x23).
// 50 MHz clock, three LEDs: led0 = heartbeat, led1 = a link in use or an S-Core block done, led2 = a fault (the grid's error flag, a byte lost in the bridge, a word that came too fast for the memory, an S-Core error or trap, an adapter error code, or a bad byte on the table link).
`default_nettype none
module wfk7_fused_top_v17 #(parameter integer TICK = 50000, parameter integer CPB = 434, parameter integer RXGAP = 4400, parameter integer JK = 32,
    parameter [20:0] OUT_BASE = 21'd4096, parameter integer OUTMAX = 32) (
    input  wire       SYS_CLK,
    output wire [2:0] led
);
    wire clk = SYS_CLK;
    reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1;
    // ---- the wirefab: JTAG user register 2 -> byte link -> serial bridge -> grid
    wire j_drck, j_capture, j_shift, j_sel, j_tdi, j_tdo;
    BSCANE2 #(.JTAG_CHAIN(2)) bscan2 (.CAPTURE(j_capture), .DRCK(j_drck), .RESET(), .RUNTEST(), .SEL(j_sel), .SHIFT(j_shift), .TCK(), .TDI(j_tdi), .TMS(), .UPDATE(), .TDO(j_tdo));
    wire [7:0] rb_data, tb_data; wire rb_valid, tb_send, tb_busy, link_act;
    jtag_link_v2 #(.K(JK), .RXGAP(RXGAP)) jl2 (.clk(clk), .rst(!por_done), .j_drck(j_drck), .j_capture(j_capture), .j_shift(j_shift), .j_sel(j_sel), .j_tdi(j_tdi), .j_tdo(j_tdo),
        .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .act(link_act));
    wire to_grid, from_grid, lost;
    wfk7_bridge_v2 #(.CPB(CPB)) br (.clk(clk), .rst(!por_done), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy),
        .ser_to_grid(to_grid), .ser_from_grid(from_grid), .lost(lost));
    wire k_vld, k_bit, k_tail, in_ready, o_bit, o_tail, o_adv, run_start;
    wire l0n, l1n, l2n, l3n;
    // ---- the detector (toy bank, 3 classes over 12 wires), on the second port pair
    wire d_vld, d_bit, d_tail, d_in_ready, d_o_bit, d_o_tail, d_o_adv, d_res; wire [15:0] d_nwin, d_ncfg, d_nbad;
    wire [3:0] t_id; wire [31:0] t_entry; wire [15:0] n_drop, n_prot;
    wf_id_front_v4 det (.clk(clk), .rst(!por_done), .in_vld(d_vld), .in_bit(d_bit), .in_tail(d_tail), .in_ready(d_in_ready), .out_rewind(run_start), .out_adv(d_o_adv), .out_bit(d_o_bit), .out_tail(d_o_tail), .t_id(t_id), .t_entry(t_entry), .res_ready(d_res), .n_win(d_nwin), .n_cfg(d_ncfg), .n_bad(d_nbad), .n_drop(n_drop), .n_prot(n_prot));
    wire p_clr, p_vld, p_bit, p_tail, p_kwe; wire [7:0] p_cell, p_src, p_kc; wire [8:0] p_kid;   // the grid's tap (used by the memory below)
    board_top_wfgrid #(.CPB(CPB)) grid (.BOARD_CLK(clk), .UART_RX(to_grid), .UART_TX(from_grid), .LED0_N(l0n), .LED1_N(l1n), .LED2_N(l2n), .LED3_N(l3n),
        .ad_k_vld(k_vld), .ad_k_bit(k_bit), .ad_k_tail(k_tail), .ad_in_ready(in_ready), .ad_out_bit(o_bit), .ad_out_tail(o_tail), .ad_out_adv(o_adv), .ad_run_start(run_start), .ad_res_i(ad_res_ready),
        .ad2_k_vld(d_vld), .ad2_k_bit(d_bit), .ad2_k_tail(d_tail), .ad2_in_ready(d_in_ready), .ad2_out_bit(d_o_bit), .ad2_out_tail(d_o_tail), .ad2_out_adv(d_o_adv), .ad2_res_i(d_res),
        .tap_clr(p_clr), .tap_vld(p_vld), .tap_bit(p_bit), .tap_tail(p_tail), .tap_cell(p_cell), .tap_src(p_src), .tap_kid_we(p_kwe), .tap_kid_cell(p_kc), .tap_kid(p_kid));
    // ---- the explorable memory: JTAG user register 4 -> byte link -> memory unit
    wire t4_drck, t4_capture, t4_shift, t4_sel, t4_tdi, t4_tdo;
    BSCANE2 #(.JTAG_CHAIN(4)) bscan4 (.CAPTURE(t4_capture), .DRCK(t4_drck), .RESET(), .RUNTEST(), .SEL(t4_sel), .SHIFT(t4_shift), .TCK(), .TDI(t4_tdi), .TMS(), .UPDATE(), .TDO(t4_tdo));
    wire [7:0] t4_rb, t4_tb; wire t4_rbv, t4_tbs, t4_tbb, t4_act, xm_trouble;
    jtag_link_v2 #(.K(32), .RXGAP(64)) jl4 (.clk(clk), .rst(!por_done), .j_drck(t4_drck), .j_capture(t4_capture), .j_shift(t4_shift), .j_sel(t4_sel), .j_tdi(t4_tdi), .j_tdo(t4_tdo),
        .rb_data(t4_rb), .rb_valid(t4_rbv), .tb_data(t4_tb), .tb_send(t4_tbs), .tb_busy(t4_tbb), .act(t4_act));
    xmem_unit_v1 #(.TICK(TICK)) xm (.clk(clk), .rst(!por_done), .tap_clr(p_clr), .tap_vld(p_vld), .tap_bit(p_bit), .tap_tail(p_tail), .tap_cell(p_cell), .tap_src(p_src), .tap_kid_we(p_kwe), .tap_kid_cell(p_kc), .tap_kid(p_kid),
        .rb_data(t4_rb), .rb_valid(t4_rbv), .tb_data(t4_tb), .tb_send(t4_tbs), .tb_busy(t4_tbb), .trouble(xm_trouble));
    // ---- the S-Core (its own JTAG link on USER1 is inside) with the adapter
    wire [2:0] sled; wire ad_busy, ad_res_ready; wire [3:0] ad_err; wire [15:0] ad_in_words;
    wire [3:0] t_id2, t_job; wire [31:0] t_entry2; wire [20:0] t_in_base, t_len_a, t_script;
    sc_top_k7_fused_v6 #(.OUT_BASE(OUT_BASE), .OUTMAX(OUTMAX), .NB(2), .S(8), .QD(16), .IMEM_WORDS(1024), .DMW(16), .DSH(256), .SHL(14), .FZ(1), .ULW(5), .NU(2), .MULU(6), .FAR_AW(16), .JK(32), .RXGAP(512))
        sc (.SYS_CLK(clk), .led(sled), .in_vld(k_vld), .in_bit(k_bit), .in_tail(k_tail), .in_ready(in_ready), .out_rewind(run_start), .out_adv(o_adv), .out_bit(o_bit), .out_tail(o_tail),
            .ad_busy(ad_busy), .ad_res_ready(ad_res_ready), .ad_err(ad_err), .ad_in_words(ad_in_words),
            .t_id(t_id2), .t_entry2(t_entry2), .t_job(t_job), .t_in_base(t_in_base), .t_len_a(t_len_a), .t_script(t_script));
    // ---- the host-loaded id table: JTAG user register 3 -> byte link -> parser -> table
    wire t3_drck, t3_capture, t3_shift, t3_sel, t3_tdi, t3_tdo;
    BSCANE2 #(.JTAG_CHAIN(3)) bscan3 (.CAPTURE(t3_capture), .DRCK(t3_drck), .RESET(), .RUNTEST(), .SEL(t3_sel), .SHIFT(t3_shift), .TCK(), .TDI(t3_tdi), .TMS(), .UPDATE(), .TDO(t3_tdo));
    wire [7:0] t3_rb, t3_tb; wire t3_rbv, t3_tbs, t3_tbb, t3_act;
    jtag_link_v2 #(.K(32), .RXGAP(64)) jl3 (.clk(clk), .rst(!por_done), .j_drck(t3_drck), .j_capture(t3_capture), .j_shift(t3_shift), .j_sel(t3_sel), .j_tdi(t3_tdi), .j_tdo(t3_tdo),
        .rb_data(t3_rb), .rb_valid(t3_rbv), .tb_data(t3_tb), .tb_send(t3_tbs), .tb_busy(t3_tbb), .act(t3_act));
    wire tw_we; wire [5:0] tw_wa, tw_ra; wire [31:0] tw_wd, tw_rd; wire [15:0] t_nbad, t_nwr;
    wf_idtable_link_v1 tl (.clk(clk), .rst(!por_done), .rb_data(t3_rb), .rb_valid(t3_rbv), .tb_data(t3_tb), .tb_send(t3_tbs), .tb_busy(t3_tbb), .we(tw_we), .wa(tw_wa), .wd(tw_wd), .ra(tw_ra), .rd(tw_rd), .n_bad(t_nbad), .n_wr(t_nwr));
    wf_idtable_v2 tbl (.clk(clk), .rst(!por_done), .we(tw_we), .wa(tw_wa), .wd(tw_wd), .ra(tw_ra), .rd(tw_rd), .q_id(t_id), .q_entry(t_entry), .q_id2(t_id2), .q_entry2(t_entry2), .q_job(t_job), .q_in_base(t_in_base), .q_len_a(t_len_a), .q_script(t_script));
    assign led[0] = sled[1];                       // heartbeat of the S-Core
    assign led[1] = link_act | t3_act | t4_act | sled[2];            // either link in use, or an S-Core block done
    assign led[2] = ~l2n | lost | sled[0] | (ad_err != 4'd0) | (t_nbad != 16'd0) | xm_trouble;
endmodule
