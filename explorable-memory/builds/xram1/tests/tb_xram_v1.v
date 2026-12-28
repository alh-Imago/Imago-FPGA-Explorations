// the whole probe behind a real serial line; same stdin protocol as xmem2 (tests/tb_link_v1.v): w <hex>, r <n> <us>, q
`timescale 1ns/1ps
`default_nettype none
module tb_xram_v1; parameter CPB = 8;
    reg clk = 0; always #5 clk = ~clk; wire l0, l1, l2, l3, tx, line, s_busy, v; reg s_go = 0; reg [7:0] s_d = 0; wire [7:0] d;
    xram_top_v1 #(.CPB(CPB)) dut (.BOARD_CLK(clk), .UART_RX(line), .UART_TX(tx), .LED0_N(l0), .LED1_N(l1), .LED2_N(l2), .LED3_N(l3));
    board_uart_tx #(.CPB(CPB)) pc_tx (.clk(clk), .start(s_go), .data(s_d), .tx(line), .busy(s_busy));
    board_uart_rx #(.CPB(CPB)) pc_rx (.clk(clk), .rx(tx), .valid(v), .data(d));
    reg [7:0] q [0:1023]; integer qw = 0, qr = 0, k, n, us, i; reg [7:0] c;
    always @(posedge clk) if (v) begin q[qw & 1023] = d; qw = qw + 1; end
    initial begin repeat (400) @(negedge clk);
        forever begin k = $fscanf(32'h8000_0000, " %c", c); if (k != 1 || c == "q") $finish;
            if (c == "w") begin k = $fscanf(32'h8000_0000, "%x", s_d); while (s_busy) @(negedge clk); s_go = 1; @(negedge clk); s_go = 0; @(negedge clk); end
            else begin k = $fscanf(32'h8000_0000, "%d %d", n, us); i = 0; while (qw - qr < n && i < us * 27) begin @(negedge clk); i = i + 1; end
                while (qr < qw && n > 0) begin $write("%02x", q[qr & 1023]); qr = qr + 1; n = n - 1; end $write("\n"); $fflush; end
        end end
endmodule
`default_nettype wire
