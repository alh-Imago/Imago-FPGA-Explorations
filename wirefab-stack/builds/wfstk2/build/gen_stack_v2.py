#!/usr/bin/env python3
"""gen_stack_v2.py SPEC.json OUTDIR: a chip of joined wirefabs (gen_stack_v1.py, build wfstk1) with protocol lines on both sides: lines in -> IN blocks -> merge -> entrance -> wirefabs -> for each line out a buffer of its own -> OUT block -> line. The lines and blocks are those of the interface picker (bridges/picker, gen_bridge_v3).
SPEC: {"name", "stages" (as for gen_stack_v1), "slots", "wait_ms", "in": [{..., "units": [{"address"..., "group", "channel", "newest_only"}]}], "out": [{..., "group", "channels": [...]}], "routes": [{"group", "channel", "to", "address"...}]}
A line out hangs on outs of ONE group: a direct out of the first wirefab (all 16 channels of the group), or the named channels of the wirefab behind that group's joint. The split between lines is the wirefab's; a line only knows its own readings.
For the test the names in use are numbered 0 to 15 (the picker's model has 16 channels), so 16 names at most for now. The hardware has no such limit."""
import copy, hashlib, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); X = os.path.normpath(os.path.join(H, "../../../..")); sys.path[:0] = [os.path.join(H, "../../wfstk1/build"), os.path.join(X, "bridges/picker")]
import gen_stack_v1 as V1, gen_bridge_v3 as G
class Wrong(Exception): pass
def need(c, m):
    if not c: raise Wrong(m)
def sub(t, a, b, n=1):
    if t.count(a) != n: raise SystemExit("the text to change is not as expected: %r found %d times, not %d" % (a[:90], t.count(a), n))
    return t.replace(a, b)
