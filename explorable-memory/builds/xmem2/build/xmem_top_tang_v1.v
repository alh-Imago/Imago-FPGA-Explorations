// xmem_top_tang_v1 - explorable memory on the Tang Nano 20K, serial link to the PC (115200 8N1, 27 MHz)
//
// Commands from the PC (one byte, then its arguments). The PC keeps at most 60 bytes unanswered.
//   'V'            -> 'V' "XMEM2   " date(4) blocks(1)      design name, build date as hex digits, blocks held
//   'C'            -> '.'    clear everything, time back to 0, mode 0
//   'M' m          -> '.'    m = 0: time moves only by 'N';  1: 1 ms ticks;  2: 1 ms ticks and the card's own sensors
//   'N' n          -> '.'    n ticks, answered when they are done (mode 0)
//   'D' s v        -> '.'    a reading: sensor 0 to 7, value 0 to 255
//   'S'            -> 'S' now(4) waiting(1) lost_rows(2) flags(1)   flags: bit 0 tick overrun, bit 1 command bytes lost
//   'B'            -> 'B' waiting(1), and if waiting is not 0:  block(2) 41 words(164) sum(2)
//   'K' block(2)   -> '.' the block is freed, or '!' if it is not the oldest one (nothing is freed)
// Numbers are low byte first. sum = the bytes of block and words added up, 16 bits. Anything else -> '?'.
//
// The card's own sensors (mode 2), so that it can run with the PC away: at each tick, for each sensor whose
// sample time it is (now & MASK == 0), a 16-bit xorshift steps once and value = BASE + (x & SPREAD).
// LEDs (active low): 0 heartbeat, 1 blocks waiting, 2 rows lost, 3 tick or command overrun
`default_nettype none
`ifndef XMEM_DATE
`define XMEM_DATE 32'h20261228
`endif
module xmem_top_tang_v1 #(parameter integer CPB = 234, parameter integer MS = 27000, parameter integer NBLK = 24) (
    input wire BOARD_CLK, input wire UART_RX, output wire UART_TX,
    output wire LED0_N, output wire LED1_N, output wire LED2_N, output wire LED3_N);
    wire clk = BOARD_CLK;
    reg [7:0] por_cnt = 8'h00; wire por = (por_cnt != 8'hFF);
    always @(posedge clk) if (por) por_cnt <= por_cnt + 8'd1;

    reg rx_q = 1'b1; always @(posedge clk) rx_q <= UART_RX;
    wire rx_v; wire [7:0] rx_d; reg tx_start = 0; reg [7:0] tx_d = 0; wire tx_busy;
    board_uart_rx #(.CPB(CPB)) urx (.clk(clk), .rx(rx_q), .valid(rx_v), .data(rx_d));
    board_uart_tx #(.CPB(CPB)) utx (.clk(clk), .start(tx_start), .data(tx_d), .tx(UART_TX), .busy(tx_busy));

    // command bytes wait here while the last command is worked on
    reg [7:0] f [0:63]; reg [6:0] fw = 0, fr = 0; reg ovf = 0;
    wire f_any = (fw != fr), f_full = (fw - fr == 7'd64); wire [7:0] f_d = f[fr[5:0]];
    always @(posedge clk) if (rx_v && !f_full) f[fw[5:0]] <= rx_d;

    // the memory
    reg clr = 0, tick = 0, kfree = 0; reg [1:0] mode = 0;
    reg d_v = 0; reg [2:0] d_s = 0; reg [7:0] d_x = 0;
    reg gen_on = 0; reg [2:0] gi = 0; reg [15:0] x = 16'hACE1;
    wire ready, rd_ok, terr; wire [31:0] now, rd; wire [15:0] lost; wire [7:0] waiting; wire [12:0] rd_blk;
    reg [5:0] rw = 0;
    wire [11:0] mask = (gi < 2) ? 12'd7 : (gi == 2) ? 12'd15 : (gi == 3) ? 12'd31 : (gi == 4) ? 12'd63 : (gi == 5) ? 12'd127 : (gi == 6) ? 12'd255 : 12'd2047;
    wire [7:0] base   = (gi == 0) ? 8'd110 : (gi == 1) ? 8'd4 : (gi == 2) ? 8'd30 : (gi == 3) ? 8'd70 : (gi == 4) ? 8'd45 : (gi == 5) ? 8'd20 : (gi == 6) ? 8'd0 : 8'd90;
    wire [7:0] spread = (gi == 0) ? 8'd31 : (gi == 1) ? 8'd15 : (gi == 2) ? 8'd7 : (gi == 3) ? 8'd15 : (gi == 4) ? 8'd3 : (gi == 5) ? 8'd3 : (gi == 6) ? 8'd1 : 8'd7;
    wire [15:0] x1 = x ^ (x << 7), x2 = x1 ^ (x1 >> 9), x3 = x2 ^ (x2 << 8);
    wire due = gen_on && ((now[11:0] & mask) == 0);
    wire [7:0] gval = base + (x3[7:0] & spread);
    wire in_v = gen_on ? due : d_v;
    xmem_live_v2 #(.NBLK(NBLK)) mem (.clk(clk), .rst(por | clr), .tick(tick), .in_valid(in_v), .in_ready(ready),
        .in_sensor(gen_on ? gi : d_s), .in_value(gen_on ? gval : d_x),
        .waiting(waiting), .rd_blk(rd_blk), .rd_word(rw), .rd_data(rd), .rd_ok(rd_ok), .free(kfree),
        .now(now), .lost_rows(lost), .tick_err(terr));

    // time and the card's own sensors
    reg [15:0] ms = 0; reg [7:0] steps = 0; reg set_steps = 0; reg [7:0] a0 = 0, a1 = 0;
    always @(posedge clk) begin
        tick <= 0;
        if (por | clr) begin ms <= 0; steps <= 0; gen_on <= 0; gi <= 0; x <= 16'hACE1; end
        else begin
            if (mode == 0) begin
                ms <= 0;
                if (set_steps) steps <= a0;
                else if (steps != 0 && ready && !tick) begin tick <= 1; steps <= steps - 8'd1; end
            end else if (ms == MS - 1) begin ms <= 0; tick <= 1; gen_on <= (mode == 2); gi <= 0; end
            else ms <= ms + 16'd1;
            if (gen_on && ready && !tick) begin          // ready stays low until the tick has been dealt with
                if (due) x <= x3;
                gi <= gi + 3'd1; if (gi == 3'd7) gen_on <= 0;
            end
        end
    end

    // commands
    localparam IDLE = 0, ARG = 1, RUN = 2, SEND = 3, W1 = 4, W2 = 5, PUT = 6;
    reg [2:0] st = IDLE; reg [7:0] cmd = 0; reg [1:0] need = 0, have = 0;
    reg [7:0] ti = 0, tn = 0, wq = 0; reg [15:0] sum = 0; reg [31:0] now_q = 0; reg first = 0;
    wire [7:0] bi = ti - 8'd4;                                  // byte number inside the 41 words
    reg [7:0] txb;
    localparam [63:0] NAME = "XMEM2   ";
    wire [31:0] date = `XMEM_DATE;
    always @* begin
        txb = cmd;
        if (ti != 0) case (cmd)
            "V": txb = (ti <= 8) ? NAME[8*(8 - ti) +: 8] : (ti <= 12) ? date[8*(ti - 9) +: 8] : NBLK;
            "S": case (ti) 1: txb = now_q[7:0]; 2: txb = now_q[15:8]; 3: txb = now_q[23:16]; 4: txb = now_q[31:24];
                     5: txb = wq; 6: txb = lost[7:0]; 7: txb = lost[15:8]; default: txb = {6'd0, ovf, terr}; endcase
            default: case (ti) 1: txb = wq; 2: txb = rd_blk[7:0]; 3: txb = {3'd0, rd_blk[12:8]};
                     168: txb = sum[7:0]; 169: txb = sum[15:8]; default: txb = rd[8*bi[1:0] +: 8]; endcase
        endcase
    end
    always @(posedge clk) begin
        clr <= 0; kfree <= 0; set_steps <= 0; tx_start <= 0;
        if (rx_v) begin if (f_full) ovf <= 1; else fw <= fw + 7'd1; end
        if (por) begin st <= IDLE; fr <= 0; fw <= 0; ovf <= 0; mode <= 0; d_v <= 0; end
        else case (st)
        IDLE: if (f_any) begin
                  cmd <= f_d; fr <= fr + 7'd1; have <= 0; ti <= 0; tn <= 8'd1; sum <= 0; first <= 1;
                  need <= (f_d == "D" || f_d == "K") ? 2'd2 : (f_d == "N" || f_d == "M") ? 2'd1 : 2'd0;
                  st <= (f_d == "D" || f_d == "K" || f_d == "N" || f_d == "M") ? ARG : RUN;
              end
        ARG:  if (f_any) begin
                  if (have == 0) a0 <= f_d; else a1 <= f_d;
                  fr <= fr + 7'd1; have <= have + 2'd1; if (have + 2'd1 == need) st <= RUN;
              end
        RUN:  begin
                  first <= 0; now_q <= now; wq <= waiting; st <= SEND;
                  case (cmd)
                  "V": tn <= 8'd14;
                  "S": tn <= 8'd9;
                  "B": tn <= (waiting == 0) ? 8'd2 : 8'd170;
                  "C": begin clr <= 1; mode <= 0; ovf <= 0; cmd <= "."; end
                  "M": begin mode <= a0[1:0]; cmd <= "."; end
                  "K": begin kfree <= (waiting != 0 && {a1, a0} == {3'd0, rd_blk}); cmd <= (waiting != 0 && {a1, a0} == {3'd0, rd_blk}) ? "." : "!"; end
                  "N": begin st <= RUN; if (first) set_steps <= 1; else if (!set_steps && steps == 0 && ready && !tick) begin cmd <= "."; st <= SEND; end end
                  "D": begin
                           st <= RUN; d_s <= a0[2:0]; d_x <= a1;
                           if (first) d_v <= 1; else if (d_v && ready && !gen_on) begin d_v <= 0; cmd <= "."; st <= SEND; end
                       end
                  default: cmd <= "?";
                  endcase
              end
        SEND: if (!tx_busy && !tx_start) begin
                  if (ti == tn) st <= IDLE;
                  else if (cmd == "B" && ti >= 8'd4 && ti < 8'd168) begin rw <= bi[7:2]; st <= W1; end
                  else st <= PUT;
              end
        W1:   st <= W2;
        W2:   if (rd_ok) st <= PUT;
        PUT:  if (cmd == "B" && ti >= 8'd4 && ti < 8'd168 && !rd_ok) st <= W2;   // a row write took the RAM in between
              else begin
                  tx_d <= txb; tx_start <= 1; ti <= ti + 8'd1; st <= SEND;
                  if (cmd == "B" && ti >= 8'd2 && ti < 8'd168) sum <= sum + txb;
              end
        default: st <= IDLE;
        endcase
    end

    reg [24:0] hb = 0; always @(posedge clk) hb <= hb + 25'd1;
    assign LED0_N = ~hb[24]; assign LED1_N = (waiting == 0); assign LED2_N = (lost == 0); assign LED3_N = ~(terr | ovf);
endmodule
`default_nettype wire
