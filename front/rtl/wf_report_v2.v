// wf_report_v2.v (front, block route): wf_report_v1 with one kind more: V, a word heard at a watch. What a design with one or two lines tells the PC, as text over its USB serial line. After rw4_monitor_v1.v (build rw4), now the same for every design: a letter, the number of the line (0 or 1), hex digits, a line end.
//   Bl xx a byte came in       Tl xx a byte of a request went out   Xl x refused, why   Nl x no answer to entry x   Dl xxxx microseconds to the good answer
//   W xxxxxxxx a word of the joined stream (no line number: its channel says whose it is)
//   V n xxxxxxxx (without blanks) a word that passed watch n (0 to F)
//   once a second: Cl and four counts of four digits (Modbus: good, refused, no answer, not taken; GPS: good, refused, 0, not taken)     S lost at the join, reports lost here, the design's number (four, four and eight digits)
//   Each count goes round at FFFF. ID is worked out from the description, so the PC can tell that this is the design it thinks it is.
`default_nettype none
module wf_report_v2 #(parameter integer CPB = 234, parameter integer SEC = 27000000, parameter [31:0] ID = 0) (input wire clk, input wire rst,
    input wire [1:0] b, input wire [15:0] b_d, input wire [1:0] t, input wire [15:0] t_d, input wire [1:0] x, input wire [5:0] x_d, input wire [1:0] n, input wire [7:0] n_d, input wire [1:0] d, input wire [31:0] d_d,
    input wire w, input wire [31:0] w_d, input wire seen, input wire [35:0] seen_d, input wire [127:0] c_d, input wire [15:0] s_d, output wire tx);
    localparam K = 15; reg [K-1:0] p = 0; reg [63:0] r [0:K-1]; reg [31:0] sec = 0; wire tick = (sec == SEC - 1); reg tick1 = 0, tick2 = 0; reg [15:0] lost = 0;
    // order in which waiting kinds go: bytes first, then what was made of them
    wire [K-1:0] come = {seen, tick2, tick1, tick, d, n, x, w, t, b}; reg [3:0] sel; reg some; integer i; always @* begin sel = 0; some = 0; for (i = K - 1; i >= 0; i = i - 1) if (p[i]) begin sel = i[3:0]; some = 1; end end
    function [4:0] digits(input [3:0] s); case (s) 0, 1, 2, 3: digits = 5'd2; 4: digits = 5'd8; 5, 6, 7, 8: digits = 5'd1; 9, 10: digits = 5'd4; 14: digits = 5'd9; default: digits = 5'd16; endcase endfunction
    function [7:0] letter(input [3:0] s); case (s) 0, 1: letter = "B"; 2, 3: letter = "T"; 4: letter = "W"; 5, 6: letter = "X"; 7, 8: letter = "N"; 9, 10: letter = "D"; 11, 12: letter = "C"; 14: letter = "V"; default: letter = "S"; endcase endfunction
    function second(input [3:0] s); case (s) 1, 3, 6, 8, 10, 12: second = 1; default: second = 0; endcase endfunction
    reg [67:0] q [0:63]; reg [5:0] wp = 0, rp = 0; wire [5:0] fill = wp - rp; wire room = (fill < 6'd60); wire [K-1:0] go = (some && room) ? ({{(K-1){1'b0}}, 1'b1} << sel) : {K{1'b0}};
    reg [3:0] miss; always @* begin miss = 0; for (i = 0; i < K; i = i + 1) if (come[i] && p[i] && !go[i]) miss = miss + 1'b1; end
    integer l; always @(posedge clk) begin sec <= tick ? 0 : sec + 1; tick1 <= tick; tick2 <= tick1;
        for (l = 0; l < 2; l = l + 1) begin if (b[l]) r[l] <= {b_d[8*l +: 8], 56'd0}; if (t[l]) r[2+l] <= {t_d[8*l +: 8], 56'd0}; if (x[l]) r[5+l] <= {1'b0, x_d[3*l +: 3], 60'd0}; if (n[l]) r[7+l] <= {n_d[4*l +: 4], 60'd0}; if (d[l]) r[9+l] <= {d_d[16*l +: 16], 48'd0}; end
        if (w) r[4] <= {w_d, 32'd0}; if (seen) r[14] <= {seen_d, 28'd0}; if (tick) r[11] <= c_d[63:0]; if (tick1) r[12] <= c_d[127:64]; if (tick2) r[13] <= {s_d, lost, ID};
        if (rst) begin p <= 0; wp <= 0; lost <= 0; sec <= 0; end
        else begin p <= (p & ~go) | come; lost <= lost + miss; if (go != 0) begin q[wp] <= {sel, r[sel]}; wp <= wp + 1'b1; end end end
    reg [67:0] qo; always @(posedge clk) qo <= q[rp];
    reg [67:0] h = 0; reg [2:0] st = 0; reg [4:0] k = 0; reg start = 0; reg [7:0] c = 0; wire busy; function [7:0] hex(input [3:0] v); hex = v > 9 ? 8'd55 + v : 8'd48 + v; endfunction
    always @(posedge clk) begin start <= 0;
        if (rst) begin rp <= 0; st <= 0; end
        else if (st == 0) begin if (fill != 0) st <= 1; end
        else if (st == 1) begin h <= qo; rp <= rp + 1'b1; k <= 0; st <= 2; end
        else if (!busy && !start) begin start <= 1;
            case (st)
              2: begin c <= letter(h[67:64]); st <= (h[67:64] == 4'd4 || h[67:64] == 4'd13 || h[67:64] == 4'd14) ? 3'd4 : 3'd3; end
              3: begin c <= second(h[67:64]) ? "1" : "0"; st <= 4; end
              4: begin c <= hex(h[63:60]); h[63:0] <= {h[59:0], 4'd0}; k <= k + 1'b1; if (k == digits(h[67:64]) - 5'd1) st <= 5; end
              default: begin c <= 8'd10; st <= 0; end
            endcase end
    end
    board_uart_tx #(.CPB(CPB)) u (.clk(clk), .start(start), .data(c), .tx(tx), .busy(busy));
endmodule
`default_nettype wire
