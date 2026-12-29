// brg_port_v4.v (bridges, build brg4): three lines in, one buffered serial line out. From brg_port_v3.v (build brg3).
//   line 0 Modbus on a serial wire, line 1 CAN frames as bytes, line 2 NMEA text on a serial wire  ->  three IN blocks -> brg_merge_v1 -> brg_obuf_v1 -> out_nmea_v1 -> serial wire
//   The serial wires are inside the chip: this test port has a transmitter for each line in and a receiver at the line out. The three lines run at the same time.
//
// PC -> card (numbers low byte first):
//   'D' line n, n bytes (1 to 64)  a burst on that line, followed by a pause of 2 x GAP
//   'T' {line, number} entry(2)    table of the IN block on that line (its own meaning, see in_*.v)
//   'C' {line, number} {use, ch}   map: bit 4 in use, bits 3:0 channel
//   'R' {channel, entry} out(2)    out list: bit 12 use, bits 3:0 number in the sentence
//   'M' channels(2)  'L' slots  'O' ticks(2)   as in brg_port_v3: only the newest counts, slots in use, longest wait in units of 256 clocks
//   'H' 0/1                        1 = the line out is stopped
//   'S' counters    'Z' counters to 0    'V' name
// card -> PC, always in pairs:  'a' byte = received from the line out
//   'X' {line, why} = refused by an IN block     'J' {line, number} = the sender's sequence number jumped     'U' {line, number} = no channel for this number
//   'W' 'G' {marks, channel}, 'F' 'Q' channel = from the buffer, see brg_obuf_v1.v
//   '.' command = done, 'v' byte (8), 's' byte (30: fifteen 16-bit counters), '?' command = unknown
// n_lost counts what was lost inside without a report. It must stay 0.
`default_nettype none
module brg_port_v4 #(parameter [15:0] GAP = 16'd16709, parameter integer CPB = 434, parameter [15:0] CANB = 16'd1000, parameter [15:0] WAIT = 16'd39000, parameter integer NS = 8) (
    input  wire clk, input wire rst,
    input  wire [7:0] rb_data, input wire rb_valid,
    output reg  [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output reg  [15:0] n_lost);
    integer i; reg zero = 0;
    // the three lines in: a buffer each, bursts played when they are all in
    reg [2:0] lpush = 0; reg [8:0] ld = 0; wire [2:0] lfull, lquiet; wire [23:0] ib; wire [2:0] ibv;
    genvar g; generate for (g = 0; g < 3; g = g + 1) begin : line
        reg [8:0] m [0:255]; reg [8:0] w = 0, r = 0, nb = 0; reg [16:0] t = 0; reg [7:0] o = 0; reg ov = 0; reg all = 0;      // all: the end of a burst was lost because the buffer was full, so play whatever is there
        wire [8:0] q = m[r[7:0]]; wire step = (t == 0) && (w != r) && (nb != 0 || all); assign lfull[g] = ((w - r) == 9'd256); assign lquiet[g] = (w == r) && (t == 0);
        localparam [16:0] BT = (g == 1) ? {1'b0, CANB} : 11 * CPB;
        always @(posedge clk) begin
            ov <= 0;
            if (rst) begin w <= 0; r <= 0; nb <= 0; t <= 0; all <= 0; end
            else begin
                if (lpush[g] && lfull[g] && ld[8]) all <= 1; else if (w == r) all <= 0;
                nb <= nb + (lpush[g] && !lfull[g] && ld[8]) - (step && nb != 0 && q[8]);
                if (lpush[g] && !lfull[g]) begin m[w[7:0]] <= ld; w <= w + 9'd1; end
                if (t != 0) t <= t - 17'd1; else if (step) begin o <= q[7:0]; ov <= 1; r <= r + 9'd1; t <= q[8] ? BT + {GAP, 1'b0} : BT - 17'd1; end
            end
        end
        if (g == 1) begin : par assign ib[8*g +: 8] = o; assign ibv[g] = ov; end
        else begin : ser
            wire wire_; board_uart_tx #(.CPB(CPB)) tx (.clk(clk), .start(ov), .data(o), .tx(wire_), .busy());
            board_uart_rx #(.CPB(CPB)) rx (.clk(clk), .rx(wire_), .valid(ibv[g]), .data(ib[8*g +: 8]));
        end
    end endgenerate
    // the bridge
    reg [2:0] c_we = 0; reg [3:0] c_a = 0; reg [11:0] c_d = 0; reg m_we = 0; reg [5:0] m_a = 0; reg [4:0] m_d = 0; reg r_we = 0; reg [5:0] r_a = 0; reg [12:0] r_d = 0;
    reg [15:0] newest = 0, tmax = WAIT; reg [3:0] limit = NS; reg hold = 0;
    wire [2:0] wv, xb, xj; wire [95:0] word; wire [8:0] xw; wire [11:0] xn; wire mv, mr, un, mlost; wire [31:0] mw; wire [5:0] ua;
    in_modbus_v1 #(.GAP(GAP)) in0 (.clk(clk), .rst(rst), .cfg_we(c_we[0]), .cfg_a(c_a), .cfg_d(c_d), .b(ib[7:0]),   .bv(ibv[0]), .wv(wv[0]), .word(word[31:0]),  .ev_bad(xb[0]), .ev_why(xw[2:0]), .ev_jump(xj[0]), .ev_jn(xn[3:0]));
    in_can_v1    #(.GAP(GAP)) in1 (.clk(clk), .rst(rst), .cfg_we(c_we[1]), .cfg_a(c_a), .cfg_d(c_d), .b(ib[15:8]),  .bv(ibv[1]), .wv(wv[1]), .word(word[63:32]), .ev_bad(xb[1]), .ev_why(xw[5:3]), .ev_jump(xj[1]), .ev_jn(xn[7:4]));
    in_nmea_v1   #(.GAP(GAP)) in2 (.clk(clk), .rst(rst), .cfg_we(c_we[2]), .cfg_a(c_a), .cfg_d(c_d), .b(ib[23:16]), .bv(ibv[2]), .wv(wv[2]), .word(word[95:64]), .ev_bad(xb[2]), .ev_why(xw[8:6]), .ev_jump(xj[2]), .ev_jn(xn[11:8]));
    brg_merge_v1 #(.NI(3)) merge (.clk(clk), .rst(rst), .m_we(m_we), .m_a(m_a), .m_d(m_d), .wv(wv), .word(word), .ov(mv), .ow(mw), .ordy(mr), .ev_un(un), .ev_ua(ua), .ev_lost(mlost));
    wire [23:0] ov; wire [10:0] oi; wire [15:0] os; wire [1:0] ovv; wire ord; wire ev, evr; wire [7:0] evk, evd; wire [15:0] d_new, d_gave, d_full, d_none, d_ok; wire [3:0] peak; wire bempty;
    brg_obuf_v1 #(.NS(NS)) buf_ (.clk(clk), .rst(rst), .zero(zero), .l_we(r_we), .l_a(r_a), .l_d(r_d), .newest(newest), .limit(limit), .tmax(tmax), .word(mw), .wv(mv), .wr(mr),
        .o_value(ov), .o_ident(oi), .o_seq(os), .o_v(ovv), .o_r({1'b0, ord}), .ev(ev), .ev_kind(evk), .ev_data(evd), .ev_r(evr), .n_new(d_new), .n_gave(d_gave), .n_full(d_full), .n_none(d_none), .peak(peak), .empty(bempty));
    wire [7:0] ob; wire obv, obr, wire_o; wire rxv; wire [7:0] rxd;
    out_nmea_v1 out (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[0]), .wr(ord), .b(ob), .bv(obv), .blast(), .br(obr), .n_ok(d_ok));
    line_uart_tx_v1 #(.CPB(CPB)) lo (.clk(clk), .go(!hold), .b(ob), .bv(obv), .br(obr), .tx(wire_o));
    board_uart_rx #(.CPB(CPB)) rxo (.clk(clk), .rx(wire_o), .valid(rxv), .data(rxd));
    // counters
    reg [15:0] ok [0:2]; reg [15:0] bd [0:2]; reg [15:0] n_j = 0, n_u = 0, ok0 = 0; initial for (i = 0; i < 3; i = i + 1) begin ok[i] = 0; bd[i] = 0; end
    always @(posedge clk) if (rst || zero) begin for (i = 0; i < 3; i = i + 1) begin ok[i] <= 0; bd[i] <= 0; end n_j <= 0; n_u <= 0; ok0 <= rst ? 16'd0 : d_ok; end
        else begin for (i = 0; i < 3; i = i + 1) begin if (wv[i]) ok[i] <= ok[i] + 16'd1; if (xb[i]) bd[i] <= bd[i] + 16'd1; end if (xj != 0) n_j <= n_j + 16'd1; if (un) n_u <= n_u + 16'd1; end
    // commands: a letter, then a fixed number of bytes
    localparam CMD = 0, ARG = 1, DB = 2, DO = 3, REP = 4;
    reg [2:0] st = CMD; reg [7:0] c = 0; reg [23:0] a = 0; reg [1:0] an = 0, al = 0; reg [6:0] n = 0; reg [7:0] rk = 0; reg [239:0] rv = 0; reg [5:0] rn = 0; wire rtake;
    always @(posedge clk) begin
        lpush <= 0; zero <= 0; r_we <= 0; c_we <= 0; m_we <= 0;
        if (rst) st <= CMD;
        else case (st)
            CMD: if (rb_valid) begin
                c <= rb_data; an <= 0; st <= ARG; al <= 0;
                case (rb_data) "L", "H": al <= 2'd1; "D", "C", "M", "O": al <= 2'd2; "T", "R": al <= 2'd3; default: st <= DO; endcase
            end
            ARG: if (rb_valid) begin a[8*an +: 8] <= rb_data; an <= an + 2'd1; if (an + 2'd1 == al) st <= DO; end
            DO: begin
                rv <= {232'd0, c}; rn <= 6'd1; rk <= "."; st <= REP;
                case (c)
                    "D": begin n <= a[14:8]; st <= (a[14:8] == 0) ? CMD : DB; end
                    "T": begin c_we[a[5:4]] <= 1; c_a <= a[3:0]; c_d <= a[19:8]; end
                    "C": begin m_we <= 1; m_a <= a[5:0]; m_d <= a[12:8]; end
                    "R": begin r_a <= a[5:0]; r_d <= {a[20], 1'b0, a[18:8]}; r_we <= 1; end
                    "M": newest <= a[15:0];
                    "L": limit <= (a[3:0] == 0 || a[3:0] > NS) ? NS : a[3:0];
                    "O": tmax <= a[15:0];
                    "H": hold <= a[0];
                    "Z": zero <= 1;
                    "V": begin rk <= "v"; rn <= 6'd8; rv <= " 4EGDIRB"; end
                    "S": begin rk <= "s"; rn <= 6'd30; rv <= {n_lost, 12'd0, peak, d_none, d_full, d_gave, d_new, d_ok - ok0, n_u, n_j, bd[2], ok[2], bd[1], ok[1], bd[0], ok[0]}; end
                    default: rk <= "?";
                endcase
            end
            DB: if (rb_valid) begin ld <= {n == 7'd1, rb_data}; lpush[a[1:0]] <= 1; n <= n - 7'd1; if (n == 7'd1) st <= CMD; end
            REP: if (rtake) begin rv <= rv >> 8; rn <= rn - 6'd1; if (rn == 6'd1) st <= CMD; end
            default: st <= CMD;
        endcase
    end
    // reports to the PC: one queue of pairs. What comes as a pulse waits in a register: 0 to 2 = X, 3 to 5 = J, 6 = U, 7 = a byte from the line out
    reg [7:0] pp = 0; reg [15:0] pv [0:7]; wire [7:0] pin = {rxv, un, xj, xb}; reg [15:0] rq [0:511]; reg [9:0] qw = 0, qr = 0; wire room = ((qw - qr) != 10'd512);
    reg pany; reg [2:0] ps; integer j; always @* begin pany = 0; ps = 0; for (j = 7; j >= 0; j = j - 1) if (pp[j]) begin pany = 1; ps = j; end end
    wire pt = room && pany; assign evr = room && !pany && ev; assign rtake = room && !pany && !ev && st == REP; reg half = 0; wire [15:0] qo = rq[qr[8:0]];
    always @(posedge clk) begin
        tb_send <= 0;
        if (rst) begin pp <= 0; qw <= 0; qr <= 0; half <= 0; n_lost <= 0; end
        else begin
            if (pt) pp[ps] <= 0;
            for (j = 0; j < 3; j = j + 1) begin
                if (xb[j]) begin pp[j] <= 1; pv[j] <= {2'd0, j[1:0], 1'b0, xw[3*j +: 3], 8'h58}; end
                if (xj[j]) begin pp[3+j] <= 1; pv[3+j] <= {2'd0, j[1:0], xn[4*j +: 4], 8'h4A}; end
            end
            if (un) begin pp[6] <= 1; pv[6] <= {2'd0, ua, 8'h55}; end
            if (rxv) begin pp[7] <= 1; pv[7] <= {rxd, 8'h61}; end
            if (zero) n_lost <= 0; else if ((pin & pp & ~(pt ? (8'd1 << ps) : 8'd0)) != 0 || (lpush & lfull) != 0 || mlost) n_lost <= n_lost + 16'd1;
            if (pt || evr || rtake) begin rq[qw[8:0]] <= pt ? pv[ps] : evr ? {evd, evk} : {rv[7:0], rk}; qw <= qw + 10'd1; end
            if (qw != qr && !tb_busy && !tb_send) begin tb_data <= half ? qo[15:8] : qo[7:0]; tb_send <= 1; half <= !half; if (half) qr <= qr + 10'd1; end
        end
    end
endmodule
`default_nettype wire
