#!/usr/bin/env python3
"""gen_stack_v3.py SPEC.json OUTDIR: gen_stack_v2.py (build wfstk2) with an S-CORE on one out of the first wirefab and the EXPLORABLE MEMORY listening to all of them.
New in SPEC:
  "score": {"group": 0, "jobs": [{"channel": 0, "job": 0, "answer": {"group", "channel"}}, ...]}   words of this group go to the S-Core; the channel picks the job (0 = peak hold, 1 to 3 = low pass with shift 2, 3, 1); the answer goes on under its own name. Without "answer" it goes to the PC
  "memory": [{"group", "channel", "row"}, ...]   which names are kept, each in its own row, 16 at most
"routes" of a reading that goes to the S-Core are written for the name of its ANSWER.
JTAG: register 1 = the S-Core's own; 2 = serial link of a wirefab, or the memory; 3 = the table of a wirefab or of the S-Core, or the lines; 4 = words in and out, and what 2 and 3 are joined to ('T': 0.. = a wirefab, 6 = the S-Core's table, 7 = running: memory and lines)."""
import copy, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); X = os.path.normpath(os.path.join(H, "../../../..")); sys.path.insert(0, os.path.join(H, "../../wfstk2/build"))
import gen_stack_v2 as S2, gen_stack_v1 as V1
from gen_stack_v2 import Wrong, need, sub, G
JOBS = ("peak hold, sinking 1/64 a reading", "low pass, shift 2", "low pass, shift 3", "low pass, shift 1")
class Stack(S2.Stack):
    def __init__(s, spec):
        c = copy.deepcopy(spec); sc = spec.get("score") or {"group": None, "jobs": []}; g = sc["group"]; a = spec["stages"][0]; s.jobs = {}; s.sgroup = g
        if g is not None: need(0 <= g < 16 and str(a["sinks"][g]) not in a["joints"], "the S-Core must be on a direct out of the first wirefab"); need(all(l["group"] != g for l in spec["out"]), "group %s has the S-Core, it can not have a line too" % g); s.scell = a["sinks"][g]
        used = set()
        for j in sc["jobs"]:
            need(0 <= j["channel"] < 16 and j["channel"] not in s.jobs, "the S-Core has one job for each channel, 0 to 15"); need(0 <= j["job"] < 4, "jobs are 0 to 3"); need(j["job"] not in used, "job %d is used twice; each job keeps the state of one channel" % j["job"]); used.add(j["job"])
            s.jobs[j["channel"]] = j["job"], (j["answer"]["group"], j["answer"]["channel"]) if j.get("answer") else None
        s.inname = {}                                                            # the parent sees the name under which a reading reaches its line
        for l in c["in"]:
            for u in l["units"]:
                n = u["group"], u["channel"]
                if n[0] == g and g is not None: need(u["channel"] in s.jobs, "a unit on line in '%s' goes to the S-Core, channel %d, which has no job" % (l["name"], u["channel"])); w = s.jobs[u["channel"]][1]; need(w, "the answer for a unit on a line in needs a name"); need(w not in s.inname, "the name %s is used twice" % (w,)); u["group"], u["channel"] = w; s.inname[w] = n
        S2.Stack.__init__(s, c); s.c = spec; real = {s.inname.get(n, n) for n in s.names}; need(len(real) == len(s.names), "a name is used twice")
        s.rows = {}
        for m in spec.get("memory", []): n = m["group"], m["channel"]; need(0 <= m["row"] < 16 and 0 <= n[0] < 16 and 0 <= n[1] < 16, "rows, groups and channels are 0 to 15"); need(n not in s.rows, "the name %s has two rows" % (n,)); need(m["row"] not in s.rows.values(), "row %d has two names" % m["row"]); s.rows[n] = m["row"]
    def job(s, lc): n = s.inname.get(s.names[lc]); return None if n is None else s.jobs[n[1]][0]           # the job on the way of a reading of the test's channel lc
    def setting(s, k, a, v):
        if k == G.MAP and v & 16: n = s.names[v & 15]; g, c = s.inname.get(n, n); return [(k, a, 256 | g << 4 | c)]
        return S2.Stack.setting(s, k, a, v)
    def top(s, grids):
        t = S2.Stack.top(s, grids); N = len(grids); NO = len(s.d.outs); on = s.sgroup is not None
        t = sub(t, "gen_stack_v2.py (from the text of gen_stack_v1.py), with protocol lines: register 1 = the test player for the lines.", "gen_stack_v3.py (from the text of gen_stack_v2.py): S-Core and explorable memory added; see there for the JTAG registers.")
        t = sub(t, "#(parameter integer CPB = 434,", "#(parameter integer SCGAP = 512, parameter integer TICK = 50000, parameter integer CPB = 434,")
        # the lines move from register 1 (the S-Core's) to register 3
        i = t.index("    BSCANE2 #(.JTAG_CHAIN(1)) bs1"); j = t.index("    wire [2:0] sel; wire to_grid"); t = t[:i] + "    wire run = (sel == 3'd7);      // running: register 2 = memory, register 3 = lines\n    wire [7:0] td2g, td2m, td3t; wire ts2g, ts2m, ts3t; assign td2 = run ? td2m : td2g; assign ts2 = run ? ts2m : ts2g; assign td3 = run ? td1 : td3t; assign ts3 = run ? ts1 : ts3t; assign rd1 = rd3; assign rv1 = rv3 && run; assign tb1 = tb3 || !run; assign act1 = 1'b0;\n" + t[j:]
        i = t.index("    wire run ="); j = t.index("    wire [2:0] sel; wire to_grid"); a = t[i:j]; t = t[:i] + t[j:]; k = t.index("\n", t.index("    wire [2:0] sel; wire to_grid")) + 1; t = t[:k] + a + t[k:]
        t = sub(t, ".rb_valid(rv2), .tb_data(td2), .tb_send(ts2), .tb_busy(tb2), .ser_to_grid(to_grid), .ser_from_grid(ftx[sel])", ".rb_valid(rv2 && !run), .tb_data(td2g), .tb_send(ts2g), .tb_busy(tb2 || run), .ser_to_grid(to_grid), .ser_from_grid(sel < 3'd%d ? ftx[sel] : 1'b1)" % N)
        t = sub(t, ".rb_valid(rv3), .tb_data(td3), .tb_send(ts3), .tb_busy(tb3), .we(tw)", ".rb_valid(rv3 && !run), .tb_data(td3t), .tb_send(ts3t), .tb_busy(tb3 || run), .we(tw)"); t = sub(t, "wire [%d:0] trd;" % (32*N-1), "wire [255:0] trd;")
        # the S-Core
        A = ["    // ---- the S-Core%s" % (" on group %d of the first wirefab" % s.sgroup if on else ": none in this design"), "    wire sc_room, sc_on, sc_active, sc_over, ans_v, ans_r, sc_rv, sc_rt; wire [31:0] ans_w; wire [55:0] sc_rd; wire at_sc;"]
        if on:
            A.append("    wire k_v, k_b, k_t, k_r, o_rw, o_ad, o_b, o_t, a_bz, a_rr; wire [3:0] a_er, t_i2, t_jb, p_id; wire [31:0] t_e2, p_e; wire [20:0] t_ib, t_la, t_sp; wire [2:0] sled; assign at_sc = !bad[0] && at_[7:0] == 8'd%d;" % s.scell)
            A.append("    wf_score_port_v1 #(.STAGE(8'd%d)) sport (.clk(clk), .rst(rst), .on(sc_on), .wr(done[0] && at_sc), .wd(ow[31:0]), .room(sc_room), .in_vld(k_v), .in_bit(k_b), .in_tail(k_t), .in_ready(k_r), .out_rewind(o_rw), .out_adv(o_ad), .out_bit(o_b), .res_ready(a_rr), .ad_busy(a_bz), .ad_err(a_er)," % N)
            A.append("        .q_id(p_id), .q_entry(p_e), .av(ans_v), .aw(ans_w), .ar(ans_r), .rv(sc_rv), .rd(sc_rd), .rt(sc_rt), .active(sc_active), .over(sc_over));")
            A.append("    sc_top_k7_fused_v6 #(.OUT_BASE(21'd4096), .OUTMAX(32), .NB(2), .S(8), .QD(16), .IMEM_WORDS(1024), .DMW(16), .DSH(256), .SHL(14), .FZ(1), .ULW(5), .NU(2), .MULU(6), .FAR_AW(16), .JK(32), .RXGAP(SCGAP))      // as on the card in xmem6")
            A.append("        score (.SYS_CLK(clk), .led(sled), .in_vld(k_v), .in_bit(k_b), .in_tail(k_t), .in_ready(k_r), .out_rewind(o_rw), .out_adv(o_ad), .out_bit(o_b), .out_tail(o_t), .ad_busy(a_bz), .ad_res_ready(a_rr), .ad_err(a_er), .ad_in_words(), .t_id(t_i2), .t_entry2(t_e2), .t_job(t_jb), .t_in_base(t_ib), .t_len_a(t_la), .t_script(t_sp));")
            A.append("    wf_idtable_v2 jobs (.clk(clk), .rst(rst), .we(tw && sel == 3'd6), .wa(twa), .wd(twd), .ra(tra), .rd(trd[223:192]), .q_id(p_id), .q_entry(p_e), .q_id2(t_i2), .q_entry2(t_e2), .q_job(t_jb), .q_in_base(t_ib), .q_len_a(t_la), .q_script(t_sp));")
        else: A.append("    assign sc_room = 1'b1; assign sc_active = 1'b0; assign sc_over = 1'b0; assign ans_v = 1'b0; assign ans_w = 32'd0; assign sc_rv = 1'b0; assign sc_rd = 56'd0; assign at_sc = 1'b0; assign trd[223:192] = 32'd0; wire [2:0] sled = 3'd0; wire [3:0] a_er = 4'd0;")
        A.append("    assign trd[%d:%d] = 0; assign trd[255:224] = 32'd0;" % (191, 32*N))
        A.append("    // ---- the explorable memory: hears every word that has reached its out, also those for the S-Core, and the S-Core's answers when they arrive at theirs")
        J = lambda st: " || ".join("at_[%d:%d] == 8'd%s" % (8*st+7, 8*st, k) for k in s.c["stages"][st].get("joints", {})) or "1'b0"
        A.append("    wire xm_bad; xmem_unit_v2 #(.N(%d), .TICK(TICK)) memory (.clk(clk), .rst(rst), .iv({%s}), .iw(ow), .rb_data(rd2), .rb_valid(rv2 && run), .tb_data(td2m), .tb_send(ts2m), .tb_busy(tb2 || !run), .trouble(xm_bad));" % (N, ", ".join("done[%d] && !bad[%d] && !(%s)" % (i, i, J(i)) for i in range(N - 1, -1, -1))))
        i = t.index("    // ---- the entrance"); t = t[:i] + "\n".join(A) + "\n" + t[i:]
        # the entrance: answers first, and two places in its queue are only for them (tests/standstill_v1.py). Without them, words that came in while a job ran could take the last place; then the answer waits for the entrance, the S-Core for the answer, the wirefab for the S-Core and the entrance for the wirefab
        t = sub(t, "wire ent_r = room[0]; wire pc_take = pc_v && !ent_v && room[0];", "wire far; assign ans_r = room[0]; wire ent_r = far && !ans_v; wire pc_take = pc_v && !ent_v && !ans_v && far;")
        t = sub(t, ".wr(room[0] && (ent_v || pc_v)), .wd(ent_v ? ent_w : pc_w), .room(room[0]),", ".wr(ans_v ? room[0] : far && (ent_v || pc_v)), .wd(ans_v ? ans_w : ent_v ? ent_w : pc_w), .room(room[0]), .room_far(far),"); t = sub(t, "wf_joint_v1 joint0", "wf_joint_v2 #(.KEEP(2)) joint0")
        t = sub(t, "&& (uv == 0) && !pc_v;", "&& (uv == 0) && !pc_v && !sc_active;")
        m = re.search(r"\.lv_on\(on\[0\]", t); t = t[:m.end()] + " && sc_room" + t[m.end():]; m = re.search(r"wire j0 = !bad\[0\] && \((.*?)\); reg", t); t = sub(t, m[0], "wire j0 = !bad[0] && (%s || at_sc); reg" % m[1])
        t = sub(t, "wfstk_port_v1 #(.NS(%d)" % N, "wfstk_port_v1 #(.NS(%d)" % (N + 1)); t = sub(t, ".on(on), .sel(sel), .rv(rv), .rd(rd), .rtake(rtake)", ".on({sc_on, on}), .sel(sel), .rv({sc_rv, rv}), .rd({sc_rd, rd}), .rtake({sc_rt, rtake})"); t = sub(t, ".over(|over)", ".over(|over || sc_over)")
        return sub(t, "{trouble | blost | (n_lost != 0), act1 |", "{trouble | blost | (n_lost != 0) | xm_bad | (a_er != 0) | sled[0], act1 |")
    def files(s):
        CORE = V1.CORE; W4 = os.path.join(X, "gps-chain/builds/wfsens4"); F = S2.Stack.files(s) + [os.path.join(H, "../rtl", f) for f in ("wf_joint_v2.v", "wf_score_port_v1.v", "xmem_unit_v2.v")] + [os.path.join(X, "explorable-memory/builds/xmem6/rtl", f) for f in ("xmem_live_v5.v", "xmem_store_v3.v")]
        if s.sgroup is not None: F += [os.path.join(CORE, f) for f in "uc_core_v2w.v sc_sys_v30.v fit_search_tree_v2.v uc_unity32.v uc_unitm32.v".split()] + [os.path.join(CORE, "fpga", f) for f in "host_bridge_v13.v blk_rd_v2.v blk_cmd_v1.v farram_bram_v2.v far_copy.v batch_seq_v2.v far_arb.v sc_block_v11.v".split()] + [os.path.join(W4, f) for f in ("rtl/wf_sc_adapter_v5.v", "build/sc_top_k7_fused_v6.v")]
        return F
def mark(c): return V1.mark(c)
def main():
    try: s = Stack(json.load(open(sys.argv[1])))
    except Wrong as e: print("NOT POSSIBLE: %s" % e); return 1
    o = sys.argv[2]; g = s.write(o)
    for f in s.files(): open(os.path.join(o, os.path.basename(f)), "w").write(open(f).read())
    V1.gather(o); open(os.path.join(o, "mark.txt"), "w").write(s.d.mark.hex() + "\n"); print("%s: %s; all files of the chip are in %s" % (s.name, ", ".join(g), o)); return 0
if __name__ == "__main__": sys.exit(main())
