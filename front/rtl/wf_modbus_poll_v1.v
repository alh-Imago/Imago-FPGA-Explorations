// wf_modbus_poll_v1.v (front): one Modbus line, whole: asks for N readings in turn, one every SLOT clocks, and gives each good answer as a word. Taken out of rw4_top_v1.v (build rw4), where units, registers and timing were fixed; here they come from parameters, one entry for each reading, entry 0 in the lowest bits.
//   UNIT 1..16, FN4 (function 4 instead of 3), FIRST the register, TWO (two registers = 4 bytes, else one), CHAN the channel its word carries. A unit can have several readings: the word's channel is that of the reading asked for, not of the unit.
//   Word: {CHAN, 3'b010 (Modbus), 1'b0, value[23:0]}, signed; (wv, word) stay until wr. n_drop counts readings that came while the one before was not taken yet.
//   An answer is heard only while one is due (LATE clocks from the end of the request) and taken only if it fits what was asked. Events for the report: bi a byte came in, bo one went out, bad with why (wf_modbus_rx_v3), none with the entry asked, dv with the time to the good answer in microseconds.
`default_nettype none
module wf_modbus_poll_v1 #(parameter integer N = 4, parameter [8*N-1:0] UNIT = 0, parameter [N-1:0] FN4 = 0, parameter [16*N-1:0] FIRST = 0, parameter [N-1:0] TWO = 0, parameter [4*N-1:0] CHAN = 0,
    parameter integer CPB = 1406, parameter integer LEAD = 81000, parameter [23:0] GAP = 24'd49219, parameter integer SLOT = 2700000, parameter integer LATE = 1620000, parameter integer USEC = 27) (
    input wire clk, input wire rst, input wire rx, output wire tx, output wire de, output reg wv, output reg [31:0] word, input wire wr,
    output wire bi, output wire [7:0] bi_d, output wire bo, output wire [7:0] bo_d, output wire bad, output wire [2:0] why, output wire none, output wire [3:0] none_d, output reg dv, output reg [15:0] dq,
    output reg good, output wire whole, output reg [15:0] n_ok, output reg [15:0] n_bad, output reg [15:0] n_none, output reg [15:0] n_drop);
    reg [31:0] slot = 0, late = 0; reg [3:0] who = N - 1; reg go = 0, open = 0; wire done; reg [7:0] us = 0; reg [15:0] took = 0;
    wire [7:0] unit = UNIT[8*who +: 8]; wire fn4 = FN4[who], two = TWO[who];
    wf_modbus_ask_v1 #(.CPB(CPB), .LEAD(LEAD), .HOLD(CPB)) ask (.clk(clk), .rst(rst), .go(go), .unit(unit), .fn4(fn4), .first(FIRST[16*who +: 16]), .many(two ? 16'd2 : 16'd1), .de(de), .tx(tx), .busy(), .done(done), .bo(bo), .bo_d(bo_d));
    wire rv; board_uart_rx #(.CPB(CPB)) lrx (.clk(clk), .rx(rx), .valid(rv), .data(bi_d)); assign bi = rv && open;
    wire [3:0] ti; wire mv; wire [31:0] mw; wire [2:0] te = (ti == unit[3:0] - 4'd1) ? {!two, fn4, 1'b1} : 3'b000;
    wf_modbus_rx_v3 #(.GAP(GAP)) mrx (.clk(clk), .rst(rst || !(open || mv || bad)), .b(bi_d), .bv(bi), .t_id(ti), .t_entry(te), .wv(mv), .word(mw), .ev_bad(bad), .ev_why(why), .n_ok(), .n_crc(), .n_fmt(), .n_addr(), .n_trunc(), .n_sat(), .n_gap(), .n_tab());
    assign whole = bad && (why == 3'd1 || why >= 3'd5);                                            // a whole answer, but not a good one; anything else may be noise before the answer: wait on
    assign none = open && !mv && !whole && (late == 0); assign none_d = who;
    initial begin wv = 0; dv = 0; good = 0; n_ok = 0; n_bad = 0; n_none = 0; n_drop = 0; end
    always @(posedge clk) begin go <= 0; dv <= 0; good <= 0;
        if (rst) begin slot <= 0; who <= N - 1; open <= 0; wv <= 0; n_ok <= 0; n_bad <= 0; n_none <= 0; n_drop <= 0; end
        else begin
            if (wv && wr) wv <= 0;
            slot <= (slot == SLOT - 1) ? 32'd0 : slot + 1'b1;
            if (slot == SLOT - 1) begin who <= (who == N - 1) ? 4'd0 : who + 1'b1; go <= 1; end
            if (done) begin open <= 1; late <= LATE; us <= 0; took <= 0; end
            else if (open) begin late <= late - (late != 0); us <= (us == USEC - 1) ? 8'd0 : us + 1'b1; if (us == USEC - 1 && took != 16'hFFFF) took <= took + 1'b1;
                if (mv) begin good <= 1; n_ok <= n_ok + 1'b1; dv <= 1; dq <= took; open <= 0; if (wv && !wr) n_drop <= n_drop + 1'b1; else begin wv <= 1; word <= {CHAN[4*who +: 4], mw[27:0]}; end end
                else if (whole) begin n_bad <= n_bad + 1'b1; open <= 0; end else if (none) begin n_none <= n_none + 1'b1; open <= 0; end end
        end end
endmodule
`default_nettype wire
