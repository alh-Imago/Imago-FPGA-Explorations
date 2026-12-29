// line_uart_tx_v1.v (bridges, build brg4): LINE block, bytes of an OUT block onto a serial wire, 8 bits, no parity, 1 stop bit, CPB clocks a bit. board_uart_tx (core repository, #1023) with the plugs b, bv, br.
//   go = 0: no new byte is started (the other side is not ready).
`default_nettype none
module line_uart_tx_v1 #(parameter integer CPB = 434) (input wire clk, input wire go, input wire [7:0] b, input wire bv, output wire br, output wire tx);
    wire busy; assign br = bv && go && !busy; board_uart_tx #(.CPB(CPB)) u (.clk(clk), .start(br), .data(b), .tx(tx), .busy(busy));
endmodule
`default_nettype wire
