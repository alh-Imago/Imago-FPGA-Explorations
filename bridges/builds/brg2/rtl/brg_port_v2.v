// brg_port_v2.v (bridges, build brg2): one Modbus line in, three lines out: 0 = Modbus, 1 = NMEA, 2 = NMEA. From brg_port_v1.v (build brg1), with the copying stage brg_fan_v1 between the halves.
//   'D' bytes -> played at one byte per BT clocks -> wf_modbus_rx_v2 -> word -> brg_fan_v1 -> three OUT halves -> PC
//
// PC -> card:  'D' n, n bytes (1 to 64)   a burst on the incoming line, followed by a pause of 2 x GAP
//              'T' side channel entry     table entry; side 0 = IN half, 1 to 3 = OUT half of line 0 to 2; entry bit 0 in use, bit 1 function 4, bit 2 two-byte value (Modbus only)
//              'R' {channel, entry number} route    route: bit 7 use, bits 5:4 line, bits 3:0 channel number there
//              'S'  counters       'Z'  counters to 0 (tables and routes stay)       'V'  name
// card -> PC, always in pairs:  'a' 'b' 'c' byte = a byte on line 0, 1, 2;  'A' 'B' 'C' byte = the last byte of a frame there
//              'X' why = a frame refused by the IN half (1 CRC, 2 format, 3 address, 4 cut short, 5 value over 24 bits, 6 not as the table says)
//              'N' 'O' 'P' {why, channel} = a word refused by the OUT half of line 0, 1, 2 (1 channel not in use, 2 value does not fit)
//              'Q' channel = a word whose channel has no route
//              '.' command = done, 'v' byte (8), 's' byte (36: eighteen 16-bit counters, low byte first), '?' command = unknown
// n_lost counts what was lost inside (a full line buffer, copy queue or report). It must stay 0.
`default_nettype none
module brg_port_v2 #(parameter [15:0] GAP = 16'd16709, parameter [15:0] BT = 16'd4774, parameter [15:0] BTN = 16'd4340) (
    input  wire clk, input wire rst,
    input  wire [7:0] rb_data, input wire rb_valid,
    output reg  [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output reg  [15:0] n_lost);
    reg zero = 0; wire crst = rst | zero;
    reg [2:0] tin [0:15]; reg [2:0] t0 [0:15]; reg [2:0] t1 [0:15]; reg [2:0] t2 [0:15]; integer i; initial for (i = 0; i < 16; i = i + 1) begin tin[i] = 0; t0[i] = 0; t1[i] = 0; t2[i] = 0; end
    // incoming line. A burst is played only when it is all in, because its bytes reach the card with pauses between them (nb = bursts that are)
    reg [8:0] lb [0:255]; reg [8:0] lw = 0, lr = 0, nb = 0; reg [16:0] lt = 0; reg [7:0] ib = 0; reg ibv = 0; reg lpush = 0; reg [8:0] ld = 0; wire lfull = ((lw - lr) == 9'd256);
    always @(posedge clk) begin
        ibv <= 0;
        if (rst) begin lw <= 0; lr <= 0; lt <= 0; nb <= 0; end
        else begin
            nb <= nb + (lpush && !lfull && ld[8]) - (lt == 0 && nb != 0 && lb[lr[7:0]][8]);
            if (lpush && !lfull) begin lb[lw[7:0]] <= ld; lw <= lw + 9'd1; end
            if (lt != 0) lt <= lt - 17'd1;
            else if (nb != 0) begin ib <= lb[lr[7:0]][7:0]; ibv <= 1; lr <= lr + 9'd1; lt <= lb[lr[7:0]][8] ? {GAP, 1'b0} : {1'b0, BT - 16'd1}; end
        end
    end
    // IN half, copying stage, OUT halves
    wire [3:0] ti; wire mwv, fr_; wire [31:0] mw; wire xb; wire [2:0] xw; wire [15:0] c_ok, c_crc, c_fmt, c_addr, c_trunc, c_sat, c_gap, c_tab;
    wf_modbus_rx_v2 #(.GAP(GAP)) rx (.clk(clk), .rst(crst), .b(ib), .bv(ibv), .t_id(ti), .t_entry(tin[ti]), .wv(mwv), .word(mw), .ev_bad(xb), .ev_why(xw),
        .n_ok(c_ok), .n_crc(c_crc), .n_fmt(c_fmt), .n_addr(c_addr), .n_trunc(c_trunc), .n_sat(c_sat), .n_gap(c_gap), .n_tab(c_tab));
    reg r_we = 0; reg [5:0] r_a = 0; reg [6:0] r_d = 0; wire [95:0] q; wire [2:0] qv, qr; wire f_none, f_lost; wire [3:0] f_ch;
    brg_fan_v1 #(.NP(3)) fan (.clk(clk), .rst(rst), .rt_we(r_we), .rt_a(r_a), .rt_d(r_d), .word(mw), .wv(mwv), .wr(fr_), .q(q), .qv(qv), .qr(qr), .ev_none(f_none), .ev_ch(f_ch), .ev_lost(f_lost));
    wire [3:0] o0, o1, o2; wire [23:0] ob; wire [2:0] obv, ol, obr, nn; wire [5:0] nw; wire [11:0] nid; wire [47:0] d_ok, d_none, d_fit;
    wf_modbus_tx_v1 #(.GAP(GAP + BT)) tx0 (.clk(clk), .rst(crst), .word(q[31:0]), .wv(qv[0]), .wr(qr[0]), .t_id(o0), .t_entry(t0[o0]), .b(ob[7:0]), .bv(obv[0]), .blast(ol[0]), .br(obr[0]),
        .ev_no(nn[0]), .ev_why(nw[1:0]), .ev_id(nid[3:0]), .n_ok(d_ok[15:0]), .n_none(d_none[15:0]), .n_fit(d_fit[15:0]));
    wf_nmea_tx_v1 tx1 (.clk(clk), .rst(crst), .word(q[63:32]), .wv(qv[1]), .wr(qr[1]), .t_id(o1), .t_entry(t1[o1]), .b(ob[15:8]), .bv(obv[1]), .blast(ol[1]), .br(obr[1]),
        .ev_no(nn[1]), .ev_why(nw[3:2]), .ev_id(nid[7:4]), .n_ok(d_ok[31:16]), .n_none(d_none[31:16]), .n_fit(d_fit[31:16]));
    wf_nmea_tx_v1 tx2 (.clk(clk), .rst(crst), .word(q[95:64]), .wv(qv[2]), .wr(qr[2]), .t_id(o2), .t_entry(t2[o2]), .b(ob[23:16]), .bv(obv[2]), .blast(ol[2]), .br(obr[2]),
        .ev_no(nn[2]), .ev_why(nw[5:4]), .ev_id(nid[11:8]), .n_ok(d_ok[47:32]), .n_none(d_none[47:32]), .n_fit(d_fit[47:32]));
    reg [15:0] c_none = 0; always @(posedge clk) if (crst) c_none <= 0; else if (f_none) c_none <= c_none + 16'd1;
    // commands
    localparam CMD = 0, DN = 1, DB = 2, T1 = 3, T2 = 4, T3 = 5, REP = 6, R1 = 7, R2 = 8;
    reg [3:0] st = CMD; reg [6:0] n = 0; reg [1:0] side = 0; reg [3:0] ch = 0; reg [7:0] rk = 0; reg [287:0] rv = 0; reg [5:0] rn = 0; wire rtake;
    always @(posedge clk) begin
        lpush <= 0; zero <= 0; r_we <= 0;
        if (rst) st <= CMD;
        else case (st)
            CMD: if (rb_valid) begin
                rv <= {280'd0, rb_data}; rn <= 6'd1; rk <= "."; st <= REP;
                case (rb_data)
                    "D": st <= DN;
                    "T": st <= T1;
                    "R": st <= R1;
                    "Z": zero <= 1;
                    "V": begin rk <= "v"; rn <= 6'd8; rv <= " 2EGDIRB"; end      // sent low byte first
                    "S": begin rk <= "s"; rn <= 6'd36; rv <= {n_lost, c_none, d_fit[47:32], d_none[47:32], d_ok[47:32], d_fit[31:16], d_none[31:16], d_ok[31:16], d_fit[15:0], d_none[15:0], d_ok[15:0], c_tab, c_sat, c_trunc, c_addr, c_fmt, c_crc, c_ok}; end
                    default: rk <= "?";
                endcase
            end
            DN: if (rb_valid) begin n <= rb_data[6:0]; st <= (rb_data[6:0] == 0) ? CMD : DB; end
            DB: if (rb_valid) begin ld <= {n == 7'd1, rb_data}; lpush <= 1; n <= n - 7'd1; if (n == 7'd1) st <= CMD; end
            T1: if (rb_valid) begin side <= rb_data[1:0]; st <= T2; end
            T2: if (rb_valid) begin ch <= rb_data[3:0]; st <= T3; end
            T3: if (rb_valid) begin case (side) 0: tin[ch] <= rb_data[2:0]; 1: t0[ch] <= rb_data[2:0]; 2: t1[ch] <= rb_data[2:0]; default: t2[ch] <= rb_data[2:0]; endcase rv <= "T"; rn <= 6'd1; rk <= "."; st <= REP; end
            R1: if (rb_valid) begin r_a <= rb_data[5:0]; st <= R2; end
            R2: if (rb_valid) begin r_d <= {rb_data[7], rb_data[5:0]}; r_we <= 1; rv <= "R"; rn <= 6'd1; rk <= "."; st <= REP; end
            REP: if (rtake) begin rv <= rv >> 8; rn <= rn - 6'd1; if (rn == 6'd1) st <= CMD; end
            default: st <= CMD;
        endcase
    end
    // reports to the PC: one queue of pairs. What comes as a pulse waits in a register: 0 = X, 1 to 3 = N O P, 4 = Q
    reg [4:0] pp = 0; reg [15:0] pv [0:4]; wire [4:0] pin = {f_none, nn, xb}; reg [15:0] rq [0:255]; reg [8:0] qw = 0, qrp = 0; wire room = ((qw - qrp) != 9'd256);
    wire [4:0] pt = room ? (pp & (~pp + 5'd1)) : 5'd0;                                               // the first one waiting
    reg [15:0] ot [0:2]; reg [1:0] turn = 0; wire [2:0] can = {obv[2] && ot[2] == 0, obv[1] && ot[1] == 0, obv[0] && ot[0] == 0};
    wire [1:0] pick = can[turn] ? turn : can[(turn == 2) ? 0 : turn + 1] ? ((turn == 2) ? 2'd0 : turn + 2'd1) : ((turn == 0) ? 2'd2 : turn - 2'd1);
    assign rtake = room && pp == 0 && st == REP; wire oline = room && pp == 0 && st != REP && can != 0; assign obr = oline ? (3'd1 << pick) : 3'd0;
    wire [15:0] pnow = pt[0] ? pv[0] : pt[1] ? pv[1] : pt[2] ? pv[2] : pt[3] ? pv[3] : pv[4];
    reg half = 0; wire [15:0] qo = rq[qrp[7:0]]; integer j;
    always @(posedge clk) begin
        tb_send <= 0; for (j = 0; j < 3; j = j + 1) if (obr[j]) ot[j] <= ((j == 0) ? BT : BTN) - 16'd1; else if (ot[j] != 0) ot[j] <= ot[j] - 16'd1;
        if (rst) begin pp <= 0; qw <= 0; qrp <= 0; half <= 0; n_lost <= 0; turn <= 0; for (j = 0; j < 3; j = j + 1) ot[j] <= 0; end
        else begin
            pp <= (pp & ~pt) | pin;
            if (xb) pv[0] <= {5'd0, xw, 8'h58}; for (j = 0; j < 3; j = j + 1) if (nn[j]) pv[j + 1] <= {2'd0, nw[2*j +: 2], nid[4*j +: 4], 8'h4E + j[7:0]}; if (f_none) pv[4] <= {4'd0, f_ch, 8'h51};
            if (zero) n_lost <= 0; else if ((pin & pp & ~pt) != 0 || (lpush && lfull) || f_lost || (mwv && !fr_)) n_lost <= n_lost + 16'd1;
            if (pt != 0 || rtake || oline) begin rq[qw[7:0]] <= (pt != 0) ? pnow : rtake ? {rv[7:0], rk} : {ob[8*pick +: 8], (ol[pick] ? 8'h41 : 8'h61) + {6'd0, pick}}; qw <= qw + 9'd1; end
            if (oline) turn <= (pick == 2) ? 2'd0 : pick + 2'd1;
            if (qw != qrp && !tb_busy && !tb_send) begin tb_data <= half ? qo[15:8] : qo[7:0]; tb_send <= 1; half <= !half; if (half) qrp <= qrp + 9'd1; end
        end
    end
endmodule
`default_nettype wire
