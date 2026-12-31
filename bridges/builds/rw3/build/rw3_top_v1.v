// rw3_top_v1.v (bridges, build rw3): a real GPS receiver on a wire. Tang Nano 20K, 27 MHz. Listens to standard NMEA text and turns the good sentences into 32-bit words. The PC looks on over USB.
//   LINE_IN  pin 72 <- GPS TX, 9600 baud 8N1      UART_TX pin 69 -> PC, 115200      nothing is sent to the GPS
//   LEDs (lit = low): 0 = on, blinks once a second; 1 = a good sentence; 2 = a refused one; 3 = the GPS has a fix; 4 = the wire is low (nothing connected gives 'off', by the pull-up)
`default_nettype none
module rw3_top_v1 #(parameter integer LCPB = 2813, parameter integer CPB = 234, parameter integer SEC = 27000000, parameter [23:0] GAP = 24'd1350000) (
    input wire BOARD_CLK, input wire LINE_IN, output wire UART_TX, output wire LED0_N, output wire LED1_N, output wire LED2_N, output wire LED3_N, output wire LED4_N);
    wire clk = BOARD_CLK; reg [7:0] rc = 0; wire rst = !rc[7]; always @(posedge clk) if (rst) rc <= rc + 1'b1;
    wire bv; wire [7:0] b; board_uart_rx #(.CPB(LCPB)) lrx (.clk(clk), .rx(LINE_IN), .valid(bv), .data(b));
    reg [9:0] pace = 0; always @(posedge clk) pace <= pace + 1'b1; wire wr = (pace == 0);                  // a word every 1024 clocks at most, about what joined wirefabs take
    wire wv, ok, bad; wire [31:0] word; wire [2:0] why; wire [15:0] n_ok, n_bad, n_drop;
    wf_gps_rx_v1 #(.GAP(GAP)) gps (.clk(clk), .rst(rst), .b(b), .bv(bv), .wv(wv), .word(word), .wr(wr), .ev_ok(ok), .ev_bad(bad), .ev_why(why), .n_ok(n_ok), .n_bad(n_bad), .n_drop(n_drop));
    wire take = wv && wr;
    // from the last byte of a sentence to its first word
    reg [15:0] t = 0; reg wv_ = 0, first = 0; reg dv = 0; reg [15:0] dq = 0;
    always @(posedge clk) begin dv <= 0; wv_ <= wv; if (bv) begin t <= 0; first <= 1; end else if (t != 16'hFFFF) t <= t + 1'b1; if (wv && !wv_ && first) begin first <= 0; dv <= 1; dq <= t; end end
    rw1_monitor_v1 #(.CPB(CPB), .SEC(SEC)) mon (.clk(clk), .rst(rst), .bi(bv), .bi_d(b), .bo(1'b0), .bo_d(8'd0), .w(take), .w_d(word), .x(bad), .x_d(why), .d(dv), .d_d(dq), .n_ok(n_ok), .n_bad(n_bad), .n_out(n_drop), .tx(UART_TX));
    reg [24:0] sc = 0; reg [21:0] l1 = 0, l2 = 0; reg fix = 0; always @(posedge clk) begin sc <= (sc == 25'd26999999) ? 25'd0 : sc + 1'b1; l1 <= ok ? ~22'd0 : l1 - (l1 != 0); l2 <= bad ? ~22'd0 : l2 - (l2 != 0); if (rst) fix <= 0; else if (take && word[31:28] == 4'd4) fix <= (word[23:0] >= 24'd100); end
    reg [1:0] li = 2'b11; always @(posedge clk) li <= {li[0], LINE_IN};
    assign LED0_N = !(sc < 25'd3000000); assign LED1_N = (l1 == 0); assign LED2_N = (l2 == 0); assign LED3_N = !fix; assign LED4_N = li[1];
endmodule
`default_nettype wire
