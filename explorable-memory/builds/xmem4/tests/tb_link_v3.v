// The whole Tang top behind a real serial line, driven by the PC program over stdin/stdout (see SimPort in
// card/xmem_host_v1.py). Lines in: "w <hex byte>" send a byte; "r <n> <us>" run until n bytes have come back
// or that many microseconds have passed, then print them; "f <n>" the SD card refuses the next n writes; "q" quit.
`timescale 1ns/1ps
`default_nettype none
module tb_link_v3;
    parameter CPB = 16; parameter MS = 1000;
    reg clk = 0; always #5 clk = ~clk;                 // counted in clocks; 27 clocks = 1 us of card time
    wire l0, l1, l2, l3; wire tx; reg s_go = 0; reg [7:0] s_d = 0; wire line, s_busy, v; wire [7:0] d;
    wire sck, scmd, sdat, scs; parameter SECTORS = 1024;
    sd_card_model_v2 #(.BLOCKS(SECTORS), .BUSY(300)) card (.sclk(sck), .mosi(scmd), .cs_n(scs), .miso(sdat));
    xmem_top_tang_v3 #(.CPB(CPB), .MS(MS), .INIT_DIV(4), .RSTW(6)) dut (.SD_CLK(sck), .SD_CMD(scmd), .SD_DAT0(sdat), .SD_DAT3(scs), .BOARD_CLK(clk), .UART_RX(line), .UART_TX(tx), .LED0_N(l0), .LED1_N(l1), .LED2_N(l2), .LED3_N(l3));
    board_uart_tx #(.CPB(CPB)) pc_tx (.clk(clk), .start(s_go), .data(s_d), .tx(line), .busy(s_busy));
    board_uart_rx #(.CPB(CPB)) pc_rx (.clk(clk), .rx(tx), .valid(v), .data(d));
    reg [7:0] q [0:65535]; integer qw = 0, qr = 0, k, n, us, i; reg [7:0] c;
    always @(posedge clk) if (v) begin q[qw & 65535] = d; qw = qw + 1; end
    initial begin
        repeat (400) @(negedge clk);
        forever begin
            k = $fscanf(32'h8000_0000, " %c", c);
            if (k != 1 || c == "q") $finish;
            if (c == "f") k = $fscanf(32'h8000_0000, "%d", card.fail_n);
            else if (c == "w") begin
                k = $fscanf(32'h8000_0000, "%x", s_d);
                while (s_busy) @(negedge clk);
                s_go = 1; @(negedge clk); s_go = 0; @(negedge clk);
            end else begin
                k = $fscanf(32'h8000_0000, "%d %d", n, us);
                i = 0; while (qw - qr < n && i < us * 27) begin @(negedge clk); i = i + 1; end
                while (qr < qw && n > 0) begin $write("%02x", q[qr & 65535]); qr = qr + 1; n = n - 1; end
                $write("\n"); $fflush;
            end
        end
    end
endmodule
`default_nettype wire
