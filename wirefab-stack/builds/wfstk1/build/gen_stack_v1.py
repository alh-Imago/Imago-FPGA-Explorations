#!/usr/bin/env python3
"""gen_stack_v1.py CONFIG.json OUTDIR: writes a chip of joined wirefabs: the live grids (gen_grid_v54.py, live_grid_v1.py) and the top that joins them. CORE = the core repository's s-core folder.
CONFIG: {"name", "stages": [{"w", "h", "kinds": {"S": [...], "K": [...]}, "ports": [in, out], "ports2": [in, out], "sinks": [16 cells: the sink of channel or group 0 to 15], "joints": {"cell": stage}}, ...]}
Stage 0 has the entrance and looks at the GROUP of a word; a stage without joints looks at the CHANNEL. A word that arrives at a joint cell goes into the queue in front of the stage named there; every other finished word goes to the PC. Stages of equal shape use the same module."""
import hashlib, json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); X = os.path.normpath(os.path.join(H, "../../../..")); CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")
def grid(st, out):
    n = st["w"] * st["h"]; S, K = st["kinds"]["S"], st["kinds"]["K"]; name = "wfl_%dx%d_%s" % (st["w"], st["h"], hashlib.sha256(json.dumps([S, K, st["ports"], st["ports2"]]).encode()).hexdigest()[:4])
    if not os.path.exists(os.path.join(out, name + ".v")):
        k = "".join("S" if c in S else "K" if c in K else "W" for c in range(n)); t = os.path.join(out, "plain_" + name); P = lambda p: "%d,%d" % tuple(p)
        subprocess.run([sys.executable, os.path.join(X, "gps-chain/builds/wfsens4/build/gen_grid_v54.py"), "--w", str(st["w"]), "--h", str(st["h"]), "--out", t, "--name", "wfstk1", "--ports", P(st["ports"]), "--ports2", P(st["ports2"])] + "--loop 0 --loopclk --rmem 0x10 --scret --ram10 --rsel 5 --hold --routes --stream --sharedbuf --tol --anysink --idcell --watch 40 --auto --sel --kinds".split() + [k], check=True, stdout=subprocess.DEVNULL, env=dict(os.environ, PYTHONPATH=os.path.join(CORE, "wirefab/tang")))
        subprocess.run([sys.executable, os.path.join(H, "live_grid_v1.py"), t, out, name], check=True, stdout=subprocess.DEVNULL)
        import shutil; shutil.rmtree(t)
    return name
