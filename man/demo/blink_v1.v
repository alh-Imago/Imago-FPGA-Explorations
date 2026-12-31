// blink_v1.v: one design for every board of man/: LED[0] changes once a second, LED[1] every two. Nothing in it says which board it is: clock and polarity come from board.vh, the pins from the pin file; man_v1.py writes both.
`include "board.vh"
`default_nettype none
module blink_v1 (input wire CLK, output wire [1:0] LED);
    reg [31:0] t = 0; reg [1:0] n = 0; always @(posedge CLK) if (t == `CLOCK_HZ - 1) begin t <= 0; n <= n + 1'b1; end else t <= t + 1'b1;
    assign LED = `LED_ON ? n : ~n;
endmodule
`default_nettype wire