class Stack:
    def __init__(s, spec):
        s.c = c = spec; s.name = c["name"]; st = c["stages"]; J = {int(k): v for k, v in st[0]["joints"].items()}; s.names = []; s.no = {}; L = {"name": s.name + "_lines", "slots": c.get("slots", 8), "wait_ms": c.get("wait_ms", 200), "in": copy.deepcopy(c["in"]), "out": copy.deepcopy(c["out"]), "routes": []}
        for l in L["in"]:
            for u in l["units"]:
                n = u.pop("group"), u["channel"]; need(0 <= n[0] < 16 and 0 <= n[1] < 16, "group and channel are 0 to 15"); need(n not in s.no, "the name %s is used twice" % (n,)); s.no[n] = u["channel"] = len(s.names); s.names.append(n)
        need(len(s.names) <= 16, "16 names at most for now")
        s.cells = []; s.group = []; seen = set()                                    # line out -> [(stage, cell)]
        for l in L["out"]:
            g = l.pop("group"); q = l.pop("channels", list(range(16))); cell = st[0]["sinks"][g]; j = J.get(cell); need(j is not None or len(q) == 16, "line out '%s': group %d is a direct out, all its channels come out at one place" % (l["name"], g))
            m = [(0, cell)] if j is None else [(j, st[j]["sinks"][x]) for x in q]; need(not seen & set(m), "line out '%s': one of its outs has another line already" % l["name"]); seen |= set(m); s.cells.append(m); s.group.append((g, q))
        s.unit = {}
        for n in s.names:
            for i, (g, q) in enumerate(s.group):
                if n[0] == g and n[1] in q: s.unit[n] = i
        for r in c["routes"]:
            r = dict(r); n = r.pop("group"), r["channel"]; need(n in s.no, "route of %s: no line in gives this name" % (n,)); need(n in s.unit and L["out"][s.unit[n]]["name"] == r["to"], "route of group %d, channel %d to '%s': the wirefabs bring this name to %s" % (n + (r["to"], "'%s'" % L["out"][s.unit[n]]["name"] if n in s.unit else "an out without a line"))); r["channel"] = s.no[n]; L["routes"].append(r)
        try: s.d = G.Design(L)
        except G.Wrong as e: raise Wrong(str(e))
        s.d.mark = hashlib.sha256(json.dumps(c, sort_keys=True).encode() + json.dumps(s.d.parts(), sort_keys=True).encode() + b"lines").digest()[:8]; s.low = {(s.unit[n], n[1]): i for i, n in enumerate(s.names) if n in s.unit}
        need(all(n in s.unit for n in s.names), "every name must come out at a line out in this version")
    # settings: the picker's, with its channel numbers -> names
    def setting(s, k, a, v):
        if k == G.MAP and v & 16: g, c = s.names[v & 15]; return [(k, a, 256 | g << 4 | c)]
        if k == G.LIST: n = s.names[a >> 2]; assert v >> 11 & 3 == s.unit[n]; return [(k, n[1] << 2 | a & 3, v)]
        if k == G.NEWEST: return [(k, u, sum(1 << n[1] for i, n in enumerate(s.names) if v >> i & 1 and s.unit[n] == u)) for u in range(len(s.d.outs))]
        return [(k, a, v)]
    def pair(s, k, x):
        """one pair from the chip -> as the picker's model knows it"""
        q = k & 0x5F
        if chr(q) in "WGFQ" and chr(k) not in "abcdvsi.?": u = (k >> 7) << 1 | k >> 5 & 1; return q, x & 0xF0 | s.low[u, x & 15]
        return k, x
    def bridge(s):
        d = s.d; NI, NO = len(d.ins), len(d.outs); real = d.settings; d.settings = [y for x in real for y in s.setting(*x)]; t = d.bridge(); d.settings = real
        t = sub(t, "output wire lost, output wire [3:0] used, output wire idle);", "output wire lost, output wire [3:0] used, output wire idle,\n    output wire ent_v, output wire [31:0] ent_w, input wire ent_r, input wire [%d:0] uv, input wire [%d:0] uw, output wire [%d:0] ur, input wire fab_idle);      // to the entrance of the first wirefab; from the outs, one for each line" % (NO-1, 32*NO-1, NO-1))
        t = sub(t, "brg_merge_v1", "brg_merge_v2"); t = sub(t, ".m_d(d[4:0])", ".m_d(d[8:0])"); t = sub(t, "reg [15:0] newest = 0, tmax", "reg [%d:0] newest = 0; reg [15:0] tmax" % (16*NO-1)); t = sub(t, "if (we && k == 3'd3) newest <= d;", "if (we && k == 3'd3) newest[16*ad[1:0] +: 16] <= d;")
        t = sub(t, "wire [23:0] ov; wire [10:0] oi; wire [15:0] os;", "wire [%d:0] ov; wire [%d:0] oi; wire [%d:0] os;" % (24*NO-1, 11*NO-1, 16*NO-1)); t = sub(t, "wire bempty;", "wire [%d:0] ube, ubr, uem; wire [%d:0] ubk, ubd; wire [%d:0] uus; wire bempty = &uem;" % (NO-1, 8*NO-1, 4*NO-1))
        a = t.index("    brg_obuf_v3 #("); b = t.index("    brg_events_v1 #("); u = ["    assign ent_v = mv; assign ent_w = mw; assign mr = ent_r;      // merge -> wirefabs -> a buffer for each line out"]
        for i in range(NO):
            u.append("    brg_obuf_v3 #(.NS(%d), .NB(1)) buffer%d (.clk(clk), .rst(rst), .zero(anew), .l_we(we && k == 3'd2 && d[12:11] == 2'd%d), .l_a(ad), .l_d({d[13], 2'd0, d[10:0]}), .newest(newest[%d:%d]), .limit(limit), .tmax(tmax), .word(uw[%d:%d]), .wv(uv[%d]), .wr(ur[%d]), .o_value(ov[%d:%d]), .o_ident(oi[%d:%d]), .o_seq(os[%d:%d]), .o_v(ovv[%d]), .o_r(ord[%d])," % (d.slots, i, i, 16*i+15, 16*i, 32*i+31, 32*i, i, i, 24*i+23, 24*i, 11*i+10, 11*i, 16*i+15, 16*i, i, i))
            u.append("        .ev(ube[%d]), .ev_kind(ubk[%d:%d]), .ev_data(ubd[%d:%d]), .ev_r(ubr[%d]), .n_new(), .n_gave(), .n_full(), .n_none(), .peak(), .empty(uem[%d]), .used(uus[%d:%d]));" % (i, 8*i+7, 8*i, 8*i+7, 8*i, i, i, 4*i+3, 4*i))
        u.append("    brg_evmux_v1 #(.N(%d)) emux (.be(ube), .bk(ubk), .bd(ubd), .br(ubr), .e(be), .k(bk), .d(bd), .r(br_)); reg [3:0] um; integer q; always @* begin um = 0; for (q = 0; q < %d; q = q + 1) if (uus[4*q +: 4] > um) um = uus[4*q +: 4]; end assign used = um;" % (NO, NO)); t = t[:a] + "\n".join(u) + "\n" + t[b:]
        for i in range(NO):
            m = re.search(r"prot_out%d \(\.clk\(clk\), \.rst\(rst\), \.value\(ov\), \.ident\(oi\), \.seq\(os\)" % i, t); t = sub(t, m[0], m[0].replace("(ov)", "(ov[%d:%d])" % (24*i+23, 24*i)).replace("(oi)", "(oi[%d:%d])" % (11*i+10, 11*i)).replace("(os)", "(os[%d:%d])" % (16*i+15, 16*i)))
        return sub(t, "assign idle = !boot && !mv && bempty && (&ord);", "assign idle = !boot && !mv && bempty && (&ord) && fab_idle;").replace("made by gen_bridge_v3.py from the spec", "made by gen_stack_v2.py (from the text of gen_bridge_v3.py) from the spec")
    def bench(s):
        NO = len(s.d.outs); t = s.d.bench(); t = sub(t, "output wire [%d:0] go);" % (NO-1), "output wire [%d:0] go,\n    output wire ent_v, output wire [31:0] ent_w, input wire ent_r, input wire [%d:0] uv, input wire [%d:0] uw, output wire [%d:0] ur, input wire fab_idle);" % (NO-1, NO-1, 32*NO-1, NO-1))
        return sub(t, ".used(used), .idle(idle));\nendmodule", ".used(used), .idle(idle), .ent_v(ent_v), .ent_w(ent_w), .ent_r(ent_r), .uv(uv), .uw(uw), .ur(ur), .fab_idle(fab_idle));\nendmodule")
    def top(s, grids):
        c = s.c; N = len(c["stages"]); NO = len(s.d.outs); t = V1.top(c, grids)
        t = sub(t, "made by gen_stack_v1.py.", "made by gen_stack_v2.py (from the text of gen_stack_v1.py), with protocol lines: register 1 = the test player for the lines.")
        t = sub(t, "    wire [2:0] sel; wire to_grid", "    wire d1, c1, s1, e1, i1, o1, act1, rv1, ts1, tb1; wire [7:0] rd1, td1; wire [15:0] n_lost;\n    BSCANE2 #(.JTAG_CHAIN(1)) bs1 (.CAPTURE(c1), .DRCK(d1), .RESET(), .RUNTEST(), .SEL(e1), .SHIFT(s1), .TCK(), .TDI(i1), .TMS(), .UPDATE(), .TDO(o1));\n"
            "    jtag_link_v2 #(.K(32), .RXGAP(64)) jl1 (.clk(clk), .rst(rst), .j_drck(d1), .j_capture(c1), .j_shift(s1), .j_sel(e1), .j_tdi(i1), .j_tdo(o1), .rb_data(rd1), .rb_valid(rv1), .tb_data(td1), .tb_send(ts1), .tb_busy(tb1), .act(act1));\n    wire [2:0] sel; wire to_grid")
        # the entrance: a queue, fed by the lines (first) and by the PC
        t = sub(t, "    assign room[0] = 1'b1; assign over[0] = 1'b0; assign peak[4:0] = 5'd0;", """    // ---- the entrance: words of the lines in go first, words of the PC when there are none
    wire ent_v, pc_v; wire [31:0] ent_w, pc_w; wire ent_r = room[0]; wire pc_take = pc_v && !ent_v && room[0];
    wf_joint_v1 joint0 (.clk(clk), .rst(rst), .wr(room[0] && (ent_v || pc_v)), .wd(ent_v ? ent_w : pc_w), .room(room[0]), .v(iv[0]), .q(iw[31:0]), .rd(take[0]), .peak(peak[4:0]), .over(over[0]));
    // ---- the lines: a word that arrives at an out of a line waits here until its buffer has taken it; the wirefab takes no new word before that
    reg [%d:0] uv = 0; reg [%d:0] uw = 0; wire [%d:0] ur, at_line; reg [%d:0] busy = 0; wire fab_idle = (busy == 0) && (iv == 0) && (uv == 0) && !pc_v;
    always @(posedge clk) if (rst) busy <= 0; else busy <= (busy | take) & ~done;
%s    %s_bench lines (.clk(clk), .rst(rst), .rb_data(rd1), .rb_valid(rv1), .tb_data(td1), .tb_send(ts1), .tb_busy(tb1), .n_lost(n_lost), .quiet(), .go(), .ent_v(ent_v), .ent_w(ent_w), .ent_r(ent_r), .uv(uv), .uw(uw), .ur(ur), .fab_idle(fab_idle));
    """ % (NO-1, 32*NO-1, NO-1, N-1, "".join("    assign at_line[%d] = !bad[%d] && (%s); always @(posedge clk) if (rst) uv[%d] <= 0; else begin if (ur[%d]) uv[%d] <= 0; if (done[%d] && at_line[%d]) begin uv[%d] <= 1; uw[%d:%d] <= ow[%d:%d]; end end      // line out %d '%s'\n"
            % (i, m[0][0], " || ".join("at_[%d:%d] == 8'd%d" % (8*m[0][0]+7, 8*m[0][0], x) for _, x in m), i, i, i, m[0][0], i, i, 32*i+31, 32*i, 32*m[0][0]+31, 32*m[0][0], i, s.d.outs[i].name) for i, m in enumerate(s.cells)), s.d.name))
        t = sub(t, ".iv(iv[0]), .iw(iw[31:0]), .itake(take[0])", ".iv(pc_v), .iw(pc_w), .itake(pc_take)")
        for k in range(N):
            U = [i for i, m in enumerate(s.cells) if m[0][0] == k]
            if not U: continue
            t = sub(t, "&& !rv[%d]), .lv_v(iv[%d])" % (k, k), "&& !rv[%d]%s), .lv_v(iv[%d])" % (k, "".join(" && !uv[%d]" % i for i in U), k)); m = re.search(r"wire j%d = !bad\[%d\] && \((.*?)\); reg" % (k, k), t); t = sub(t, m[0], "wire j%d = !bad[%d] && (%s || %s); reg" % (k, k, m[1], " || ".join("at_line[%d]" % i for i in U)))
        t = sub(t, "assign led = {trouble | blost, act2", "assign led = {trouble | blost | (n_lost != 0), act1 | act2")
        i = t.index("    // ---- stage 0"); j = t.index("    // ---- the entrance"); k = t.index(" reg [4:0] pk;")      # what the stages use must stand before them
        return t[:i] + t[j:k] + "\n" + t[i:j] + t[k:]
    def files(s): P = os.path.join(X, "bridges/picker/blocks"); return [os.path.join(P, f) for f in s.d.files() if f not in ("brg_merge_v1.v", "board_uart_rx.v", "board_uart_tx.v")] + [os.path.join(H, "../rtl", f) for f in ("brg_merge_v2.v", "brg_evmux_v1.v")]
    def write(s, out):
        os.makedirs(out, exist_ok=True); g = [V1.grid(x, out) for x in s.c["stages"]]
        for n, t in ((s.d.name + "_bridge", s.bridge()), (s.d.name + "_bench", s.bench()), (s.name + "_top", s.top(g))): open(os.path.join(out, n + ".v"), "w").write(t)
        return g
def mark(c): return V1.mark(c)
def main():
    try: s = Stack(json.load(open(sys.argv[1])))
    except Wrong as e: print("NOT POSSIBLE: %s" % e); return 1
    g = s.write(sys.argv[2])
    for f in s.files(): open(os.path.join(sys.argv[2], os.path.basename(f)), "w").write(open(f).read())
    V1.gather(sys.argv[2]); open(os.path.join(sys.argv[2], "mark.txt"), "w").write(s.d.mark.hex() + "\n"); print("%s: %s; all files of the chip are in %s" % (s.name, ", ".join(g), sys.argv[2])); return 0
if __name__ == "__main__": sys.exit(main())