def mark(c): return hashlib.sha256(json.dumps(c, sort_keys=True).encode()).digest()[:8]
def top(c, names):
    L = []; a = L.append; N = len(names)
    a("// %s_top.v: made by gen_stack_v1.py. %d wirefabs, joined by queues. JTAG user register 2 = serial link of the chosen stage, 3 = its table, 4 = words in and out (wfstk_port_v1)." % (c["name"], N)); a("`default_nettype none")
    a("module %s_top #(parameter integer CPB = 434, parameter integer RXGAP = 4400) (input wire SYS_CLK, output wire [2:0] led);" % c["name"])
    a("    wire clk = SYS_CLK; reg [7:0] por = 8'd0; wire por_done = (por == 8'hFF); always @(posedge clk) if (!por_done) por <= por + 1'b1; wire rst = !por_done;")
    for ch, gap in ((2, "RXGAP"), (3, "64"), (4, "64")):
        a("    wire d%d, c%d, s%d, e%d, i%d, o%d, act%d, rv%d, ts%d, tb%d; wire [7:0] rd%d, td%d;" % ((ch,) * 12))
        a("    BSCANE2 #(.JTAG_CHAIN(%d)) bs%d (.CAPTURE(c%d), .DRCK(d%d), .RESET(), .RUNTEST(), .SEL(e%d), .SHIFT(s%d), .TCK(), .TDI(i%d), .TMS(), .UPDATE(), .TDO(o%d));" % ((ch,) * 8))
        a("    jtag_link_v2 #(.K(32), .RXGAP(%s)) jl%d (.clk(clk), .rst(rst), .j_drck(d%d), .j_capture(c%d), .j_shift(s%d), .j_sel(e%d), .j_tdi(i%d), .j_tdo(o%d), .rb_data(rd%d), .rb_valid(rv%d), .tb_data(td%d), .tb_send(ts%d), .tb_busy(tb%d), .act(act%d));" % ((gap,) + (ch,) * 13))
    a("    wire [2:0] sel; wire to_grid, blost; wire [%d:0] ftx, on, take, done, bad, first, iv, room, over, rv, rtake, twe; wire [%d:0] iw, ow; wire [%d:0] at_; wire [%d:0] trd; wire [%d:0] rd; wire [%d:0] peak;" % (N-1, 32*N-1, 8*N-1, 32*N-1, 56*N-1, 5*N-1))
    a("    wfk7_bridge_v2 #(.CPB(CPB)) br (.clk(clk), .rst(rst), .rb_data(rd2), .rb_valid(rv2), .tb_data(td2), .tb_send(ts2), .tb_busy(tb2), .ser_to_grid(to_grid), .ser_from_grid(ftx[sel]), .lost(blost));")
    a("    wire tw; wire [5:0] twa, tra; wire [31:0] twd; wf_idtable_link_v1 tl (.clk(clk), .rst(rst), .rb_data(rd3), .rb_valid(rv3), .tb_data(td3), .tb_send(ts3), .tb_busy(tb3), .we(tw), .wa(twa), .wd(twd), .ra(tra), .rd(trd[32*sel +: 32]), .n_bad(), .n_wr());")
    for i, st in enumerate(c["stages"]):
        J = {int(k): v for k, v in st.get("joints", {}).items()}
        a("    // ---- stage %d: %d x %d, looks at the %s" % (i, st["w"], st["h"], "group" if J else "channel"))
        a("    wire a%dv, a%db, a%dt, a%dob, a%dot, a%doa, a%drs, a%drr; wire [3:0] t%did; wire [31:0] t%de;" % ((i,) * 10))
        a("    %s #(.CPB(CPB)) grid%d (.BOARD_CLK(clk), .UART_RX(sel == 3'd%d ? to_grid : 1'b1), .UART_TX(ftx[%d]), .LED0_N(), .LED1_N(), .LED2_N(), .LED3_N(), .ad_k_vld(), .ad_k_bit(), .ad_k_tail(), .ad_in_ready(1'b1), .ad_out_bit(1'b0), .ad_out_tail(1'b1), .ad_out_adv(), .ad_run_start(a%drs), .ad_res_i(1'b0)," % (names[i], i, i, i, i))
        a("        .ad2_k_vld(a%dv), .ad2_k_bit(a%db), .ad2_k_tail(a%dt), .ad2_in_ready(1'b1), .ad2_out_bit(a%dob), .ad2_out_tail(a%dot), .ad2_out_adv(a%doa), .ad2_res_i(a%drr)," % ((i,) * 7))
        behind = "".join(" && room[%d]" % j for j in sorted(set(J.values())))
        a("        .lv_on(on[%d]%s && !rv[%d]), .lv_v(iv[%d]), .lv_w(iw[%d:%d]), .lv_take(take[%d]), .lv_done(done[%d]), .lv_bad(bad[%d]), .lv_ow(ow[%d:%d]), .lv_cell(at_[%d:%d]), .lv_first(first[%d]), .lv_clk());" % (i, behind, i, i, 32*i+31, 32*i, i, i, i, 32*i+31, 32*i, 8*i+7, 8*i, i))
        a("    wf_id_front_v5 #(.GROUP(%d)) front%d (.clk(clk), .rst(rst), .in_vld(a%dv), .in_bit(a%db), .in_tail(a%dt), .in_ready(), .out_rewind(a%drs), .out_adv(a%doa), .out_bit(a%dob), .out_tail(a%dot), .t_id(t%did), .t_entry(t%de), .res_ready(a%drr), .n_win(), .n_cfg(), .n_bad(), .n_drop(), .n_prot());" % ((bool(J),) + (i,) * 11))
        a("    wf_idtable_v2 table%d (.clk(clk), .rst(rst), .we(tw && sel == 3'd%d), .wa(twa), .wd(twd), .ra(tra), .rd(trd[%d:%d]), .q_id(t%did), .q_entry(t%de), .q_id2(4'd0), .q_entry2(), .q_job(4'd0), .q_in_base(), .q_len_a(), .q_script());" % (i, i, 32*i+31, 32*i, i, i))
        to = " || ".join("at_[%d:%d] == 8'd%d" % (8*i+7, 8*i, k) for k in J) or "1'b0"
        a("    wire j%d = !bad[%d] && (%s); reg r%dv = 0; reg [55:0] r%dd = 0; assign rv[%d] = r%dv; assign rd[%d:%d] = r%dd;      // j: goes to another wirefab; otherwise a record for the PC" % (i, i, to, i, i, i, i, 56*i+55, 56*i, i))
        a("    always @(posedge clk) if (rst) r%dv <= 0; else begin if (rtake[%d]) r%dv <= 0; if (done[%d] && !j%d) begin r%dv <= 1; r%dd <= {8'd%d, at_[%d:%d], 6'd0, first[%d], bad[%d], ow[%d:%d]}; end end" % (i, i, i, i, i, i, i, i, 8*i+7, 8*i, i, i, 32*i+31, 32*i))
        if i:
            src = [(p, k) for p, q in enumerate(c["stages"]) for k, v in q.get("joints", {}).items() if v == i]; assert len({p for p, _ in src}) == 1, "stage %d must hang on one other stage" % i; p = src[0][0]
            a("    wf_joint_v1 joint%d (.clk(clk), .rst(rst), .wr(done[%d] && !bad[%d] && (%s)), .wd(ow[%d:%d]), .room(room[%d]), .v(iv[%d]), .q(iw[%d:%d]), .rd(take[%d]), .peak(peak[%d:%d]), .over(over[%d]));" % (i, p, p, " || ".join("at_[%d:%d] == 8'd%s" % (8*p+7, 8*p, k) for _, k in src), 32*p+31, 32*p, i, i, 32*i+31, 32*i, i, 5*i+4, 5*i, i))
    a("    assign room[0] = 1'b1; assign over[0] = 1'b0; assign peak[4:0] = 5'd0; reg [4:0] pk; integer q; always @* begin pk = 0; for (q = 0; q < %d; q = q + 1) if (peak[5*q +: 5] > pk) pk = peak[5*q +: 5]; end" % N)
    b0 = " & ".join("room[%d]" % j for j in sorted(set(c["stages"][0].get("joints", {}).values()))) or "1'b1"; a("    wire trouble; wfstk_port_v1 #(.NS(%d), .NAME(64'h%s)) port (.clk(clk), .rst(rst), .rb_data(rd4), .rb_valid(rv4), .tb_data(td4), .tb_send(ts4), .tb_busy(tb4), .iv(iv[0]), .iw(iw[31:0]), .itake(take[0]), .on(on), .sel(sel), .rv(rv), .rd(rd), .rtake(rtake), .held(on[0] && iv[0] && !(%s)), .over(|over), .peak({3'd0, pk}), .trouble(trouble));" % (N, mark(c).hex(), b0))
    a("    reg [25:0] hb = 0; always @(posedge clk) hb <= hb + 1'b1; assign led = {trouble | blost, act2 | act3 | act4, hb[25]};"); a("endmodule"); a("`default_nettype wire"); return "\n".join(L) + "\n"
