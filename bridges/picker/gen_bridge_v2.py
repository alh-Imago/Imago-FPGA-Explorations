#!/usr/bin/env python3
"""gen_bridge_v2.py (bridges, picker): gen_bridge_v1.py, which now also takes protocol parts from the library (library_v1.py: known ones and the user's own), and slower lines with them. A small file with the user's choices -> a bridge made of proven blocks.
  python3 gen_bridge_v2.py specs/NAME.json            -> designs/NAME/ (Verilog, Vivado script, report)
  python3 gen_bridge_v2.py specs/NAME.json --check    -> only the checks
The generator writes the joining and the settings only; the blocks in blocks/ are used as they are. The choices: for each line a PROTOCOL (what the bytes mean) and a LINK (how they travel), see catalogue.json.
The settings of the spec are in the chip from power-up; they can be changed later over cfg_* without a new build."""
import hashlib, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import library_v1 as LIB
HERE = os.path.dirname(os.path.abspath(__file__)); CAT = json.load(open(os.path.join(HERE, "catalogue.json"))); CAT["core"]["player"] = [f.replace("brg_play_v1", "brg_play_v2") for f in CAT["core"]["player"]]
def part(name):
    """a protocol from the library in the form of a catalogue entry"""
    d = LIB.load(name); f = LIB.Frame(d); e = f.examples()
    if e: raise Wrong("protocol '%s' in the library is not ready: %s" % (name, e))
    st = LIB.state(name); pr = "library, version %s; simulated: %s; timing: %s; card: %s" % (LIB.version(d), st["simulated"], st["timing"], st["on the card"])
    return {"title": d.get("title", name), "links": f.links, "electrical": d.get("electrical", "not said"), "frame": f, "in": {"module": "in_frame_v1", "files": ["in_frame_v1.v"], "lut": 730, "proven": pr}, "out": {"module": "out_frame_v1", "files": ["out_frame_v1.v"], "lut": 250, "refuses": True, "proven": pr}, "limits": "; ".join(f.notes) or "none known"}
TABLE, MAP, LIST, NEWEST, SLOTS, WAIT, ANEW = range(7)
class Wrong(Exception): pass
def num(x): return int(x, 0) if isinstance(x, str) else int(x)
class Line:
    """one line in or out: its blocks, its pace"""
    def __init__(s, d, side, i, clock):
        w = "line %s '%s'" % (side, d.get("name", i)); s.name = d.get("name", "%s%d" % (side, i)); s.side = side; s.i = i; s.p = d.get("protocol"); s.l = d.get("link")
        if s.p not in CAT["protocols"] and s.p not in LIB.names(): raise Wrong("%s: there is no protocol '%s' (there are: %s)" % (w, s.p, ", ".join(list(CAT["protocols"]) + LIB.names())))
        try: P = CAT["protocols"].get(s.p) or part(s.p)
        except LIB.Wrong as e: raise Wrong("%s: %s" % (w, e))
        s.P = P; s.f = P.get("frame")
        if s.l not in P["links"]: raise Wrong("%s: %s does not travel over '%s'; it can use: %s" % (w, s.p, s.l, ", ".join(P["links"])))
        if side not in P: raise Wrong("%s: there is no %s block for %s" % (w, side.upper(), s.p))
        s.block = P[side]; s.uart = s.l == "uart"; s.d = d
        if s.uart:
            s.baud = num(d.get("baud", 115200)); s.cpb = round(clock / s.baud); err = abs(clock / s.cpb / s.baud - 1) if s.cpb else 1
            if s.cpb < 16 or err > 0.015: raise Wrong("%s: %d baud can not be made well enough from a clock of %d Hz" % (w, s.baud, clock))
            s.byte = 10 * s.cpb; s.gap = math.ceil(38.5 * s.cpb) if not s.f else math.ceil(max(s.f.silence, 1.5) * s.byte)
            if s.cpb > 43000 or s.gap > (1 << 24) - 1: raise Wrong("%s: %d baud with this silence is too slow at %d Hz" % (w, s.baud, clock))
            if not s.f and s.gap + s.byte > 65535: raise Wrong("%s: %d baud is too slow for today's blocks at %d Hz; the slowest is %d (their silence counters have 16 bits). Protocols from the library can go slower" % (w, s.baud, clock, math.ceil(clock * 48.5 / 65535)))
        else:
            s.rate = num(d.get("bits_per_second", 500000)); s.cpb = 0; s.byte = round(clock * 10 / s.rate); s.gap = 4 * s.byte
            if not 80 <= s.byte <= 16000: raise Wrong("%s: %d bits a second is outside what the test player can do" % (w, s.rate))
