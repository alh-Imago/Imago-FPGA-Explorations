// xram_top_v1 - which depths of 32-bit block RAM read right on the Tang Nano 20K? (115200 8N1, 27 MHz)
//
// Units: 0 = LUT RAM 64 words (control), 1 = block RAM 32 words (the shape proven before, control),
//        2 = 64, 3 = 128, 4 = 256, 5 = 512 words (a whole block RAM). Unit 7 = unit 1 with address bit 3 cut on purpose:
//        it must fail, which shows that the test can see a missing address bit.
// Commands, numbers low byte first:
//   'V'                      -> 'V' "XRAM1   "
//   'T' unit passes(2)       -> 'T' errors(4) first_bad_address(2) got(4) expected(4)
//        writes every word, then for each pass: reads every word, one a clock, then goes over all words again (up, down
//        or jumping, in turn), reading the old value and writing a new one in the next clock. Values depend on address and pass.
//   'W' unit address(2) d(4) -> '.'         'R' unit address(2) -> 'R' d(4)
// LEDs (active low): 0 heartbeat, 1 test running, 2 an error was seen (unit 7 included)
`default_nettype none
module xram_top_v1 #(parameter integer CPB = 234) (input wire BOARD_CLK, input wire UART_RX, output wire UART_TX,
    output wire LED0_N, output wire LED1_N, output wire LED2_N, output wire LED3_N);
    wire clk = BOARD_CLK;
    reg [7:0] por_cnt = 0; wire por = (por_cnt != 8'hFF); always @(posedge clk) if (por) por_cnt <= por_cnt + 8'd1;
    reg rx_q = 1; always @(posedge clk) rx_q <= UART_RX;
    wire rx_v; wire [7:0] rx_d; reg tx_start = 0; reg [7:0] tx_d = 0; wire tx_busy;
    board_uart_rx #(.CPB(CPB)) urx (.clk(clk), .rx(rx_q), .valid(rx_v), .data(rx_d));
    board_uart_tx #(.CPB(CPB)) utx (.clk(clk), .start(tx_start), .data(tx_d), .tx(UART_TX), .busy(tx_busy));

    reg [2:0] u = 0; reg [9:0] a = 0; reg we = 0; reg [31:0] d = 0; wire [31:0] q0, q1, q2, q3, q4, q5, q7;
    xram_lut_v1   #(.AW(6)) m0 (.clk(clk), .a(a), .we(we && u == 0), .d(d), .q(q0));
    xram_block_v1 #(.AW(5)) m1 (.clk(clk), .a(a), .we(we && u == 1), .d(d), .q(q1));
    xram_block_v1 #(.AW(6)) m2 (.clk(clk), .a(a), .we(we && u == 2), .d(d), .q(q2));
    xram_block_v1 #(.AW(7)) m3 (.clk(clk), .a(a), .we(we && u == 3), .d(d), .q(q3));
    xram_block_v1 #(.AW(8)) m4 (.clk(clk), .a(a), .we(we && u == 4), .d(d), .q(q4));
    xram_block_v1 #(.AW(9)) m5 (.clk(clk), .a(a), .we(we && u == 5), .d(d), .q(q5));
    xram_block_v1 #(.AW(5)) m7 (.clk(clk), .a({a[9:4], 1'b0, a[2:0]}), .we(we && u == 7), .d(d), .q(q7));
    wire [31:0] q = (u == 0) ? q0 : (u == 1) ? q1 : (u == 2) ? q2 : (u == 3) ? q3 : (u == 4) ? q4 : (u == 5) ? q5 : q7;
    wire [9:0] top = (u == 0 || u == 2) ? 10'd63 : (u == 1 || u == 7) ? 10'd31 : (u == 3) ? 10'd127 : (u == 4) ? 10'd255 : 10'd511;

    function [31:0] h(input [9:0] ad, input [15:0] p); reg [31:0] x;
        begin x = {ad, p[5:0], p} ^ 32'h9E3779B9; x = x ^ (x << 13); x = x ^ (x >> 17); h = x ^ (x << 5); end endfunction

    localparam IDLE = 0, ARG = 1, FILL = 2, RD = 3, RD2 = 4, MA = 5, MB = 6, MC = 7, WR = 8, R0 = 9, R1 = 10, R2 = 11, SEND = 12, MD = 13, RD0 = 14;
    reg [3:0] st = IDLE; reg [7:0] cmd = 0; reg [55:0] g = 0; reg [2:0] need = 0, got = 0;
    reg [15:0] p = 0; reg [9:0] i = 0, a1 = 0, a2 = 0; reg v1 = 0, v2 = 0;
    reg [31:0] errs = 0, bgot = 0, bexp = 0; reg [15:0] bad = 0; reg [3:0] ti = 0, tn = 0; reg [31:0] rq = 0; reg sticky = 0;
    // up, down, or jumping by an odd step
    wire [9:0] ord = (p[1:0] == 0) ? i : (p[1:0] == 1) ? top - i : ((i * 10'd181 + {4'd0, p[7:2]}) & top);
    wire chk = v2 || (st == MD); wire [9:0] ca = v2 ? a2 : a; wire [31:0] ex = h(ca, p);
    wire [111:0] rep = {bexp, bgot, bad, errs}; localparam [63:0] NAME = "XRAM1   ";
    always @(posedge clk) begin
        tx_start <= 0; we <= 0; v2 <= v1; v1 <= 0; a2 <= a1;
        if (st == FILL || st == MA) begin end
        if (chk && q != ex) begin
            sticky <= 1; if (errs == 0) begin bad <= {6'd0, ca}; bgot <= q; bexp <= ex; end
            if (errs != 32'hFFFFFFFF) errs <= errs + 1;
        end
        if (por) begin st <= IDLE; sticky <= 0; end else case (st)
        IDLE: if (rx_v) begin
                  cmd <= rx_d; got <= 0; ti <= 0; tn <= 1; need <= (rx_d == "W") ? 3'd7 : 3'd3;
                  if (rx_d == "T" || rx_d == "W" || rx_d == "R") st <= ARG;
                  else begin st <= SEND; if (rx_d == "V") tn <= 9; else cmd <= "?"; end
              end
        ARG:  if (rx_v) begin
                  g <= {rx_d, g[55:8]}; got <= got + 3'd1;
                  if (got + 3'd1 == need) begin
                      errs <= 0; bad <= 0; bgot <= 0; bexp <= 0; p <= 0; i <= 0;
                      st <= (cmd == "T") ? FILL : (cmd == "W") ? WR : R0;
                      u <= (cmd == "W") ? g[10:8] : g[42:40];
                  end
              end
        // after ARG: W has unit g[7:0], address g[23:8], data g[55:24]; T and R have unit g[39:32], then 16 bits g[55:40]
        FILL: begin a <= i; d <= h(i, 0); we <= 1; i <= i + 10'd1; if (i == top) begin i <= 0; st <= RD0; end end
        RD0:  st <= RD;
        RD:   begin a <= i; a1 <= i; v1 <= 1; i <= i + 10'd1; if (i == top) begin i <= 0; st <= RD2; end end      // a read every clock
        RD2:  if (!v1 && !v2) st <= MA;
        MA:   begin a <= ord; st <= MB; end
        MB:   st <= MC;                                              // the RAM takes the address at the next edge
        MC:   begin d <= h(a, p + 16'd1); st <= MD; end
        MD:   begin we <= 1; i <= i + 10'd1;                         // the old value is checked here, the new one written behind it
                  if (i == top) begin i <= 0; p <= p + 16'd1; if (p + 16'd1 == g[55:40]) begin st <= SEND; tn <= 15; end else st <= RD0; end
                  else st <= MA;
              end
        WR:   begin a <= g[17:8]; d <= g[55:24]; we <= 1; cmd <= "."; st <= SEND; end
        R0:   begin a <= g[49:40]; st <= R1; end
        R1:   st <= R2;
        R2:   begin rq <= q; tn <= 5; st <= SEND; end
        SEND: if (!tx_busy && !tx_start) begin
                  if (ti == tn) st <= IDLE;
                  else begin
                      tx_start <= 1; ti <= ti + 4'd1;
                      tx_d <= (ti == 0) ? cmd : (cmd == "V") ? NAME[8*(8 - ti) +: 8] : (cmd == "R") ? rq[8*(ti - 1) +: 8] : rep[8*(ti - 1) +: 8];
                  end
              end
        default: st <= IDLE;
        endcase
    end
    reg [24:0] hb = 0; always @(posedge clk) hb <= hb + 25'd1;
    assign LED0_N = ~hb[24]; assign LED1_N = (st == IDLE); assign LED2_N = ~sticky; assign LED3_N = 1'b1;
endmodule
`default_nettype wire
