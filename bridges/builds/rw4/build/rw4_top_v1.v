// rw4_top_v1.v (bridges, build rw4): two lines at once on the Tang Nano 20K, 27 MHz: it asks four Modbus units (as build rw2) and listens to a GPS receiver (as build rw3); the readings of both become one stream of 32-bit words. The PC looks on over USB.
//   Modbus: LINE_IN pin 72, LINE_OUT pin 86, LINE_DE pin 53 (high = talk), 19200 baud      GPS: GPS_IN pin 71, 9600 baud      UART_TX pin 69 -> PC, 115200
//   LEDs (lit = low): 0 = on, blinks once a second; 1 = a good Modbus answer; 2 = a good GPS sentence; 3 = the GPS has a fix; 4 = something refused, or no answer
`default_nettype none
module rw4_top_v1 #(parameter integer LCPB = 1406, parameter integer GCPB = 2813, parameter integer CPB = 234, parameter integer SEC = 27000000, parameter [15:0] GAP = 16'd49219, parameter [23:0] GGAP = 24'd1350000, parameter integer LEAD = 81000, parameter integer SLOT = 2700000, parameter integer LATE = 1620000) (
    input wire BOARD_CLK, input wire LINE_IN, input wire GPS_IN, output wire LINE_OUT, output wire LINE_DE, output wire UART_TX, output wire LED0_N, output wire LED1_N, output wire LED2_N, output wire LED3_N, output wire LED4_N);
    wire clk = BOARD_CLK; reg [7:0] rc = 0; wire rst = !rc[7]; always @(posedge clk) if (rst) rc <= rc + 1'b1;
    // who is asked, and when: a new request every SLOT; an answer may take LATE
    reg [21:0] slot = 0; reg [1:0] who = 2'd3; reg go = 0; wire done; reg open = 0; reg [20:0] late = 0;
    wire fn4 = (who == 2'd3); wire [2:0] entry = fn4 ? 3'b111 : 3'b001;                             // units 1 to 3: function 3, two registers; unit 4: function 4, one register
    wire bo; wire [7:0] bo_d; wire asking;
    wf_modbus_ask_v1 #(.CPB(LCPB), .LEAD(LEAD), .HOLD(LCPB)) ask (.clk(clk), .rst(rst), .go(go), .unit({6'd0, who} + 8'd1), .fn4(fn4), .first(16'd0), .many(fn4 ? 16'd1 : 16'd2), .de(LINE_DE), .tx(LINE_OUT), .busy(asking), .done(done), .bo(bo), .bo_d(bo_d));
    // the answer: heard only while one is due, and only from the unit that was asked
    wire rv; wire [7:0] b; board_uart_rx #(.CPB(LCPB)) lrx (.clk(clk), .rx(LINE_IN), .valid(rv), .data(b)); wire bv = rv && open;
    wire [3:0] ti; wire wv, bad; wire [31:0] word; wire [2:0] why; wire [2:0] te = (ti == {2'd0, who}) ? entry : 3'b000;
    wf_modbus_rx_v2 #(.GAP(GAP)) mrx (.clk(clk), .rst(rst || !(open || wv || bad)), .b(b), .bv(bv), .t_id(ti), .t_entry(te), .wv(wv), .word(word), .ev_bad(bad), .ev_why(why), .n_ok(), .n_crc(), .n_fmt(), .n_addr(), .n_trunc(), .n_sat(), .n_gap(), .n_tab());
    wire whole = bad && (why == 3'd1 || why >= 3'd5);                                              // a whole answer, but not a good one; anything else may be noise before the answer: wait on
    wire none = open && !wv && !whole && (late == 0);
    reg [15:0] n_ok = 0, n_bad = 0, n_none = 0; reg [4:0] us = 0; reg [15:0] took = 0; reg dv = 0; reg [15:0] dq = 0;
    always @(posedge clk) begin go <= 0; dv <= 0;
        if (rst) begin slot <= 0; who <= 2'd3; open <= 0; n_ok <= 0; n_bad <= 0; n_none <= 0; end
        else begin
            slot <= (slot == SLOT - 1) ? 22'd0 : slot + 1'b1;
            if (slot == SLOT - 1) begin who <= who + 1'b1; go <= 1; end
            if (done) begin open <= 1; late <= LATE; us <= 0; took <= 0; end
            else if (open) begin late <= late - (late != 0); us <= (us == 5'd26) ? 5'd0 : us + 1'b1; if (us == 5'd26 && took != 16'hFFFF) took <= took + 1'b1;
                if (wv) begin n_ok <= n_ok + 1'b1; dv <= 1; dq <= took; open <= 0; end else if (whole) begin n_bad <= n_bad + 1'b1; open <= 0; end else if (none) begin n_none <= n_none + 1'b1; open <= 0; end end
        end end
    // the second line: GPS text
    wire gv; wire [7:0] gb; board_uart_rx #(.CPB(GCPB)) grx (.clk(clk), .rx(GPS_IN), .valid(gv), .data(gb));
    wire gwv, gwr, gok, gbad; wire [31:0] gword; wire [2:0] gwhy; wire [15:0] g_ok, g_bad, g_drop;
    wf_gps_rx_v1 #(.GAP(GGAP)) gps (.clk(clk), .rst(rst), .b(gb), .bv(gv), .wv(gwv), .word(gword), .wr(gwr), .ev_ok(gok), .ev_bad(gbad), .ev_why(gwhy), .n_ok(g_ok), .n_bad(g_bad), .n_drop(g_drop));
    // both become one stream; it is taken at the pace of joined wirefabs, a word every 1024 clocks at most
    wire qv; wire [31:0] q; wire [15:0] n_lost; reg [9:0] pace = 0; always @(posedge clk) pace <= pace + 1'b1; wire qr = (pace == 0);
    wf_two_in_v1 join_ (.clk(clk), .rst(rst), .a_v(wv), .a(word), .b_v(gwv), .b(gword), .b_r(gwr), .q_v(qv), .q(q), .q_r(qr), .n_lost(n_lost)); wire take = qv && qr;
    rw4_monitor_v1 #(.CPB(CPB), .SEC(SEC)) mon (.clk(clk), .rst(rst), .b(bv), .b_d(b), .t(bo), .t_d(bo_d), .x(bad), .x_d(why), .n(none), .n_d({2'd0, who} + 4'd1), .d(dv), .d_d(dq), .g(gv), .g_d(gb), .y(gbad), .y_d(gwhy), .w(take), .w_d(q), .c_d({n_ok, n_bad, n_none}), .e_d({g_ok, g_bad, n_lost, g_drop}), .tx(UART_TX));
    // LEDs, long enough to see
    reg [24:0] sc = 0; reg [21:0] l1 = 0, l2 = 0, l4 = 0; reg fix = 0; always @(posedge clk) begin sc <= (sc == 25'd26999999) ? 25'd0 : sc + 1'b1; l1 <= wv ? ~22'd0 : l1 - (l1 != 0); l2 <= gok ? ~22'd0 : l2 - (l2 != 0); l4 <= (whole || none || gbad) ? ~22'd0 : l4 - (l4 != 0); if (rst) fix <= 0; else if (take && q[31:25] == {4'd4, 3'b011}) fix <= (q[23:0] >= 24'd100); end
    assign LED0_N = !(sc < 25'd3000000); assign LED1_N = (l1 == 0); assign LED2_N = (l2 == 0); assign LED3_N = !fix; assign LED4_N = (l4 == 0);
endmodule
`default_nettype wire
