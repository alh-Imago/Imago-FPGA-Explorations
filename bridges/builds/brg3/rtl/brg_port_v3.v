// brg_port_v3.v (bridges, build brg3): one Modbus line in, two CAN buses out, with the buffer brg_obuf_v1 between. From brg_port_v2.v (build brg2).
//   'D' bytes -> played at one byte per BT clocks -> wf_modbus_rx_v2 -> word -> brg_obuf_v1 -> two wf_can_tx_v1 -> PC
//
// PC -> card (numbers low byte first):
//   'D' n, n bytes (1 to 64)       a burst on the incoming line, followed by a pause of 2 x GAP
//   'T' channel entry              table of the IN half: bit 0 in use, bit 1 function 4, bit 2 two-byte value
//   'R' {channel, entry} out(2)    out list: bit 12 use, bit 11 bus, bits 10:0 identifier
//   'M' channels(2)                a bit for each channel: 1 = only the newest reading matters
//   'L' n                          slots in use, 1 to 8 (8 at the start)
//   'O' ticks(2)                   how long a reading may wait, in units of 256 clocks (39,000 = 0.2 s at the start)
//   'P' clocks(2)                  pace of the CAN buses, clocks for each byte of a frame (1,000 at the start, about 500 kbit/s)
//   'H' buses                      bit 0, 1: this bus is stopped
//   'S' counters    'Z' counters and sequence numbers to 0    'V' name
// card -> PC, always in pairs:  'a' 'b' byte = a byte on bus 0, 1;  'A' 'B' byte = the last byte of a frame
//   'X' why = a frame refused by the IN half (1 CRC, 2 format, 3 address, 4 cut short, 5 value over 24 bits, 6 not as the table says)
//   'W' 'G' {marks, channel}, 'F' 'Q' channel = from the buffer, see brg_obuf_v1.v
//   '.' command = done, 'v' byte (8), 's' byte (30: fifteen 16-bit counters), '?' command = unknown
// n_lost counts what was lost inside without a report. It must stay 0.
`default_nettype none
module brg_port_v3 #(parameter [15:0] GAP = 16'd16709, parameter [15:0] BT = 16'd4774, parameter [15:0] PACE = 16'd1000, parameter [15:0] WAIT = 16'd39000, parameter integer NS = 8) (
    input  wire clk, input wire rst,
    input  wire [7:0] rb_data, input wire rb_valid,
    output reg  [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output reg  [15:0] n_lost);
    reg zero = 0; wire crst = rst | zero; reg [2:0] tin [0:15]; integer i; initial for (i = 0; i < 16; i = i + 1) tin[i] = 0;
    // incoming line. A burst is played only when it is all in, because its bytes reach the card with pauses between them (nb = bursts that are;
    // a full buffer is played too: the end of the burst may be among the bytes that were lost)
    reg [8:0] lb [0:255]; reg [8:0] lw = 0, lr = 0, nb = 0; reg [16:0] lt = 0; reg [7:0] ib = 0; reg ibv = 0; reg lpush = 0; reg [8:0] ld = 0; wire lfull = ((lw - lr) == 9'd256);
    always @(posedge clk) begin
        ibv <= 0;
        if (rst) begin lw <= 0; lr <= 0; lt <= 0; nb <= 0; end
        else begin
            nb <= nb + (lpush && !lfull && ld[8]) - (lt == 0 && nb != 0 && lb[lr[7:0]][8]);
            if (lpush && !lfull) begin lb[lw[7:0]] <= ld; lw <= lw + 9'd1; end
            if (lt != 0) lt <= lt - 17'd1;
            else if (nb != 0 || lfull) begin ib <= lb[lr[7:0]][7:0]; ibv <= 1; lr <= lr + 9'd1; lt <= lb[lr[7:0]][8] ? {GAP, 1'b0} : {1'b0, BT - 16'd1}; end
        end
    end
    // IN half, buffer, OUT halves
    wire [3:0] ti; wire mwv, brdy; wire [31:0] mw; wire xb; wire [2:0] xw; wire [15:0] c_ok, c_crc, c_fmt, c_addr, c_trunc, c_sat, c_gap, c_tab;
    wf_modbus_rx_v2 #(.GAP(GAP)) rx (.clk(clk), .rst(crst), .b(ib), .bv(ibv), .t_id(ti), .t_entry(tin[ti]), .wv(mwv), .word(mw), .ev_bad(xb), .ev_why(xw),
        .n_ok(c_ok), .n_crc(c_crc), .n_fmt(c_fmt), .n_addr(c_addr), .n_trunc(c_trunc), .n_sat(c_sat), .n_gap(c_gap), .n_tab(c_tab));
    reg r_we = 0; reg [5:0] r_a = 0; reg [12:0] r_d = 0; reg [15:0] newest = 0, tmax = WAIT, pace = PACE; reg [3:0] limit = NS; reg [1:0] hold = 0;
    wire [23:0] ov; wire [10:0] oi; wire [15:0] os; wire [1:0] ovv, ord; wire ev, evr; wire [7:0] evk, evd; wire [15:0] d_new, d_gave, d_full, d_none; wire [3:0] peak; wire bempty;
    brg_obuf_v1 #(.NS(NS)) buf_ (.clk(clk), .rst(rst), .zero(zero), .l_we(r_we), .l_a(r_a), .l_d(r_d), .newest(newest), .limit(limit), .tmax(tmax), .word(mw), .wv(mwv), .wr(brdy),
        .o_value(ov), .o_ident(oi), .o_seq(os), .o_v(ovv), .o_r(ord), .ev(ev), .ev_kind(evk), .ev_data(evd), .ev_r(evr), .n_new(d_new), .n_gave(d_gave), .n_full(d_full), .n_none(d_none), .peak(peak), .empty(bempty));
    wire [15:0] ob; wire [1:0] obv, ol, obr; wire [31:0] d_ok;
    genvar g; generate for (g = 0; g < 2; g = g + 1) begin : bus
        wf_can_tx_v1 tx (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[g]), .wr(ord[g]), .b(ob[8*g +: 8]), .bv(obv[g]), .blast(ol[g]), .br(obr[g]), .n_ok(d_ok[16*g +: 16]));
    end endgenerate
    reg [31:0] ok0 = 0; wire [31:0] sent = {d_ok[31:16] - ok0[31:16], d_ok[15:0] - ok0[15:0]}; always @(posedge clk) if (rst) ok0 <= 0; else if (zero) ok0 <= d_ok;      // 'Z' must not stop a frame on its way
    // commands: a letter, then a fixed number of bytes
    localparam CMD = 0, ARG = 1, DB = 2, DO = 3, REP = 4;
    reg [2:0] st = CMD; reg [7:0] c = 0; reg [23:0] a = 0; reg [1:0] an = 0, al = 0; reg [6:0] n = 0; reg [7:0] rk = 0; reg [239:0] rv = 0; reg [5:0] rn = 0; wire rtake;
    always @(posedge clk) begin
        lpush <= 0; zero <= 0; r_we <= 0;
        if (rst) st <= CMD;
        else case (st)
            CMD: if (rb_valid) begin
                c <= rb_data; an <= 0; st <= ARG; al <= 0;
                case (rb_data) "D", "L", "H": al <= 2'd1; "T", "M", "O", "P": al <= 2'd2; "R": al <= 2'd3; default: st <= DO; endcase
            end
            ARG: if (rb_valid) begin a[8*an +: 8] <= rb_data; an <= an + 2'd1; if (an + 2'd1 == al) st <= DO; end
            DO: begin
                rv <= {232'd0, c}; rn <= 6'd1; rk <= "."; st <= REP;
                case (c)
                    "D": begin n <= a[6:0]; st <= (a[6:0] == 0) ? CMD : DB; end
                    "T": tin[a[3:0]] <= a[10:8];
                    "R": begin r_a <= a[5:0]; r_d <= a[20:8]; r_we <= 1; end
                    "M": newest <= a[15:0];
                    "L": limit <= (a[3:0] == 0 || a[3:0] > NS) ? NS : a[3:0];
                    "O": tmax <= a[15:0];
                    "P": pace <= a[15:0];
                    "H": hold <= a[1:0];
                    "Z": zero <= 1;
                    "V": begin rk <= "v"; rn <= 6'd8; rv <= " 3EGDIRB"; end
                    "S": begin rk <= "s"; rn <= 6'd30; rv <= {n_lost, 12'd0, peak, d_none, d_full, d_gave, d_new, sent, c_tab, c_sat, c_trunc, c_addr, c_fmt, c_crc, c_ok}; end
                    default: rk <= "?";
                endcase
            end
            DB: if (rb_valid) begin ld <= {n == 7'd1, rb_data}; lpush <= 1; n <= n - 7'd1; if (n == 7'd1) st <= CMD; end
            REP: if (rtake) begin rv <= rv >> 8; rn <= rn - 6'd1; if (rn == 6'd1) st <= CMD; end
            default: st <= CMD;
        endcase
    end
    // reports to the PC: one queue of pairs; first refused frames, then the buffer, then answers, then the two buses in turn
    reg xp = 0; reg [2:0] xv = 0; reg [15:0] rq [0:511]; reg [9:0] qw = 0, qr = 0; wire room = ((qw - qr) != 10'd512);
    reg [15:0] ot [0:1]; reg turn = 0; wire [1:0] can = {obv[1] && ot[1] == 0 && !hold[1], obv[0] && ot[0] == 0 && !hold[0]}; wire pick = can[turn] ? turn : !turn;
    wire t_x = room && xp; assign evr = room && !xp && ev; assign rtake = room && !xp && !ev && st == REP; wire oline = room && !xp && !ev && st != REP && can != 0; assign obr = oline ? (pick ? 2'b10 : 2'b01) : 2'b00;
    reg half = 0; wire [15:0] qo = rq[qr[8:0]]; integer j;
    always @(posedge clk) begin
        tb_send <= 0; for (j = 0; j < 2; j = j + 1) if (obr[j]) ot[j] <= pace - 16'd1; else if (ot[j] != 0) ot[j] <= ot[j] - 16'd1;
        if (rst) begin xp <= 0; qw <= 0; qr <= 0; half <= 0; n_lost <= 0; turn <= 0; for (j = 0; j < 2; j = j + 1) ot[j] <= 0; end
        else begin
            if (t_x) xp <= 0; if (xb) begin xp <= 1; xv <= xw; end
            if (zero) n_lost <= 0; else if ((xb && xp && !t_x) || (lpush && lfull) || (mwv && !brdy)) n_lost <= n_lost + 16'd1;
            if (t_x || evr || rtake || oline) begin rq[qw[8:0]] <= t_x ? {5'd0, xv, 8'h58} : evr ? {evd, evk} : rtake ? {rv[7:0], rk} : {ob[8*pick +: 8], (ol[pick] ? 8'h41 : 8'h61) + {7'd0, pick}}; qw <= qw + 10'd1; end
            if (oline) turn <= !pick;
            if (qw != qr && !tb_busy && !tb_send) begin tb_data <= half ? qo[15:8] : qo[7:0]; tb_send <= 1; half <= !half; if (half) qr <= qr + 10'd1; end
        end
    end
endmodule
`default_nettype wire