class Design:
    def __init__(s, spec, clock=None):
        s.spec = spec; s.name = spec["name"]; s.clock = clock or num(spec.get("clock", 50000000)); s.notes = []; ck = lambda c, m: (_ for _ in ()).throw(Wrong(m)) if not c else None
        ck(s.name.isidentifier(), "the name may have letters, digits and _ only"); s.ins = [Line(d, "in", i, s.clock) for i, d in enumerate(spec["in"])]; s.outs = [Line(d, "out", i, s.clock) for i, d in enumerate(spec["out"])]
        ck(1 <= len(s.ins) <= 4 and 1 <= len(s.outs) <= 4, "one to four lines in and one to four lines out"); names = [l.name for l in s.ins + s.outs]; ck(len(set(names)) == len(names), "two lines have the same name")
        s.slots = num(spec.get("slots", 8)); ck(1 <= s.slots <= 8, "1 to 8 slots"); s.wait = round(num(spec.get("wait_ms", 200)) * s.clock / 256000); ck(1 <= s.wait <= 65535, "the longest wait can be %d ms at this clock" % (65535 * 256000 // s.clock))
        s.table = [[0] * 16 for _ in range(4)]; s.map = [0] * 64; s.list = [0] * 64; s.newest = 0; s.units = []; chans = {}
        for l in s.ins:
            seen = set()
            for k, u in enumerate(l.d["units"]):
                w = "line in '%s', unit %d" % (l.name, k + 1); ck(k < 16, w + ": 16 units at most on a line"); ch = num(u["channel"]); ck(0 <= ch <= 15, w + ": channels are 0 to 15"); ck(ch not in chans, w + ": channel %d is used twice (also by %s)" % (ch, chans.get(ch))); chans[ch] = l.name
                if l.p == "modbus_rtu": a = num(u["address"]); ck(1 <= a <= 16, w + ": addresses 1 to 16"); n = a - 1; e = s.modbus(u, w); seen_key = n
                elif l.f: n = k; a = s.address(l, u, w); e = 1 << 11 | a; seen_key = a
                elif l.p == "nmea_psns": n = num(u["number"]); ck(0 <= n <= 15, w + ": numbers 0 to 15"); e = 0; seen_key = n
                else: i = num(u["identifier"]); ck(0 <= i <= 2047, w + ": identifiers 0 to 0x7FF"); n = k; e = 1 << 11 | i; seen_key = i
                ck(seen_key not in seen, w + ": there are two units with this address"); seen.add(seen_key); s.table[l.i][n] = e; s.map[l.i << 4 | n] = 16 | ch; s.units.append((l, n, ch)); s.newest |= bool(u.get("newest_only")) << ch
        used = {}
        for r in spec["routes"]:
            ch = num(r["channel"]); w = "route of channel %d to '%s'" % (ch, r["to"]); ck(ch in chans, w + ": no line in gives this channel"); o = [l for l in s.outs if l.name == r["to"]]; ck(o, w + ": there is no such line out"); o = o[0]
            if o.p == "modbus_rtu": a = num(r["address"]); ck(1 <= a <= 16, w + ": addresses 1 to 16"); e = s.modbus(r, w); ident = a - 1 | (e >> 1) << 4; key = a - 1
            elif o.f: ident = key = s.address(o, r, w)
            elif o.p == "nmea_psns": ident = key = num(r["number"]); ck(0 <= key <= 15, w + ": numbers 0 to 15")
            else: ident = key = num(r["identifier"]); ck(0 <= key <= 2047, w + ": identifiers 0 to 0x7FF")
            ck((o.i, key) not in used, w + ": the address is used by channel %s already" % used.get((o.i, key))); used[o.i, key] = ch; free = [k for k in range(4) if not s.list[4 * ch + k]]; ck(free, w + ": a channel can go to four places at most"); s.list[4 * ch + free[0]] = 1 << 13 | o.i << 11 | ident
        for ch in sorted(set(chans) - set(used.values())): s.notes.append("channel %d (from '%s') goes nowhere: its readings will be reported, not sent" % (ch, chans[ch]))
        s.settings = [(TABLE, i << 4 | n, s.table[i][n]) for i in range(4) for n in range(16) if s.table[i][n]] + [(MAP, a, v) for a, v in enumerate(s.map) if v] + [(LIST, a, v) for a, v in enumerate(s.list) if v] + [(NEWEST, 0, s.newest), (SLOTS, 0, s.slots), (WAIT, 0, s.wait)]
        s.mark = hashlib.sha256((json.dumps(spec, sort_keys=True) + json.dumps(s.parts(), sort_keys=True) + " v2").encode()).digest()[:8]; s.load()
    @staticmethod
    def address(l, u, w):
        a = num(u.get("address", 0)); top = 0 if not l.f.a else 2047 if l.f.text or l.f.ab == 2 else 255
        if not 0 <= a <= top: raise Wrong(w + (": %s has no address in its messages, so it can have one unit, address 0" % l.p if not top else ": addresses 0 to %d" % top))
        return a
    @staticmethod
    def modbus(u, w):
        f, b = num(u.get("function", 3)), num(u.get("bytes", 4))
        if f not in (3, 4) or b not in (2, 4): raise Wrong(w + ": function 3 or 4, 2 or 4 bytes")
        return 1 | (f == 4) << 1 | (b == 2) << 2
    def load(s):
        """can the lines out carry what the lines in can bring? Worst case: every line in busy without a pause, with the unit that asks most of the line out"""
        def t_in(l, n): return l.byte * (l.f.length(False) if l.f else (7 if s.table[l.i][n] & 4 else 9) if l.p == "modbus_rtu" else 12 if l.p == "nmea_psns" else 11)        # shortest frame
        def t_out(l, e): return l.byte * (l.f.length(True) + math.ceil(l.f.pause) if l.f else (7 if e & 32 else 9) + 4 if l.p == "modbus_rtu" else 22 if l.p == "nmea_psns" else 11)                      # longest frame; Modbus with its pause
        s.loads = []
        for o in s.outs:
            worst = sum(max([sum(t_out(o, e) for e in s.list[4 * ch:4 * ch + 4] if e >> 13 and (e >> 11 & 3) == o.i) / t_in(l, n) for x, n, ch in s.units if x is l] or [0]) for l in s.ins); s.loads.append(worst)
            if worst > 1: s.notes.append("line out '%s' can be asked for %.0f %% of what it can carry when all lines in run without a pause. Then readings are given up or refused (and reported), whatever the number of slots. With pauses, or 'newest_only', this need not matter" % (o.name, 100 * worst))
        for l in s.ins + s.outs:
            if not CAT["links"][l.l]["real"]: s.notes.append("line %s '%s': link '%s' is %s" % (l.side, l.name, l.l, CAT["links"][l.l]["limits"]))
        s.lut = sum(l.block["lut"] + CAT["links"][l.l]["lut"] for l in s.ins + s.outs) + 70 + 110 + 380 + 160 * s.slots
    def files(s, player=True):
        f = [];
        for l in s.ins + s.outs: f += l.block["files"] + CAT["links"][l.l][l.side + "_files"]
        f += CAT["core"]["files"] + (CAT["core"]["player"] if player else []); return sorted(set(f))
    def bridge(s):
        NI, NO = len(s.ins), len(s.outs); L = []; a = L.append
        a("// %s_bridge.v: made by gen_bridge_v2.py from the spec '%s'. Do not edit: change the spec and make it again." % (s.name, s.name))
        for l in s.ins: a("//   in  %d '%s': protocol %s, link %s%s" % (l.i, l.name, l.p, l.l, " %d baud" % l.baud if l.uart else ""))
        for l in s.outs: a("//   out %d '%s': protocol %s, link %s%s" % (l.i, l.name, l.p, l.l, " %d baud" % l.baud if l.uart else ""))
        a("// Serial lines use in_rx, out_tx, out_go (0 = the other side is not ready). Lines without a serial link use bytes: in_b, in_bv and out_b, out_bv, out_br.")
        a("// Settings: the ones of the spec are written at power-up; cfg_* changes them: kind 0 table of a line in {line, number}, 1 map {line, number} -> {use, channel}, 2 out list {channel, entry} -> {use, line, address}, 3 newest only, 4 slots, 5 longest wait (256 clocks), 6 sequence numbers to 0.")
        a("`default_nettype none"); a("module %s_bridge (input wire clk, input wire rst," % s.name)
        a("    input wire [%d:0] in_rx, input wire [%d:0] in_b, input wire [%d:0] in_bv, output wire [%d:0] out_tx, input wire [%d:0] out_go, output wire [%d:0] out_b, output wire [%d:0] out_bv, input wire [%d:0] out_br," % (NI-1, 8*NI-1, NI-1, NO-1, NO-1, 8*NO-1, NO-1, NO-1))
        a("    input wire cfg_we, input wire [2:0] cfg_k, input wire [5:0] cfg_a, input wire [15:0] cfg_d, output wire ev, output wire [7:0] ev_k, output wire [7:0] ev_d, input wire ev_r, output wire lost, output wire [3:0] used, output wire idle);")
        a("    // the settings of the spec, one a clock after reset"); a("    reg [7:0] bp = 0; wire boot = (bp != 8'd%d); reg [24:0] rom; always @(posedge clk) if (rst) bp <= 0; else if (boot) bp <= bp + 8'd1;" % len(s.settings))
        a("    always @* case (bp)"); L.extend("        8'd%d: rom = {3'd%d, 6'd%d, 16'h%04x};" % (i, k, ad, v) for i, (k, ad, v) in enumerate(s.settings)); a("        default: rom = 25'd0;"); a("    endcase")
        a("    reg we = 0; reg [2:0] k = 0; reg [5:0] ad = 0; reg [15:0] d = 0; always @(posedge clk) begin we <= !rst && (boot || cfg_we); {k, ad, d} <= boot ? rom : {cfg_k, cfg_a, cfg_d}; end")
        a("    reg [15:0] newest = 0, tmax = 16'hFFFF; reg [3:0] limit = 4'd%d; reg anew = 0; always @(posedge clk) begin anew <= we && k == 3'd6; if (we && k == 3'd3) newest <= d; if (we && k == 3'd4) limit <= (d == 0 || d > 16'd%d) ? 4'd%d : d[3:0]; if (we && k == 3'd5) tmax <= d; end" % ((s.slots,) * 3))
        a("    wire [%d:0] wv, xb, xj; wire [%d:0] word; wire [%d:0] xw; wire [%d:0] xn;" % (NI-1, 32*NI-1, 3*NI-1, 4*NI-1))
        for l in s.ins:
            i = l.i; a("    // line in %d '%s'" % (i, l.name))
            if l.uart: a("    wire [7:0] b%d; wire bv%d; board_uart_rx #(.CPB(%d)) link_in%d (.clk(clk), .rx(in_rx[%d]), .valid(bv%d), .data(b%d));" % (i, i, l.cpb, i, i, i, i))
            else: a("    wire [7:0] b%d = in_b[%d:%d]; wire bv%d = in_bv[%d];" % (i, 8*i+7, 8*i, i, i))
            a("    %s #(%s) prot_in%d (.clk(clk), .rst(rst), .cfg_we(we && k == 3'd0 && ad[5:4] == 2'd%d), .cfg_a(ad[3:0]), .cfg_d(d[11:0]), .b(b%d), .bv(bv%d), .wv(wv[%d]), .word(word[%d:%d]), .ev_bad(xb[%d]), .ev_why(xw[%d:%d]), .ev_jump(xj[%d]), .ev_jn(xn[%d:%d]));" % (l.block["module"], ".GAP(24'd%d), %s" % (l.gap, l.f.params()) if l.f else ".GAP(16'd%d)" % l.gap, i, i, i, i, i, 32*i+31, 32*i, i, 3*i+2, 3*i, i, 4*i+3, 4*i))
        a("    // merge, buffer, reports"); a("    wire mv, mr, un, ml, el; wire [31:0] mw; wire [5:0] ua; wire [23:0] ov; wire [10:0] oi; wire [15:0] os; wire [%d:0] ovv, ord, no; wire [%d:0] nn; wire be, br_; wire [7:0] bk, bd; wire bempty;" % (NO-1, 4*NO-1))
        a("    brg_merge_v1 #(.NI(%d)) merge (.clk(clk), .rst(rst), .m_we(we && k == 3'd1), .m_a(ad), .m_d(d[4:0]), .wv(wv), .word(word), .ov(mv), .ow(mw), .ordy(mr), .ev_un(un), .ev_ua(ua), .ev_lost(ml));" % NI)
        a("    brg_obuf_v2 #(.NS(%d), .NB(%d)) buffer (.clk(clk), .rst(rst), .zero(anew), .l_we(we && k == 3'd2), .l_a(ad), .l_d(d[13:0]), .newest(newest), .limit(limit), .tmax(tmax), .word(mw), .wv(mv), .wr(mr), .o_value(ov), .o_ident(oi), .o_seq(os), .o_v(ovv), .o_r(ord)," % (s.slots, NO))
        a("        .ev(be), .ev_kind(bk), .ev_data(bd), .ev_r(br_), .n_new(), .n_gave(), .n_full(), .n_none(), .peak(), .empty(bempty), .used(used));")
        a("    brg_events_v1 #(.NI(%d), .NO(%d)) reports (.clk(clk), .rst(rst), .xb(xb), .xw(xw), .xj(xj), .xn(xn), .un(un), .ua(ua), .no(no), .nn(nn), .be(be), .bk(bk), .bd(bd), .br(br_), .ev(ev), .ev_k(ev_k), .ev_d(ev_d), .ev_r(ev_r), .lost(el));" % (NI, NO))
        a("    assign lost = ml | el; assign idle = !boot && !mv && bempty && (&ord);")
        for l in s.outs:
            i = l.i; a("    // line out %d '%s'" % (i, l.name)); a("    wire [7:0] ob%d; wire obv%d, obr%d;" % (i, i, i)); ref = l.block.get("refuses")
            a("    %s %sprot_out%d (.clk(clk), .rst(rst), .value(ov), .ident(oi), .seq(os), .wv(ovv[%d]), .wr(ord[%d]), .b(ob%d), .bv(obv%d), .blast(), .br(obr%d), .n_ok()%s);" % (l.block["module"], "#(.GAP(16'd%d)) " % (l.gap + l.byte) if l.p == "modbus_rtu" else "#(.PAUSE(24'd%d), %s) " % (math.ceil((l.f.pause + 1) * l.byte) if l.f.pause else 0, l.f.params(True)) if l.f else "", i, i, i, i, i, i, ", .ev_no(no[%d]), .ev_num(nn[%d:%d])" % (i, 4*i+3, 4*i) if ref else ""))
            if not ref: a("    assign no[%d] = 1'b0; assign nn[%d:%d] = 4'd0;" % (i, 4*i+3, 4*i))
            if l.uart: a("    line_uart_tx_v1 #(.CPB(%d)) link_out%d (.clk(clk), .go(out_go[%d]), .b(ob%d), .bv(obv%d), .br(obr%d), .tx(out_tx[%d])); assign out_b[%d:%d] = 8'd0; assign out_bv[%d] = 1'b0;" % (l.cpb, i, i, i, i, i, i, 8*i+7, 8*i, i))
            else: a("    assign out_b[%d:%d] = ob%d; assign out_bv[%d] = obv%d; assign obr%d = out_br[%d]; assign out_tx[%d] = 1'b1;" % (8*i+7, 8*i, i, i, i, i, i, i))
        a("endmodule"); a("`default_nettype wire"); return "\n".join(L) + "\n"
    def bench(s):
        NI, NO = len(s.ins), len(s.outs); pk = lambda v, w: "{" + ", ".join("%d'd%d" % (w, x) for x in reversed(v + [0] * (4 - len(v)))) + "}"
        return """// %s_bench.v: made by gen_bridge_v2.py: the bridge with the test player, for the simulation and for a card without wires.
`default_nettype none
module %s_bench (input wire clk, input wire rst, input wire [7:0] rb_data, input wire rb_valid, output wire [7:0] tb_data, output wire tb_send, input wire tb_busy, output wire [15:0] n_lost, output wire quiet, output wire [%d:0] go);
    wire [%d:0] rx, bv; wire [%d:0] b; wire [%d:0] tx, obv, obr; wire [%d:0] ob; wire we, ev, evr, lost, idle, pq; wire [2:0] k; wire [5:0] a; wire [15:0] d; wire [7:0] ek, ed; wire [3:0] used; assign quiet = idle && pq;
    brg_play_v2 #(.NI(%d), .NO(%d), .IN_SER(4'd%d), .OUT_SER(4'd%d), .IN_CPB(%s), .IN_BT(%s), .PAUSE(%s), .OUT_CPB(%s), .OUT_BT(%s), .MARK(64'h%s)) play (.clk(clk), .rst(rst), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy),
        .in_rx(rx), .in_b(b), .in_bv(bv), .out_tx(tx), .out_go(go), .out_b(ob), .out_bv(obv), .out_br(obr), .cfg_we(we), .cfg_k(k), .cfg_a(a), .cfg_d(d), .ev(ev), .ev_k(ek), .ev_d(ed), .ev_r(evr), .lost(lost), .used(used), .idle(idle), .n_lost(n_lost), .quiet(pq));
    %s_bridge bridge (.clk(clk), .rst(rst), .in_rx(rx), .in_b(b), .in_bv(bv), .out_tx(tx), .out_go(go), .out_b(ob), .out_bv(obv), .out_br(obr), .cfg_we(we), .cfg_k(k), .cfg_a(a), .cfg_d(d), .ev(ev), .ev_k(ek), .ev_d(ed), .ev_r(evr), .lost(lost), .used(used), .idle(idle));
endmodule
`default_nettype wire
""" % (s.name, s.name, NO-1, NI-1, 8*NI-1, NO-1, 8*NO-1, NI, NO, sum(l.uart << l.i for l in s.ins), sum(l.uart << l.i for l in s.outs), pk([l.cpb for l in s.ins], 16), pk([l.byte + (l.cpb if l.uart else 0) for l in s.ins], 24), pk([2 * l.gap for l in s.ins], 26), pk([l.cpb for l in s.outs], 16), pk([l.byte for l in s.outs], 16), s.mark[::-1].hex(), s.name)
    def top(s):
        return """// %s_top.v: made by gen_bridge_v2.py: the bridge and the test player on the Kintex card, over JTAG user register 4 (BSCANE2 chain 4, IR 0x23). From brg4_top_v1.v (build brg4).
// Leds: 0 heartbeat, 1 link in use, 2 something was lost inside.
`default_nettype none
module %s_top (input wire SYS_CLK, output wire [2:0] led);
    wire clk = SYS_CLK; reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1;
    wire j_drck, j_capture, j_shift, j_sel, j_tdi, j_tdo;
    BSCANE2 #(.JTAG_CHAIN(4)) bscan4 (.CAPTURE(j_capture), .DRCK(j_drck), .RESET(), .RUNTEST(), .SEL(j_sel), .SHIFT(j_shift), .TCK(), .TDI(j_tdi), .TMS(), .UPDATE(), .TDO(j_tdo));
    wire [7:0] rb_data, tb_data; wire rb_valid, tb_send, tb_busy, link_act; wire [15:0] n_lost;
    jtag_link_v2 #(.K(32), .RXGAP(64)) jl4 (.clk(clk), .rst(!por_done), .j_drck(j_drck), .j_capture(j_capture), .j_shift(j_shift), .j_sel(j_sel), .j_tdi(j_tdi), .j_tdo(j_tdo), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .act(link_act));
    %s_bench bench (.clk(clk), .rst(!por_done), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .n_lost(n_lost), .quiet(), .go());
    reg [25:0] hb = 0; always @(posedge clk) hb <= hb + 1'b1; assign led = {(n_lost != 16'd0), link_act, hb[25]};
endmodule
`default_nettype wire
""" % (s.name, s.name, s.name)
    def tcl(s):
        t = open(os.path.join(HERE, "../builds/brg4/build/run_vivado_brg4_v1.tcl")).read(); i = t.index("set name"); L = t[i:].split("\n"); out = []; done = False
        for l in L:
            if "$here/../rtl/" in l or "brg4_top_v1.v" in l:
                if not done:
                    out.append("foreach f {%s} { read_verilog -sv [wfcopy [file normalize $here/../../blocks/$f] $cp] }" % " ".join(s.files())); out += ["read_verilog -sv [wfcopy $here/%s_%s.v $cp]" % (s.name, x) for x in ("bridge", "bench", "top")]; done = True
            else: out.append(l.replace("brg4_top_v1", s.name + "_top").replace('"brg4:', '"%s:' % s.name))
            if l.startswith('puts "brg4: WNS'): out.append('set tf [open $out/timing_result.txt w]; puts $tf "WNS $wns WHS $whs UNROUTED $unrouted"; close $tf   ;# read by library_v1.py built')
        r = "\n".join(out)
        if re.search(r"(?<![A-Za-z0-9_])brg4", r) or not done: raise Wrong("the build script did not come out right")
        return "# run_vivado.tcl: made by gen_bridge_v2.py for '%s', from run_vivado_brg4_v1.tcl (build brg4). SAFETY: the .bit is written ONLY if no unrouted nets, WNS >= 0 and WHS >= 0. SRAM load only, never flash.\n# Run:  vivado -mode batch -source run_vivado.tcl -tclargs %s\n" % (s.name, s.name) + r
    def report(s):
        L = ["%s: made by gen_bridge_v2.py" % s.name, ""]
        for l in s.ins + s.outs:
            P = l.P; L += ["line %s %d '%s'" % (l.side, l.i, l.name), "   protocol:   %s" % P["title"], "   link:       %s, %d bits a second" % (CAT["links"][l.l]["title"], l.baud if l.uart else l.rate), "   electrical: %s" % P["electrical"], "   blocks:     %s (%s)" % (l.block["module"], l.block["proven"]), "   limits:     %s" % P["limits"]]
        L += ["", "channels: " + ", ".join("%d from '%s'" % (ch, l.name) for l, n, ch in s.units), "slots: %d, longest wait %s ms" % (s.slots, s.spec.get("wait_ms", 200))] + ["line out '%s': at most %.0f %% of what it can carry" % (o.name, 100 * w) for o, w in zip(s.outs, s.loads)]
        return "\n".join(L + ["size: about %d LUTs without the test player (sum of the blocks by yosys; Vivado decides)" % s.lut] + ["note: " + n for n in s.notes]) + "\n"
    def parts(s): return {l.p: LIB.version(l.f.d) for l in s.ins + s.outs if l.f}
    def write(s, d):
        os.makedirs(d, exist_ok=True)
        for f, t in ((s.name + "_bridge.v", s.bridge()), (s.name + "_bench.v", s.bench()), (s.name + "_top.v", s.top()), ("run_vivado.tcl", s.tcl()), ("report.txt", s.report()), ("spec.json", json.dumps(s.spec, indent=1) + "\n"), ("parts.json", json.dumps(s.parts()) + "\n")): open(os.path.join(d, f), "w").write(t)
def main():
    a = [x for x in sys.argv[1:] if x[0] != "-"]
    try: d = Design(json.load(open(a[0])))
    except Wrong as e: print("NOT POSSIBLE: %s" % e); return 1
    except KeyError as e: print("NOT POSSIBLE: the spec has no %s where one is needed" % e); return 1
    print(d.report(), end="")
    if "--check" not in sys.argv: o = os.path.join(HERE, "designs", d.name); d.write(o); print("written to %s" % o)
    return 0
if __name__ == "__main__": sys.exit(main())
