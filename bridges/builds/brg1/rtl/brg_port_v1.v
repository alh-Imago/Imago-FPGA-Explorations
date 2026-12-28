// brg_port_v1.v (bridges, build brg1): Modbus in -> 32-bit word -> Modbus out, with the PC playing both outside lines over one byte link.
//   'D' bytes -> line buffer -> played at one byte per BT clocks -> wf_modbus_rx_v2 -> words (8 deep) -> wf_modbus_tx_v1 -> one byte per BT clocks -> PC
// Between the halves is only the 32-bit word (tap: mw, mwv): this is where the wirefab goes later.
//
// PC -> card:  'D' n, n bytes (1 to 64)  a burst on the incoming line, followed by a pause of 2 x GAP
//              'T' side channel entry    table entry; side 0 = IN half, 1 = OUT half; entry bit 0 in use, bit 1 function 4, bit 2 two-byte value
//              'S'  counters       'Z'  counters to 0 (the tables stay)       'V'  name
// card -> PC, always in pairs:  'o' byte = a byte on the outgoing line, 'e' byte = the last byte of a frame,
//              'X' why = a frame refused by the IN half (1 CRC, 2 format, 3 address, 4 cut short, 5 value over 24 bits, 6 not as the table says),
//              'N' {why, channel} = a word refused by the OUT half (1 channel not in use, 2 value does not fit two bytes),
//              '.' command = done, 'v' byte (8), 's' byte (22: eleven 16-bit counters, low byte first), '?' command = unknown
// n_lost counts what was lost inside (line buffer, word queue or report queue full). It must stay 0.
`default_nettype none
module brg_port_v1 #(parameter [15:0] GAP = 16'd16709, parameter [15:0] BT = 16'd4774) (
    input  wire clk, input wire rst,
    input  wire [7:0] rb_data, input wire rb_valid,
    output reg  [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output reg  [15:0] n_lost);
    reg zero = 0; wire crst = rst | zero;
    // tables, one per half
    reg [2:0] tin [0:15]; reg [2:0] tout [0:15]; integer i; initial for (i = 0; i < 16; i = i + 1) begin tin[i] = 0; tout[i] = 0; end
    // incoming line
    reg [8:0] lb [0:255]; reg [8:0] lw = 0, lr = 0; wire [8:0] lused = lw - lr; reg [16:0] lt = 0; reg [7:0] ib = 0; reg ibv = 0; reg lpush = 0; reg [8:0] ld = 0; reg [8:0] nb = 0;     // nb = bursts that are all in: a burst is played only then, because its bytes reach the card with pauses between them
    wire lfull = (lused == 9'd256);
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
    // IN half
    wire [3:0] ti, to; wire mwv; wire [31:0] mw; wire xb; wire [2:0] xw; wire [15:0] c_ok, c_crc, c_fmt, c_addr, c_trunc, c_sat, c_gap, c_tab;
    wf_modbus_rx_v2 #(.GAP(GAP)) rx (.clk(clk), .rst(crst), .b(ib), .bv(ibv), .t_id(ti), .t_entry(tin[ti]), .wv(mwv), .word(mw), .ev_bad(xb), .ev_why(xw),
        .n_ok(c_ok), .n_crc(c_crc), .n_fmt(c_fmt), .n_addr(c_addr), .n_trunc(c_trunc), .n_sat(c_sat), .n_gap(c_gap), .n_tab(c_tab));
    // the word between the halves
    reg [31:0] wq [0:7]; reg [3:0] ww = 0, wrp = 0; wire wfull = ((ww - wrp) == 4'd8); wire trdy;
    always @(posedge clk) if (rst) begin ww <= 0; wrp <= 0; end else begin
        if (mwv && !wfull) begin wq[ww[2:0]] <= mw; ww <= ww + 4'd1; end
        if (trdy && ww != wrp) wrp <= wrp + 4'd1;
    end
    // OUT half
    wire [7:0] ob; wire obv, olast; wire obr; wire nn; wire [1:0] nw; wire [3:0] nid; wire [15:0] d_ok, d_none, d_fit;
    wf_modbus_tx_v1 #(.GAP(GAP + BT)) tx (.clk(clk), .rst(crst), .word(wq[wrp[2:0]]), .wv(ww != wrp), .wr(trdy), .t_id(to), .t_entry(tout[to]), .b(ob), .bv(obv), .blast(olast), .br(obr),
        .ev_no(nn), .ev_why(nw), .ev_id(nid), .n_ok(d_ok), .n_none(d_none), .n_fit(d_fit));
    // commands
    localparam CMD = 0, DN = 1, DB = 2, T1 = 3, T2 = 4, T3 = 5, REP = 6;
    reg [2:0] st = CMD; reg [6:0] n = 0; reg side = 0; reg [3:0] ch = 0; reg [7:0] rk = 0; reg [175:0] rv = 0; reg [4:0] rn = 0; wire rtake;
    always @(posedge clk) begin
        lpush <= 0; zero <= 0;
        if (rst) st <= CMD;
        else case (st)
            CMD: if (rb_valid) begin
                rv <= {168'd0, rb_data}; rn <= 5'd1; rk <= "."; st <= REP;
                case (rb_data)
                    "D": st <= DN;
                    "T": st <= T1;
                    "Z": zero <= 1;
                    "V": begin rk <= "v"; rn <= 5'd8; rv <= " 1EGDIRB"; end      // sent low byte first
                    "S": begin rk <= "s"; rn <= 5'd22; rv <= {n_lost, d_fit, d_none, d_ok, c_tab, c_sat, c_trunc, c_addr, c_fmt, c_crc, c_ok}; end
                    default: rk <= "?";
                endcase
            end
            DN: if (rb_valid) begin n <= rb_data[6:0]; st <= (rb_data[6:0] == 0) ? CMD : DB; end
            DB: if (rb_valid) begin ld <= {n == 7'd1, rb_data}; lpush <= 1; n <= n - 7'd1; if (n == 7'd1) st <= CMD; end
            T1: if (rb_valid) begin side <= rb_data[0]; st <= T2; end
            T2: if (rb_valid) begin ch <= rb_data[3:0]; st <= T3; end
            T3: if (rb_valid) begin if (side) tout[ch] <= rb_data[2:0]; else tin[ch] <= rb_data[2:0]; rv <= "T"; rn <= 5'd1; rk <= "."; st <= REP; end
            REP: if (rtake) begin rv <= rv >> 8; rn <= rn - 5'd1; if (rn == 5'd1) st <= CMD; end
            default: st <= CMD;
        endcase
    end
    // reports to the PC: one queue of pairs. The two kinds that come as a pulse wait in a register each
    reg xp = 0, np = 0; reg [2:0] xv = 0; reg [5:0] nv = 0; reg [15:0] rq [0:255]; reg [8:0] qw = 0, qr = 0; wire room = ((qw - qr) != 9'd256); reg [15:0] ot = 0;
    wire t_x = room && xp, t_n = room && !xp && np; assign rtake = room && !xp && !np && (st == REP); assign obr = room && !xp && !np && (st != REP) && obv && (ot == 0);
    reg half = 0; wire [15:0] qo = rq[qr[7:0]];
    always @(posedge clk) begin
        tb_send <= 0; if (ot != 0) ot <= ot - 16'd1;
        if (rst) begin xp <= 0; np <= 0; qw <= 0; qr <= 0; half <= 0; n_lost <= 0; end
        else begin
            if (t_x) xp <= 0; if (xb) begin xp <= 1; xv <= xw; end
            if (t_n) np <= 0; if (nn) begin np <= 1; nv <= {nw, nid}; end
            if (zero) n_lost <= 0; else if ((xb && xp && !t_x) || (nn && np && !t_n) || (lpush && lfull) || (mwv && wfull)) n_lost <= n_lost + 16'd1;
            if (t_x | t_n | rtake | obr) begin
                rq[qw[7:0]] <= t_x ? {5'd0, xv, 8'h58} : t_n ? {2'd0, nv, 8'h4E} : rtake ? {rv[7:0], rk} : {ob, olast ? 8'h65 : 8'h6F}; qw <= qw + 9'd1;
                if (obr) ot <= BT - 16'd1;
            end
            if (qw != qr && !tb_busy && !tb_send) begin tb_data <= half ? qo[15:8] : qo[7:0]; tb_send <= 1; half <= !half; if (half) qr <= qr + 9'd1; end
        end
    end
endmodule
`default_nettype wire
