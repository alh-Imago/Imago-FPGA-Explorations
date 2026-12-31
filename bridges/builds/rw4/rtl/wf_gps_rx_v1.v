// wf_gps_rx_v1.v (bridges, build rw3): the IN half for a real GPS receiver: standard NMEA sentences, bytes in (b, bv; at least 64 clocks apart), 32-bit words out {channel, 3'b011 (NMEA), 1'b0, value[23:0]}.
//   Read: xxGGA and xxRMC of any two-letter talker (GP, GN, GL ...). All other sentences are checked and passed by. One good sentence can give several words; none is given before its check sum is right.
//   channel  from  value (two's complement)
//     4      GGA   quality * 100 + satellites used; always, also without a fix (quality 0)          5   GGA   time of day UTC, 0.1 s, when known
//     0, 1   GGA   latitude, longitude, 1e-5 degree, north and east positive, rounded; only with a fix        3   GGA   height over sea level, 0.1 m; only with a fix      7   GGA   HDOP, 0.01; only with a fix
//     2      RMC   speed, 0.001 knot; only with status A                                            6   RMC   date, ddmmyy; only with status A
//   A sentence's words come in the order 4 5 0 1 3 7, or 2 6. (wv, word) stay until wr.
//   Refused, no words: 1 check sum, 2 format, 4 cut short (silence for GAP clocks, or a new $), 5 a value that does not fit 24 bits (longitude beyond 83.88607 degrees).
//   Bytes outside a sentence are reported once (2) up to the next $; those before the first $ are not reported (the receiver may be in the middle of a sentence when we start).
`default_nettype none
module wf_gps_rx_v1 #(parameter [23:0] GAP = 24'd1350000) (input wire clk, input wire rst, input wire [7:0] b, input wire bv, output reg wv, output reg [31:0] word, input wire wr,
    output reg ev_ok, output reg ev_bad, output reg [2:0] ev_why, output reg [15:0] n_ok, output reg [15:0] n_bad, output reg [15:0] n_drop);
    localparam HUNT = 0, IDLE = 1, BODY = 2, H1 = 3, H0 = 4, JUDGE = 5, DIV = 6, GIVE = 7;
    localparam OTHER = 0, GGA = 1, RMC = 2;  localparam IGN = 0, NUM = 1, TIM = 2, LAT = 3, LON = 4, CHR = 5;
    reg [2:0] st = HUNT; reg said = 1; reg [23:0] quiet = 0; reg [7:0] cs = 0; reg [3:0] rxh = 0; reg [1:0] kind = 0; reg [4:0] fld = 0; reg [23:0] name = 0; reg [2:0] nl = 0;
    // the field that is coming in
    reg [31:0] acc = 0; reg [7:0] deg = 0; reg [3:0] nb = 0, nd = 0; reg dot = 0, neg = 0, any = 0, over = 0, ferr = 0; reg [7:0] ch = 0;
    reg [2:0] ty; reg [2:0] D; always @* begin ty = IGN; D = 0;
        if (kind == GGA) case (fld) 1: begin ty = TIM; D = 1; end 2: begin ty = LAT; D = 5; end 3: ty = CHR; 4: begin ty = LON; D = 5; end 5: ty = CHR; 6: ty = NUM; 7: ty = NUM; 8: begin ty = NUM; D = 2; end 9: begin ty = NUM; D = 1; end default: ; endcase
        else if (kind == RMC) case (fld) 2: ty = CHR; 7: begin ty = NUM; D = 3; end 9: ty = NUM; default: ; endcase end
    wire dig = (b >= "0" && b <= "9"), hexl = (b >= "A" && b <= "F"); wire [3:0] hx = dig ? b[3:0] : b[3:0] + 4'd9; wire [31:0] m10 = acc * 32'd10 + {28'd0, b[3:0]}, m6 = acc * 32'd6 + {28'd0, b[3:0]};
    wire isdeg = !dot && ((ty == LAT && nb < 2) || (ty == LON && nb < 3)); wire six = (ty == TIM) && !dot && (nb == 2 || nb == 4);
    // what the sentence has said so far: one register a field
    reg [23:0] tim, hd, ht, spd, dat, latm, lonm; reg [7:0] latd, lond; reg [3:0] q; reg [7:0] sats; reg south, west, act; reg h_t, h_la, h_lo, h_q, h_hd, h_ht, h_sp, h_da, h_ns, h_ew;
    // end of a field: make up the missing decimals, then store
    reg fin = 0; reg [2:0] pad = 0; reg [1:0] fk = 0; reg [4:0] ff = 0; reg fany = 0, fneg = 0; reg [7:0] fdeg = 0, fch = 0; reg [31:0] fa = 0;
    // position: degrees * 100000 + (minutes * 100000 + 30) / 60, one bit a clock
    reg second = 0; reg [4:0] dk = 0; reg [6:0] rem = 0; reg [23:0] num = 0, quo = 0; wire [7:0] r2 = {rem, num[23]}; wire ge = (r2 >= 8'd60); wire [23:0] quo_n = {quo[22:0], ge}; wire [31:0] pos = (second ? lond : latd) * 32'd100000 + {8'd0, quo_n};
    // out
    reg [23:0] v [0:7]; reg [7:0] todo = 0; reg [7:0] nx; reg [23:0] la = 0, lo = 0; wire [2:0] c = todo[4] ? 3'd4 : todo[5] ? 3'd5 : todo[0] ? 3'd0 : todo[1] ? 3'd1 : todo[3] ? 3'd3 : todo[7] ? 3'd7 : todo[2] ? 3'd2 : 3'd6;
    wire fix = (q != 0); initial begin wv = 0; ev_ok = 0; ev_bad = 0; n_ok = 0; n_bad = 0; n_drop = 0; end
    task bad(input [2:0] why); begin ev_bad <= 1; ev_why <= why; n_bad <= n_bad + 1'b1; end endtask
    task open_field; begin acc <= 0; deg <= 0; nb <= 0; nd <= 0; dot <= 0; neg <= 0; any <= 0; end endtask
    task good; begin ev_ok <= 1; n_ok <= n_ok + 1'b1; st <= IDLE; end endtask
    always @(posedge clk) begin ev_ok <= 0; ev_bad <= 0;
        if (rst) begin st <= HUNT; said <= 1; quiet <= 0; fin <= 0; todo <= 0; wv <= 0; n_ok <= 0; n_bad <= 0; n_drop <= 0; end
        else begin
            if (wv && wr) wv <= 0; else if (!wv && todo != 0) begin wv <= 1; word <= {1'b0, c, 4'b0110, v[c]}; todo[c] <= 0; end
            if (fin) begin
                if (pad != 0) begin fa <= fa * 32'd10; pad <= pad - 1'b1; end
                else begin fin <= 0;
                    if (fany) begin if (fa > 32'd8388607) over <= 1;
                        if (fk == GGA) case (ff) 1: begin tim <= fa[23:0]; h_t <= 1; end 2: begin latd <= fdeg; latm <= fa[23:0]; h_la <= 1; if (fa >= 6000000 || fdeg > 90 || (fdeg == 90 && fa != 0)) ferr <= 1; end 3: begin south <= (fch == "S"); h_ns <= 1; if (fch != "S" && fch != "N") ferr <= 1; end
                            4: begin lond <= fdeg; lonm <= fa[23:0]; h_lo <= 1; if (fa >= 6000000 || fdeg > 180 || (fdeg == 180 && fa != 0)) ferr <= 1; end 5: begin west <= (fch == "W"); h_ew <= 1; if (fch != "W" && fch != "E") ferr <= 1; end
                            6: begin q <= fa[3:0]; h_q <= 1; if (fa > 9) ferr <= 1; end 7: begin sats <= fa[7:0]; if (fa > 99) ferr <= 1; end 8: begin hd <= fa[23:0]; h_hd <= 1; end 9: begin ht <= fneg ? -fa[23:0] : fa[23:0]; h_ht <= 1; end default: ; endcase
                        else if (fk == RMC) case (ff) 2: begin act <= (fch == "A"); if (fch != "A" && fch != "V") ferr <= 1; end 7: begin spd <= fa[23:0]; h_sp <= 1; end 9: begin dat <= fa[23:0]; h_da <= 1; end default: ; endcase
                    end end
            end
            if (bv) quiet <= 0; else if (quiet != GAP) quiet <= quiet + 1'b1;
            if (!bv && quiet == GAP - 1'b1 && (st == BODY || st == H1 || st == H0)) begin bad(3'd4); st <= IDLE; end
            case (st)
              JUDGE: if (!fin) begin                                                                    // the check sum was right
                  if (kind == OTHER) good;
                  else if (ferr || fld < 9 || (kind == GGA && (!h_q || (fix && !(h_la && h_lo && h_ns && h_ew))))) begin bad(3'd2); st <= IDLE; end
                  else if (over) begin bad(3'd5); st <= IDLE; end
                  else if (kind == GGA && fix) begin st <= DIV; second <= 0; dk <= 0; rem <= 0; quo <= 0; num <= latm + 24'd30; end
                  else st <= GIVE; end
              DIV: begin rem <= ge ? r2 - 8'd60 : r2[6:0]; num <= {num[22:0], 1'b0}; quo <= quo_n; dk <= dk + 1'b1;
                  if (dk == 5'd23) begin dk <= 0; rem <= 0; quo <= 0; second <= 1; num <= lonm + 24'd30;
                      if (pos > 32'd8388607 && !(pos == 32'd8388608)) begin bad(3'd5); st <= IDLE; end
                      else if (!second) la <= south ? -pos[23:0] : pos[23:0]; else begin if (pos > 32'd8388607) begin bad(3'd5); st <= IDLE; end else begin lo <= west ? -pos[23:0] : pos[23:0]; st <= GIVE; end end end end
              GIVE: begin good;
                  if (todo != 0 || wv) n_drop <= n_drop + 1'b1;                                         // nobody took the words before: these are not given
                  else if (kind == GGA) begin v[4] <= q * 24'd100 + {16'd0, sats}; v[5] <= tim; v[0] <= la; v[1] <= lo; v[3] <= ht; v[7] <= hd; todo <= {fix && h_hd, 1'b0, h_t, 1'b1, fix && h_ht, 1'b0, fix, fix}; end
                  else begin v[2] <= spd; v[6] <= dat; todo <= {1'b0, act && h_da, 3'd0, act && h_sp, 2'd0}; end end
              default: ;
            endcase
            if (bv) begin
                if (b == "$") begin
                    if (st == BODY || st == H1 || st == H0) bad(3'd4);
                    st <= BODY; cs <= 0; fld <= 0; kind <= OTHER; name <= 0; nl <= 0; ferr <= 0; over <= 0; said <= 0; open_field; {h_t, h_la, h_lo, h_q, h_hd, h_ht, h_sp, h_da, h_ns, h_ew} <= 0; act <= 0; q <= 0; sats <= 0;
                end else case (st)
                  HUNT: ;
                  BODY: if (b < 8'h20 || b > 8'h7E) begin bad(3'd2); st <= HUNT; end
                    else begin
                      if (b != "*") cs <= cs ^ b;
                      if (b == "," || b == "*") begin
                          if (fld == 0) kind <= (nl != 5) ? OTHER : (name == "GGA") ? GGA : (name == "RMC") ? RMC : OTHER;
                          else if (ty != IGN) begin fin <= 1; fk <= kind; ff <= fld; fany <= any; fneg <= neg; fdeg <= deg; fch <= ch; fa <= (ty == CHR) ? 32'd0 : acc; pad <= (any && ty != CHR && nd < {1'b0, D}) ? D - nd[2:0] : 3'd0;
                              if (any && ((ty == TIM && nb != 6) || (ty == LAT && nb != 4) || (ty == LON && nb != 5) || (ty == NUM && nb == 0) || (ty == CHR && nb != 1))) ferr <= 1; end
                          open_field; if (fld != 5'd31) fld <= fld + 1'b1; if (b == "*") st <= H1;
                      end else if (fld == 0) begin name <= {name[15:0], b}; if (nl != 7) nl <= nl + 1'b1; end
                      else if (ty == CHR) begin any <= 1; ch <= b; if (nb != 15) nb <= nb + 1'b1; end
                      else if (ty != IGN) begin any <= 1;
                          if (dig) begin
                              if (dot) begin if (nd < {1'b0, D}) begin acc <= m10; nd <= nd + 1'b1; end end
                              else begin if (nb != 15) nb <= nb + 1'b1; if (isdeg) deg <= deg * 8'd10 + {4'd0, b[3:0]}; else acc <= six ? m6 : m10; if (nb >= 9) over <= 1; end
                          end else if (b == "." && !dot) dot <= 1; else if (b == "-" && !any && kind == GGA && fld == 9) neg <= 1; else ferr <= 1; end
                    end
                  H1, H0: if (!dig && !hexl) begin bad(3'd2); st <= HUNT; end
                      else if (st == H1) begin rxh <= hx; st <= H0; end
                      else if ({rxh, hx} == cs) st <= JUDGE; else begin bad(3'd1); st <= IDLE; end
                  IDLE: if (b != 8'd13 && b != 8'd10 && !said) begin bad(3'd2); said <= 1; end
                  default: ;                                                                            // JUDGE, DIV, GIVE are over long before the next byte
                endcase
            end
        end
    end
endmodule
`default_nettype wire
