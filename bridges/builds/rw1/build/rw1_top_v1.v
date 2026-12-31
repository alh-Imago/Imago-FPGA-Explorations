// rw1_top_v1.v (bridges, build rw1): the first real wires. Tang Nano 20K, 27 MHz. An ESP32 sends Modbus RTU on one wire; the Tang checks each frame, turns it into the 32-bit word and sends it back as NMEA text on another. The PC looks on over USB.
//   LINE_IN  pin 72 <- ESP32 IO17, 19200 baud 8N1      LINE_OUT pin 86 -> ESP32 IO16, 19200 baud 8N1      UART_TX pin 69 -> PC, 115200
//   LEDs (lit = low): 0 = on, blinks once a second; 1 = a good frame; 2 = a refused frame; 3 = a sentence sent; 4 = the wire from the ESP32 is low (nothing connected gives 'off', by the pull-up)
`default_nettype none
module rw1_top_v1 #(parameter integer LCPB = 1406, parameter integer CPB = 234, parameter integer SEC = 27000000, parameter [15:0] GAP = 16'd49219) (
    input wire BOARD_CLK, input wire LINE_IN, output wire LINE_OUT, output wire UART_TX, output wire LED0_N, output wire LED1_N, output wire LED2_N, output wire LED3_N, output wire LED4_N);
    wire clk = BOARD_CLK; reg [7:0] rc = 0; wire rst = !rc[7]; always @(posedge clk) if (rst) rc <= rc + 1'b1;
    // line in: bytes, Modbus, word
    wire bv; wire [7:0] b; board_uart_rx #(.CPB(LCPB)) lrx (.clk(clk), .rx(LINE_IN), .valid(bv), .data(b));
    wire [3:0] ti; wire [2:0] te = ti < 4'd3 ? 3'b001 : ti == 4'd3 ? 3'b111 : 3'b000;               // units 1 to 3: function 3, 4 bytes; unit 4: function 4, 2 bytes; others not in use
    wire wv, bad; wire [31:0] word; wire [2:0] why; wire [15:0] n_ok;
    wf_modbus_rx_v2 #(.GAP(GAP)) mrx (.clk(clk), .rst(rst), .b(b), .bv(bv), .t_id(ti), .t_entry(te), .wv(wv), .word(word), .ev_bad(bad), .ev_why(why), .n_ok(n_ok), .n_crc(), .n_fmt(), .n_addr(), .n_trunc(), .n_sat(), .n_gap(), .n_tab());
    reg [15:0] n_bad = 0; always @(posedge clk) if (rst) n_bad <= 0; else if (bad) n_bad <= n_bad + 1'b1;
    // a sentence is longer than a frame: 16 words can wait
    reg [31:0] f [0:15]; reg [4:0] wp = 0, rp = 0; wire some = (wp != rp), full = (wp - rp == 5'd16); wire tr;
    always @(posedge clk) begin if (wv && !full) f[wp[3:0]] <= word; if (rst) begin wp <= 0; rp <= 0; end else begin if (wv && !full) wp <= wp + 1'b1; if (some && tr) rp <= rp + 1'b1; end end
    // line out: NMEA, bytes
    wire [7:0] o; wire ov, olast, lbusy; wire ot = ov && !lbusy; wire [15:0] n_out;
    wf_nmea_tx_v1 ntx (.clk(clk), .rst(rst), .word(f[rp[3:0]]), .wv(some), .wr(tr), .t_id(), .t_entry(3'b001), .b(o), .bv(ov), .blast(olast), .br(ot), .ev_no(), .ev_why(), .ev_id(), .n_ok(n_out), .n_none(), .n_fit());
    board_uart_tx #(.CPB(LCPB)) ltx (.clk(clk), .start(ot), .data(o), .tx(LINE_OUT), .busy(lbusy));
    // the time for the translation: from the word to the first byte that leaves (counted when nothing else was waiting)
    reg cnt = 0; reg [15:0] dt = 0; reg dv = 0; reg [15:0] dq = 0;
    always @(posedge clk) begin dv <= 0; if (rst) cnt <= 0; else if (wv && !some && tr) begin cnt <= 1; dt <= 0; end else if (cnt) begin if (dt != 16'hFFFF) dt <= dt + 1'b1; if (ot) begin cnt <= 0; dv <= 1; dq <= dt; end end end
    rw1_monitor_v1 #(.CPB(CPB), .SEC(SEC)) mon (.clk(clk), .rst(rst), .bi(bv), .bi_d(b), .bo(ot), .bo_d(o), .w(wv), .w_d(word), .x(bad), .x_d(why), .d(dv), .d_d(dq), .n_ok(n_ok), .n_bad(n_bad), .n_out(n_out), .tx(UART_TX));
    // LEDs, long enough to see
    reg [24:0] sc = 0; reg [21:0] l1 = 0, l2 = 0, l3 = 0; always @(posedge clk) begin sc <= (sc == 25'd26999999) ? 25'd0 : sc + 1'b1; l1 <= wv ? ~22'd0 : l1 - (l1 != 0); l2 <= bad ? ~22'd0 : l2 - (l2 != 0); l3 <= (ot && olast) ? ~22'd0 : l3 - (l3 != 0); end
    reg [1:0] li = 2'b11; always @(posedge clk) li <= {li[0], LINE_IN};
    assign LED0_N = !(sc < 25'd3000000); assign LED1_N = (l1 == 0); assign LED2_N = (l2 == 0); assign LED3_N = (l3 == 0); assign LED4_N = li[1];
endmodule
`default_nettype wire
