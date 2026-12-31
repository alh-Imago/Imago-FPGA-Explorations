// rw4_monitor_v1.v (bridges, build rw4): the way of rw2_monitor_v1.v for two lines at once. Lines of text for the PC (USB serial, 115200): a letter, hex digits, a line end.
//   Modbus line:  T xx a byte of a request   B xx a byte came in   X x refused (whys of wf_modbus_rx_v2)   N x no answer from unit x   D xxxx microseconds to the good answer
//   GPS line:     G xx a byte came in        Y x refused (whys of wf_gps_rx_v1)
//   both:         W xxxxxxxx a word of the joined stream
//   once a second:  C good, refused, no answer, reports lost here      E good sentences, refused, words lost, sentences dropped      (four digits each, each counts round at FFFF)
`default_nettype none
module rw4_monitor_v1 #(parameter integer CPB = 234, parameter integer SEC = 27000000) (input wire clk, input wire rst,
    input wire b, input wire [7:0] b_d, input wire t, input wire [7:0] t_d, input wire x, input wire [2:0] x_d, input wire n, input wire [3:0] n_d, input wire d, input wire [15:0] d_d,
    input wire g, input wire [7:0] g_d, input wire y, input wire [2:0] y_d, input wire w, input wire [31:0] w_d, input wire [47:0] c_d, input wire [63:0] e_d, output wire tx);
    localparam K = 10; reg [K-1:0] p = 0; reg [63:0] r [0:K-1]; reg [31:0] sec = 0; wire tick = (sec == SEC - 1); reg tick2 = 0; reg [15:0] lost = 0;
    // order in which waiting kinds go: bytes first, then what was made of them
    wire [K-1:0] come = {tick2, tick, d, n, y, x, w, t, g, b}; reg [3:0] sel; reg some; integer i; always @* begin sel = 0; some = 0; for (i = K - 1; i >= 0; i = i - 1) if (p[i]) begin sel = i[3:0]; some = 1; end end
    function [3:0] digits(input [3:0] s); case (s) 0, 1, 2: digits = 4'd1; 3: digits = 4'd7; 4, 5, 6: digits = 4'd0; 7: digits = 4'd3; default: digits = 4'd15; endcase endfunction
    function [7:0] letter(input [3:0] s); case (s) 0: letter = "B"; 1: letter = "G"; 2: letter = "T"; 3: letter = "W"; 4: letter = "X"; 5: letter = "Y"; 6: letter = "N"; 7: letter = "D"; 8: letter = "C"; default: letter = "E"; endcase endfunction
    reg [67:0] q [0:63]; reg [5:0] wp = 0, rp = 0; wire [5:0] fill = wp - rp; wire room = (fill < 6'd60); wire [K-1:0] go = (some && room) ? ({{(K-1){1'b0}}, 1'b1} << sel) : {K{1'b0}};
    reg [3:0] miss; always @* begin miss = 0; for (i = 0; i < K; i = i + 1) if (come[i] && p[i] && !go[i]) miss = miss + 1'b1; end
    always @(posedge clk) begin sec <= tick ? 0 : sec + 1; tick2 <= tick;
        if (b) r[0] <= {b_d, 56'd0}; if (g) r[1] <= {g_d, 56'd0}; if (t) r[2] <= {t_d, 56'd0}; if (w) r[3] <= {w_d, 32'd0}; if (x) r[4] <= {1'b0, x_d, 60'd0}; if (y) r[5] <= {1'b0, y_d, 60'd0}; if (n) r[6] <= {n_d, 60'd0}; if (d) r[7] <= {d_d, 48'd0}; if (tick) r[8] <= {c_d, lost}; if (tick2) r[9] <= e_d;
        if (rst) begin p <= 0; wp <= 0; lost <= 0; sec <= 0; end
        else begin p <= (p & ~go) | come; lost <= lost + miss; if (go != 0) begin q[wp] <= {sel, r[sel]}; wp <= wp + 1'b1; end end end
    reg [67:0] qo; always @(posedge clk) qo <= q[rp];
    reg [67:0] h = 0; reg [1:0] st = 0; reg [4:0] k = 0; reg start = 0; reg [7:0] c = 0; wire busy; function [7:0] hex(input [3:0] v); hex = v > 9 ? 8'd55 + v : 8'd48 + v; endfunction
    always @(posedge clk) begin start <= 0;
        if (rst) begin rp <= 0; st <= 0; end
        else if (st == 0) begin if (fill != 0) st <= 1; end
        else if (st == 1) begin h <= qo; rp <= rp + 1'b1; k <= 0; st <= 2; end
        else if (!busy && !start) begin start <= 1; k <= k + 1'b1;
            if (k == 0) c <= letter(h[67:64]); else if (k <= {1'b0, digits(h[67:64])} + 5'd1) begin c <= hex(h[63:60]); h[63:0] <= {h[59:0], 4'd0}; end else begin c <= 8'd10; st <= 0; end end
    end
    board_uart_tx #(.CPB(CPB)) u (.clk(clk), .start(start), .data(c), .tx(tx), .busy(busy));
endmodule
`default_nettype wire
