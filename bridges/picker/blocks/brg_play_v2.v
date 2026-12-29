// brg_play_v2.v (bridges, picker): brg_play_v1.v with wider time counters, for slow lines (from 1,200 baud at 50 MHz).
// Test player for any generated bridge: the PC plays all outside lines over one byte link. From brg_port_v4.v (build brg4), for NI lines in and NO lines out.
//   Line in i:  serial if IN_SER[i] (a transmitter here drives in_rx[i], CPB clocks a bit), otherwise bytes on in_b, in_bv. BT = clocks from byte to byte, PAUSE = silence after a burst.
//   Line out j: serial if OUT_SER[j] (a receiver here listens to out_tx[j]), otherwise bytes are taken from out_b, out_bv, one per OUT_BT clocks.
//
// PC -> card:  'D' line n, n bytes (1 to 64)   a burst on a line in
//              'K' kind address data(2)        one setting, see the generated bridge (kinds: 0 table, 1 map, 2 out list, 3 newest, 4 slots, 5 longest wait)
//              'H' lines                       bit j = 1: line out j is stopped
//              'S' lost(2) most slots used(1) -> 3 pairs 's'    'Z' both to 0    'V' the design's 8-byte mark
//              'I'  is everything done? -> 'i' 1 = no burst is playing and the bridge (idle) has nothing left to send
// card -> PC, always in pairs:  'a' + j, byte = from line out j;  kind, data = a report of the bridge (brg_events_v1);  '.' command = done;  'v' 's' byte;  '?' command = unknown
`default_nettype none
module brg_play_v2 #(parameter integer NI = 3, parameter integer NO = 1, parameter [3:0] IN_SER = 4'b0101, parameter [3:0] OUT_SER = 4'b0001, parameter [63:0] IN_CPB = 0, parameter [95:0] IN_BT = 0, parameter [103:0] PAUSE = 0,
    parameter [63:0] OUT_CPB = 0, parameter [63:0] OUT_BT = 0, parameter [63:0] MARK = 0) (
    input  wire clk, input wire rst, input wire [7:0] rb_data, input wire rb_valid, output reg [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output wire [NI-1:0] in_rx, output wire [8*NI-1:0] in_b, output wire [NI-1:0] in_bv, input wire [NO-1:0] out_tx, output wire [NO-1:0] out_go, input wire [8*NO-1:0] out_b, input wire [NO-1:0] out_bv, output wire [NO-1:0] out_br,
    output reg cfg_we, output reg [2:0] cfg_k, output reg [5:0] cfg_a, output reg [15:0] cfg_d, input wire ev, input wire [7:0] ev_k, input wire [7:0] ev_d, output wire ev_r, input wire lost, input wire [3:0] used,
    input wire idle, output reg [15:0] n_lost, output wire quiet);
    reg zero = 0; reg [NI-1:0] lpush = 0; reg [8:0] ld = 0; wire [NI-1:0] lfull, lq;
    genvar g; generate for (g = 0; g < NI; g = g + 1) begin : line
        reg [8:0] m [0:255]; reg [8:0] w = 0, r = 0, nb = 0; reg [26:0] t = 0; reg [7:0] o = 0; reg ov = 0; reg all = 0; wire [8:0] q = m[r[7:0]]; wire step = (t == 0) && (w != r) && (nb != 0 || all); assign lfull[g] = ((w - r) == 9'd256); assign lq[g] = (w == r) && (t == 0) && !ov;
        always @(posedge clk) begin
            ov <= 0;
            if (rst) begin w <= 0; r <= 0; nb <= 0; t <= 0; all <= 0; end
            else begin
                if (lpush[g] && lfull[g] && ld[8]) all <= 1; else if (w == r) all <= 0;                    // the end of a burst was lost: play whatever is there
                nb <= nb + (lpush[g] && !lfull[g] && ld[8]) - (step && nb != 0 && q[8]);
                if (lpush[g] && !lfull[g]) begin m[w[7:0]] <= ld; w <= w + 9'd1; end
                if (t != 0) t <= t - 27'd1; else if (step) begin o <= q[7:0]; ov <= 1; r <= r + 9'd1; t <= {3'd0, IN_BT[24*g +: 24]} + (q[8] ? {1'b0, PAUSE[26*g +: 26]} : 27'd0) - 27'd1; end
            end
        end
        if (IN_SER[g]) begin : ser assign in_b[8*g +: 8] = 8'd0; assign in_bv[g] = 1'b0; board_uart_tx #(.CPB(IN_CPB[16*g +: 16])) tx (.clk(clk), .start(ov), .data(o), .tx(in_rx[g]), .busy()); end
        else begin : par assign in_b[8*g +: 8] = o; assign in_bv[g] = ov; assign in_rx[g] = 1'b1; end
    end endgenerate
    // lines out: each byte waits in a place of its own until it is in the queue to the PC
    reg [NO-1:0] hold = 0, op = 0; reg [7:0] od [0:NO-1]; wire [NO-1:0] oin; wire [8*NO-1:0] obin;
    assign out_go = ~hold;
    generate for (g = 0; g < NO; g = g + 1) begin : outl
        if (OUT_SER[g]) begin : ser board_uart_rx #(.CPB(OUT_CPB[16*g +: 16])) rx (.clk(clk), .rx(out_tx[g]), .valid(oin[g]), .data(obin[8*g +: 8])); assign out_br[g] = 1'b0; end
        else begin : par reg [15:0] t = 0; assign out_br[g] = out_bv[g] && (t == 0) && !hold[g] && !op[g]; assign oin[g] = out_br[g]; assign obin[8*g +: 8] = out_b[8*g +: 8]; always @(posedge clk) if (rst) t <= 0; else if (out_br[g]) t <= OUT_BT[16*g +: 16] - 16'd1; else if (t != 0) t <= t - 16'd1; end
    end endgenerate
    // commands: a letter, then a fixed number of bytes
    localparam CMD = 0, ARG = 1, DB = 2, DO = 3, REP = 4; reg [3:0] peak = 0;
    reg [2:0] st = CMD; reg [7:0] c = 0; reg [31:0] a = 0; reg [2:0] an = 0, al = 0; reg [6:0] n = 0; reg [7:0] rk = 0; reg [63:0] rv = 0; reg [3:0] rn = 0; wire rtake;
    always @(posedge clk) begin
        lpush <= 0; zero <= 0; cfg_we <= 0;
        if (rst) begin st <= CMD; hold <= 0; end
        else case (st)
            CMD: if (rb_valid) begin c <= rb_data; an <= 0; st <= ARG; al <= 0; case (rb_data) "H": al <= 3'd1; "D": al <= 3'd2; "K": al <= 3'd4; default: st <= DO; endcase end
            ARG: if (rb_valid) begin a[8*an +: 8] <= rb_data; an <= an + 3'd1; if (an + 3'd1 == al) st <= DO; end
            DO: begin
                rv <= {56'd0, c}; rn <= 4'd1; rk <= "."; st <= REP;
                case (c)
                    "D": begin n <= a[14:8]; st <= (a[14:8] == 0) ? CMD : DB; end
                    "K": begin cfg_we <= 1; cfg_k <= a[2:0]; cfg_a <= a[13:8]; cfg_d <= a[31:16]; end
                    "H": hold <= a[NO-1:0];
                    "Z": zero <= 1;
                    "V": begin rk <= "v"; rn <= 4'd8; rv <= MARK; end
                    "I": begin rk <= "i"; rv <= {63'd0, (&lq) && lpush == 0 && op == 0 && !ev && idle}; end
                    "S": begin rk <= "s"; rn <= 4'd3; rv <= {40'd0, 4'd0, peak, n_lost}; end
                    default: rk <= "?";
                endcase
            end
            DB: if (rb_valid) begin ld <= {n == 7'd1, rb_data}; if (a[7:0] < NI) lpush[a[1:0]] <= 1; n <= n - 7'd1; if (n == 7'd1) st <= CMD; end
            REP: if (rtake) begin rv <= rv >> 8; rn <= rn - 4'd1; if (rn == 4'd1) st <= CMD; end
            default: st <= CMD;
        endcase
        if (rst || zero) peak <= 0; else if (used > peak) peak <= used;
    end
    initial begin cfg_we = 0; cfg_k = 0; cfg_a = 0; cfg_d = 0; tb_send = 0; n_lost = 0; end
    // to the PC: one queue of pairs: bytes of the lines out first, then reports, then answers
    reg [15:0] rq [0:1023]; reg [10:0] qw = 0, qr = 0; wire room = ((qw - qr) != 11'd1024); reg any; reg [1:0] s; reg half = 0; wire [15:0] qo = rq[qr[9:0]]; integer j;
    always @* begin any = 0; s = 0; for (j = NO - 1; j >= 0; j = j - 1) if (op[j]) begin any = 1; s = j; end end
    assign ev_r = room && !any && ev; assign rtake = room && !any && !ev && st == REP; assign quiet = (&lq) && lpush == 0 && op == 0 && qw == qr && st == CMD && !ev;
    always @(posedge clk) begin
        tb_send <= 0;
        if (rst) begin op <= 0; qw <= 0; qr <= 0; half <= 0; n_lost <= 0; end
        else begin
            if (room && any) op[s] <= 0;
            for (j = 0; j < NO; j = j + 1) if (oin[j]) begin op[j] <= 1; od[j] <= obin[8*j +: 8]; end
            if (zero) n_lost <= 0; else if (lost || (lpush & lfull) != 0 || (oin & op & ~((room && any) ? ({{(NO-1){1'b0}}, 1'b1} << s) : {NO{1'b0}})) != 0) n_lost <= n_lost + 16'd1;
            if (room && (any || ev || rtake)) begin rq[qw[9:0]] <= any ? {od[s], 8'h61 + {6'd0, s}} : ev ? {ev_d, ev_k} : {rv[7:0], rk}; qw <= qw + 11'd1; end
            if (qw != qr && !tb_busy && !tb_send) begin tb_data <= half ? qo[15:8] : qo[7:0]; tb_send <= 1; half <= !half; if (half) qr <= qr + 11'd1; end
        end
    end
endmodule
`default_nettype wire
