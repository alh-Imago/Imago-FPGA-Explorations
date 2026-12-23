// wfk7_t3_top_v1.v (build wfsens4, step 1): the SMALLEST design that shows whether the Kintex card's JTAG user register 3 (BSCANE2 chain 3, IR 0x22) can carry a byte link, with the id table behind it. Nothing else in the chip (no grid, no S-Core).
// jtag_link_v2 (core, unchanged) on chain 3 -> wf_idtable_link_v1 -> wf_idtable_v1. Leds: 0 heartbeat, 1 link in use, 2 the table link has counted a bad byte.
`default_nettype none
module wfk7_t3_top_v1 #(parameter integer JK = 32, parameter integer RXGAP = 64) (input wire SYS_CLK, output wire [2:0] led);
    wire clk = SYS_CLK;
    reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1;
    wire j_drck, j_capture, j_shift, j_sel, j_tdi, j_tdo;
    BSCANE2 #(.JTAG_CHAIN(3)) bscan3 (.CAPTURE(j_capture), .DRCK(j_drck), .RESET(), .RUNTEST(), .SEL(j_sel), .SHIFT(j_shift), .TCK(), .TDI(j_tdi), .TMS(), .UPDATE(), .TDO(j_tdo));
    wire [7:0] rb_data, tb_data; wire rb_valid, tb_send, tb_busy, link_act;
    jtag_link_v2 #(.K(JK), .RXGAP(RXGAP)) jl3 (.clk(clk), .rst(!por_done), .j_drck(j_drck), .j_capture(j_capture), .j_shift(j_shift), .j_sel(j_sel), .j_tdi(j_tdi), .j_tdo(j_tdo),
        .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .act(link_act));
    wire we; wire [5:0] wa, ra; wire [31:0] wd, rd; wire [15:0] n_bad, n_wr; wire [31:0] q_entry; wire [20:0] q_in, q_len, q_scr;
    wf_idtable_link_v1 tl (.clk(clk), .rst(!por_done), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .we(we), .wa(wa), .wd(wd), .ra(ra), .rd(rd), .n_bad(n_bad), .n_wr(n_wr));
    wf_idtable_v1 tbl (.clk(clk), .rst(!por_done), .we(we), .wa(wa), .wd(wd), .ra(ra), .rd(rd), .q_id(n_wr[3:0]), .q_entry(q_entry), .q_job(n_wr[3:0]), .q_in_base(q_in), .q_len_a(q_len), .q_script(q_scr));
    reg [25:0] hb = 0; always @(posedge clk) hb <= hb + 1'b1;
    // the query ports are tied to a counter only so that synthesis keeps the table (a real build will use them); their value is not used
    wire keep = ^q_entry ^ ^q_in ^ ^q_len ^ ^q_scr;
    assign led = {(n_bad != 16'd0), link_act, hb[25] ^ (keep & 1'b0)};
endmodule
