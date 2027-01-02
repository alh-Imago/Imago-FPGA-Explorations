#!/usr/bin/env python3
"""measure_blocks_v1.py [--only WORD] [--again]: how much each building block takes, on the Tang (synth_gowin -nowidelut) and on the 7-series chips (synth_xilinx), by yosys, each block alone. Writes man/costs/blocks.json; what is measured already stays (--again: anew).
A block alone is not the same as in a design: there constant inputs fold away and neighbours merge. Compared with whole builds in test_costs_v1.py. Synthesis only: no placing, no timing.
Tang: with -nobram, because the real builds have it: yosys 0.33 sets it by itself when it writes the file for nextpnr (-json). Small memories then become LUT RAM; block RAM is used only where a block asks for it.
Counted: Tang: as nextpnr's lines 'LUT4' and 'DFF': LUTs + ALUs + 16 % for the ends of the carry chains + 8 for each RAM16SDP4; registers + 6 for each RAM16SDP4 (rule found from builds rw1 to rw4, where only the 16 % is not exact: 13 to 22 %). 7 series: LUT = LUT1 to LUT6 + the LUTs of small RAMs and shift registers."""
import collections, glob, json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); OUT = R + "/man/costs/blocks.json"; CORE = next((p for p in (os.environ.get("CORE", ""), os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if p and os.path.isdir(p)), None)
P = R + "/bridges/picker/blocks/"; B = R + "/bridges/builds/"; W = R + "/wirefab-stack/builds/"; S4 = R + "/gps-chain/builds/wfsens4/"; U = [P + "board_uart_tx.v", P + "board_uart_rx.v"]
# name: (what it is, group, [files], top module, parameters)
L = {}
def add(n, what, group, files, top, **par): L[n] = (what, group, files if isinstance(files, list) else [files], top, par)
add("uart_rx", "serial line, in", "line", U, "board_uart_rx", CPB=1406); add("uart_tx", "serial line, out", "line", U, "board_uart_tx", CPB=1406); add("uart_tx_line", "serial line out with pauses (picker)", "line", [P + "line_uart_tx_v1.v"] + U, "line_uart_tx_v1")
add("modbus_in", "Modbus answers -> words", "in", P + "wf_modbus_rx_v2.v", "wf_modbus_rx_v2"); add("modbus_ask", "Modbus master: requests, with the talk line", "in", [B + "rw2/rtl/wf_modbus_ask_v1.v"] + U, "wf_modbus_ask_v1"); add("gps_in", "standard GPS text -> words", "in", B + "rw3/rtl/wf_gps_rx_v1.v", "wf_gps_rx_v1")
for n, w in (("in_modbus_v1", "Modbus in, with a table that can be changed"), ("in_nmea_v1", "NMEA $PSNS in"), ("in_can_v1", "CAN fields in")): add(n, w, "in", [P + n + ".v"] + ([P + "wf_modbus_rx_v2.v"] if "modbus" in n else []), n)
add("nmea_out", "words -> NMEA text", "out", P + "wf_nmea_tx_v1.v", "wf_nmea_tx_v1"); add("modbus_out", "words -> Modbus answers", "out", P + "wf_modbus_tx_v1.v", "wf_modbus_tx_v1"); add("can_out", "words -> CAN fields", "out", P + "wf_can_tx_v1.v", "wf_can_tx_v1")
add("two_in", "two sources -> one stream, 16 can wait", "join", B + "rw4/rtl/wf_two_in_v1.v", "wf_two_in_v1")
for n in (2, 3, 4, 8): add("merge_%d" % n, "%d lines -> one stream, in turn" % n, "join", P + "brg_merge_v1.v", "brg_merge_v1", NI=n)
for n in (2, 4, 8, 16): add("keep_newest_%d" % n, "buffer of a line out: %d places, keeps the newest of a channel" % n, "join", P + "brg_obuf_v3.v", "brg_obuf_v3", NS=n)
for a in (3, 4, 5, 6): add("queue_%d" % (1 << a), "queue of %d words between two parts" % (1 << a), "join", W + "wfstk1/rtl/wf_joint_v1.v", "wf_joint_v1", AW=a)
SP = W + "wfstk4/rtl/wf_split_v1.v"
for m in (4, 8, 16): add("split_%d" % m, "splitter: a word goes on under other names too; the search, %d lines" % m, "split", SP, "wf_split_v1", M=m); add("split_table_%d" % m, "its table of %d lines, can be changed while running" % m, "split", SP, "wf_split_table_v1", M=m)
add("id_front", "names of a wirefab: front of the table", "wirefab", W + "wfstk1/rtl/wf_id_front_v5.v", "wf_id_front_v5"); add("id_table", "names of a wirefab: table", "wirefab", S4 + "rtl/wf_idtable_v2.v", "wf_idtable_v2")
add("score_port", "S-Core on an out of a wirefab: queue and way back", "s-core", [W + "wfstk3/rtl/wf_score_port_v1.v", W + "wfstk1/rtl/wf_joint_v1.v"], "wf_score_port_v1")
for n in (1, 2, 4): add("monitor_rw%d" % n, "report to the PC over USB, as in build rw%d" % n, "monitor", [B + "rw%d/rtl/rw%d_monitor_v1.v" % (n, n)] + U, "rw%d_monitor_v1" % n)
F1 = R + "/front/rtl/"; add("modbus_line", "one Modbus line, whole: asks for 4 readings in turn (front)", "in", [F1 + "wf_modbus_poll_v1.v", F1 + "wf_modbus_rx_v3.v", B + "rw2/rtl/wf_modbus_ask_v1.v"] + U, "wf_modbus_poll_v1", N=4, UNIT="32'h04030201", FN4="4'b1000", FIRST="64'd0", TWO="4'b0111", CHAN="16'h3210"); add("report", "report to the PC over USB, one or two lines (front)", "monitor", [F1 + "wf_report_v1.v"] + U, "wf_report_v1")
J1 = W + "wfstk1/rtl/wf_joint_v1.v"; hx = lambda n, w, f: "%d'h%s" % (n * w, "".join("%0*x" % (w // 4, f(i)) for i in reversed(range(n))))
for n in (2, 3, 4, 5, 6, 7, 8): add("join_%d" % n, "%d streams -> one, in turn, 16 can wait (block route)" % n, "join", [F1 + "wf_join_v%d.v" % (1 if n == 2 else 2), J1], "wf_join_v%d" % (1 if n == 2 else 2), N=n)
for n in (1, 2, 4, 8, 16): add("scale_%d" % n, "raw -> the unit wanted, for %d name%s (block route)" % (n, "s" if n > 1 else ""), "in the card", F1 + "wf_scale_v1.v", "wf_scale_v1", M=n, NAME=hx(n, 8, lambda i: 0x40 + i), NEW=hx(n, 8, lambda i: 0xF0 + i), K=hx(n, 32, lambda i: 0xC59A3157 ^ 0x1357 * i), NEG="%d'd%d" % (n, n // 2), SH="%d'd%d" % (6 * n, int("100110" * n, 2)), O=hx(n, 64, lambda i: 0x1234567890A + i * 0x987654321))
add("servo", "a value turns a servo (block route)", "out", F1 + "wf_servo_v1.v", "wf_servo_v1", NAME="8'h40", K="32'd1966080", O="64'h0000000034BC8000")
add("joint", "a servo whose real place comes back (block route)", "out", F1 + "wf_servo_v2.v", "wf_servo_v2", NAME="8'hf0", SEES="8'hf1", OUT="8'hf2", K="32'd1966080", O="64'h0000000034BC8000", K2="32'd1966080", O2="64'h0000000034BC8000")
for n in (2, 4, 8, 16): add("newest_%d" % n, "in front of a line out: keeps the newest of %d names (block route)" % n, "out", F1 + "wf_newest_v1.v", "wf_newest_v1", M=n, NAME=hx(n, 8, lambda i: 0x40 + i), EVERY="32'd27000000")
for n in (2, 4, 8): add("taps_%d" % n, "listening at %d places (block route)" % n, "monitor", [F1 + "wf_taps_v1.v", J1], "wf_taps_v1", N=n)
# whole designs that have run, to compare with
for n, t in (("rw1", ["wf_modbus_rx_v2", "wf_nmea_tx_v1", "rw1_monitor_v1"]), ("rw2", ["wf_modbus_rx_v2", "wf_modbus_ask_v1", "rw2_monitor_v1"]), ("rw3", ["wf_gps_rx_v1", "rw1_monitor_v1"]), ("rw4", ["wf_modbus_rx_v2", "wf_modbus_ask_v1", "wf_gps_rx_v1", "wf_two_in_v1", "rw4_monitor_v1"])): add("whole_" + n, "the whole of build %s" % n, "whole", [B + "%s/rtl/%s.v" % (n, x) for x in t + ["board_uart_rx", "board_uart_tx"]] + [B + "%s/build/%s_top_v1.v" % (n, n)], n + "_top_v1")
# wirefabs: width, height, cells for words to arrive at (K), cells with a function (C)
def grid_kinds(w, h, k, c):
    """four sources in the first places of the rows; K and C cells spread evenly over what is left"""
    n = w * h; s = [0, 2, n // 2 + 1, n // 4 + 1] if n > 16 else [0, 2, 5, 8]; free = [i for i in range(n) if i not in s]; ks = [free[(2 * j + 1) * len(free) // (2 * k)] for j in range(k)]; free = [i for i in free if i not in ks]; cs = [free[(2 * j + 1) * len(free) // (2 * c)] for j in range(c)] if c else []
    return s, ks, "".join("S" if i in s else "K" if i in ks else "C" if i in cs else "W" for i in range(n))
for w, h, k, c in ((4, 4, 6, 0), (4, 4, 8, 0), (8, 4, 6, 0), (8, 4, 19, 0), (8, 8, 6, 0), (8, 8, 19, 0), (8, 8, 32, 0), (8, 8, 19, 4), (8, 8, 19, 8), (16, 8, 19, 0), (16, 8, 19, 8), (16, 16, 19, 0)): L["wirefab_%dx%d_k%d%s" % (w, h, k, "_c%d" % c if c else "")] = ("wirefab of %d x %d cells, %d ends%s, with a live way in and out" % (w, h, k, ", %d function cells" % c if c else ""), "wirefab", (w, h, k, c), None, {})
RT = "wf_ram_v1 wf_ram_v2 wf_hdr_eng_v1 wf_mut2_v10 wf_mut2_v12 wf_mut2_v13 wf_bram_v1 wf_mut2_v21 wf_mut2_v22 wf_mut2_v23 wf_mut2_v24 wf_mut2_v25 wf_mut2_v26 wf_mut2_v27 wf_cell_v12 wf_srcp_v3 wf_sinkp_v5 wf_mut2_v20 wf_cell_v9 wf_srcp_v2 wf_sinkp_v4 wf_sinkp_v2 wf_mut2_v11 wf_cell_v7 wf_func_v5 wf_cell_v5 wf_cell_v4 wf_func_v4 wf_nodes_v4".split()
def grid(spec, d):
    w, h, k, c = spec; s, ks, kinds = grid_kinds(w, h, k, c); t = d + "/plain"
    r = subprocess.run([sys.executable, S4 + "build/gen_grid_v54.py", "--w", str(w), "--h", str(h), "--out", t, "--name", "size", "--ports", "%d,%d" % (ks[0], s[0]), "--ports2", "%d,%d" % (ks[1], s[1])] + "--loop 0 --loopclk --rmem 0x10 --scret --ram10 --rsel 5 --hold --routes --stream --sharedbuf --tol --anysink --idcell --watch 40 --auto --sel --kinds".split() + [kinds], capture_output=True, text=True)
    if r.returncode: return None, r.stderr[-300:]
    r = subprocess.run([sys.executable, W + "wfstk1/build/live_grid_v1.py", t, d, "grid"], capture_output=True, text=True)
    if r.returncode: return None, r.stderr[-300:]
    return [d + "/grid.v"] + [CORE + "/wirefab/rtl/%s.v" % x for x in RT] + [CORE + "/wirefab/tang/wfram/" + x for x in ("board_uart_rx.v", "board_uart_tx.v")], "grid"
def count(t):
    c = collections.Counter(); t = t[t.rfind("Number of cells"):]
    for m in re.finditer(r"^\s+(\S+)\s+(\d+)\s*$", t, re.M): c[m[1]] += int(m[2])
    return c
def one(name, chip):
    what, group, files, top, par = L[name]; d = tempfile.mkdtemp(prefix="cost_"); t0 = time.time()
    if group == "wirefab" and top is None:
        if not CORE: return None, "the core repository is not here"
        files, top = grid(files, d)
        if files is None: shutil.rmtree(d); return None, top
    sp = " ".join("-set %s %s" % x for x in par.items()); syn = "synth_gowin -top %s -nowidelut -noiopads -nobram" % top if chip == "tang" else "synth_xilinx -family xc7 -flatten -noiopad -top %s" % top
    open(d + "/m.ys", "w").write("".join("read_verilog -sv -I%s/wirefab/rtl -I%s/plain -I%s %s\n" % (CORE, d, d, f) for f in files) + ("chparam %s %s\n" % (sp, top) if sp else "") + "hierarchy -check -top %s\n%s\nstat\n" % (top, syn))
    try: r = subprocess.run(["yosys", "-Q", "-T", "-l", d + "/log", "-q", d + "/m.ys"], capture_output=True, text=True, timeout=3300)
    except subprocess.TimeoutExpired: shutil.rmtree(d); return None, "not done in 55 minutes"
    if r.returncode: e = (r.stderr or r.stdout)[-300:] or "stopped (%d): out of memory?" % r.returncode; shutil.rmtree(d); return None, e
    c = count(open(d + "/log").read()); shutil.rmtree(d); g = lambda p: sum(n for k, n in c.items() if re.fullmatch(p, k))
    if chip == "tang": q = dict(logic=round(g(r"LUT[1-4]") + 1.16 * g("ALU") + 8 * g("RAM16SDP[124]")), registers=g(r"DFF\w*") + 6 * g("RAM16SDP[124]"), block_ram=g(r"(SDP|SP|DP|pROM|SDPX9|SPX9|DPX9|pROMX9)B?"), multipliers=g(r"MULT18X18") + g("MULT9X9") / 2 + 4 * g("MULT36X36") + g("MULTADDALU18X18") * 2)
    else: q = dict(logic=g(r"LUT[1-6]") + 4 * g(r"RAM(32|64)M") + 2 * g(r"RAM(32|64)X1D") + g(r"SRL\w+"), registers=g(r"FD\w+"), block_ram=g("RAMB36E1") + g("RAMB18E1") / 2, multipliers=g("DSP48E1"))
    q["seconds"] = round(time.time() - t0); return q, None
def main(a):
    only = a[a.index("--only") + 1] if "--only" in a else ""; D = json.load(open(OUT)) if os.path.exists(OUT) else dict(note="written by man/gen/measure_blocks_v1.py: yosys, each block alone, synthesis only", yosys=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), blocks={})
    J = [(n, c) for c in ("tang", "xc7") for n in L if only in n and ("--again" in a or c not in D["blocks"].get(n, {}))]; J.sort(key=lambda x: x[0].startswith("wirefab") and L[x[0]][2][0] * L[x[0]][2][1])
    def save(n, c, q, e):
        b = D["blocks"].setdefault(n, dict(what=L[n][0], group=L[n][1])); b[c] = q or dict(failed=e); D["blocks"] = {k: D["blocks"][k] for k in L if k in D["blocks"]}
        t = json.dumps(D, indent=1); t = re.sub(r'\{\n\s+"(logic|failed)"[^{}]*\}', lambda m: re.sub(r"\s*\n\s*", " ", m[0]), t); os.makedirs(os.path.dirname(OUT), exist_ok=True); open(OUT + ".new", "w").write(t + "\n"); os.replace(OUT + ".new", OUT); print("%-22s %-5s %s" % (n, c, e or "%6d logic %6d registers %5g block RAM %3g multipliers  %4d s" % tuple(q[k] for k in ("logic", "registers", "block_ram", "multipliers", "seconds"))), flush=True)
    big = [j for j in J if L[j[0]][2][0] in (16,) and L[j[0]][3] is None]; J = [j for j in J if j not in big]
    with ThreadPoolExecutor(os.cpu_count()) as X:
        for (n, c), (q, e) in zip(J, X.map(lambda j: one(*j), J)): save(n, c, q, e)
    for n, c in big: save(n, c, *one(n, c))                       # the big ones one by one: memory
if __name__ == "__main__": main(sys.argv[1:])