def write(c, out): os.makedirs(out, exist_ok=True); names = [grid(s, out) for s in c["stages"]]; open(os.path.join(out, c["name"] + "_top.v"), "w").write(top(c, names)); return names
RT = "wf_ram_v1 wf_ram_v2 wf_hdr_eng_v1 wf_mut2_v10 wf_mut2_v12 wf_mut2_v13 wf_bram_v1 wf_mut2_v21 wf_mut2_v22 wf_mut2_v23 wf_mut2_v24 wf_mut2_v25 wf_mut2_v26 wf_mut2_v27 wf_cell_v12 wf_srcp_v3 wf_sinkp_v5 wf_mut2_v20 wf_cell_v9 wf_srcp_v2 wf_sinkp_v4 wf_sinkp_v2 wf_mut2_v11 wf_cell_v7 wf_func_v5 wf_cell_v5 wf_cell_v4 wf_func_v4 wf_nodes_v4".split()
def gather(out):
    """all other files of the chip into OUTDIR, for Vivado (which wants no 'default_nettype none' across files)"""
    W = os.path.join(X, "gps-chain/builds/wfsens4/rtl"); F = [os.path.join(CORE, "wirefab/rtl", x + ".v") for x in RT] + [os.path.join(CORE, x) for x in ("wirefab/tang/wfram/board_uart_rx.v", "wirefab/tang/wfram/board_uart_tx.v", "fpga/jtag_link_v2.v", "wirefab/k7/wfk7_bridge_v2.v", "wirefab/k7/wfk7_v1.xdc")] + [os.path.join(W, x) for x in ("wf_idtable_link_v1.v", "wf_idtable_v2.v")] + [os.path.join(H, "../rtl", x) for x in ("wf_id_front_v5.v", "wf_joint_v1.v", "wfstk_port_v1.v")]
    F += [os.path.join(CORE, "wirefab/rtl", f) for f in os.listdir(os.path.join(CORE, "wirefab/rtl")) if f.endswith(".vh")]
    for f in F: t = open(f).read(); open(os.path.join(out, os.path.basename(f)), "w").write(t)
    for f in os.listdir(out):
        if f.endswith(".v"): p = os.path.join(out, f); t = open(p).read(); open(p, "w").write(t.replace("`default_nettype none", "`default_nettype wire"))
def main():
    c = json.load(open(sys.argv[1])); print(c["name"], ", ".join(write(c, sys.argv[2]))); gather(sys.argv[2]); print("all files of the chip are in", sys.argv[2])
if __name__ == "__main__": main()
