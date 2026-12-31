// rw2_monitor_v1.v (bridges, build rw2): rw1_monitor_v1.v (build rw1, left as it ran on the board) for a line on which the Tang asks. Lines of text for the PC (USB serial, 115200): a letter, hex digits, a line end.
//   T xx        a byte of a request went out                       B xx        a byte came in
//   W xxxxxxxx  a good answer, as the 32-bit word                  X x         refused: 1 check sum, 2 format, 3 address, 4 cut short, 5 value over 24 bits, 6 not what was asked for
//   N x         no answer in time from unit x                      D xxxx      microseconds from the end of the request to the good answer
//   C aaaabbbbccccdddd  once a second: good, refused for the check sum or as not asked for, no answer, reports lost because the PC line was too slow (each counts round at FFFF)
`default_nettype none
module rw2_monitor_v1 #(parameter integer CPB = 234, parameter integer SEC = 27000000) (input wire clk, input wire rst,
    input wire bi, input wire [7:0] bi_d, input wire bo, input wire [7:0] bo_d, input wire w, input wire [31:0] w_d, input wire x, input wire [2:0] x_d, input wire d, input wire [15:0] d_d, input wire q0, input wire [3:0] q0_d,
    input wire [15:0] n_ok, input wire [15:0] n_bad, input wire [15:0] n_none, output wire tx);
    // each kind waits in a register of its own until it gets into the queue
    reg [6:0] p = 0; reg [3:0] rq = 0; reg [7:0] rb = 0, rt = 0; reg [31:0] rw = 0; reg [2:0] rx_ = 0; reg [15:0] rd_ = 0; reg [15:0] lost = 0; reg [31:0] sec = 0; wire tick = (sec == SEC - 1);
    reg [70:0] q [0:63]; reg [5:0] wp = 0, rp = 0; wire [5:0] n = wp - rp; wire room = (n < 6'd60);
    wire [6:0] come = {q0, tick, d, bo, w, x, bi}; reg [6:0] go; reg [70:0] in;                              // {digits - 1 [3:0], letter without its top [2:0], 64 bits left aligned}
    always @* begin go = 0; in = 0;
        if (p[0]) begin go = 7'd1; in = {4'd1, 3'd0, rb, 56'd0}; end else if (p[1]) begin go = 7'd2; in = {4'd0, 3'd1, 1'b0, rx_, 60'd0}; end else if (p[2]) begin go = 7'd4; in = {4'd7, 3'd2, rw, 32'd0}; end
        else if (p[3]) begin go = 7'd8; in = {4'd1, 3'd3, rt, 56'd0}; end else if (p[4]) begin go = 7'd16; in = {4'd3, 3'd4, rd_, 48'd0}; end else if (p[5]) begin go = 7'd32; in = {4'd15, 3'd5, n_ok, n_bad, n_none, lost}; end
        else if (p[6]) begin go = 7'd64; in = {4'd0, 3'd6, rq, 60'd0}; end end
    integer i; reg [2:0] miss; always @* begin miss = 0; for (i = 0; i < 7; i = i + 1) if (come[i] && p[i] && !(go[i] && room)) miss = miss + 1'b1; end
    always @(posedge clk) begin
        sec <= tick ? 0 : sec + 1;
        if (bi) rb <= bi_d; if (bo) rt <= bo_d; if (w) rw <= w_d; if (x) rx_ <= x_d; if (d) rd_ <= d_d; if (q0) rq <= q0_d;
        if (rst) begin p <= 0; wp <= 0; lost <= 0; sec <= 0; end
        else begin p <= (p & ~(room ? go : 7'd0)) | come; lost <= lost + miss; if (room && go != 0) begin q[wp] <= in; wp <= wp + 1'b1; end end
    end
    reg [70:0] qo; always @(posedge clk) qo <= q[rp];
    // out: letter, digits, line end
    reg [70:0] h = 0; reg [1:0] st = 0; reg [4:0] k = 0; reg start = 0; reg [7:0] c = 0; wire busy; function [7:0] hex(input [3:0] v); hex = v > 9 ? 8'd55 + v : 8'd48 + v; endfunction
    function [7:0] letter(input [2:0] v); case (v) 0: letter = "B"; 1: letter = "X"; 2: letter = "W"; 3: letter = "T"; 4: letter = "D"; 5: letter = "C"; default: letter = "N"; endcase endfunction
    always @(posedge clk) begin start <= 0;
        if (rst) begin rp <= 0; st <= 0; end
        else if (st == 0) begin if (n != 0) st <= 1; end
        else if (st == 1) begin h <= qo; rp <= rp + 1'b1; k <= 0; st <= 2; end
        else if (!busy && !start) begin start <= 1; k <= k + 1'b1;
            if (k == 0) c <= letter(h[66:64]); else if (k <= {1'b0, h[70:67]} + 5'd1) begin c <= hex(h[63:60]); h[63:0] <= {h[59:0], 4'd0}; end else begin c <= 8'd10; st <= 0; end end
    end
    board_uart_tx #(.CPB(CPB)) u (.clk(clk), .start(start), .data(c), .tx(tx), .busy(busy));
endmodule
`default_nettype wire
