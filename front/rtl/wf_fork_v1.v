// wf_fork_v1.v (front, block route): one stream of words to N places. Each place takes the word once, in its own time; the next word comes when all have it. So the slowest sets the pace, and none misses a word.
`default_nettype none
module wf_fork_v1 #(parameter integer N = 2) (input wire clk, input wire rst, input wire v, input wire [31:0] w, output wire r, output wire [N-1:0] qv, output wire [31:0] q, input wire [N-1:0] qr);
    reg [N-1:0] has = 0; wire [N-1:0] now = has | (qv & qr); assign q = w; assign qv = {N{v}} & ~has; assign r = v && (&now);
    always @(posedge clk) if (rst || r) has <= 0; else has <= now;
endmodule
`default_nettype wire
