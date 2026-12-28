#!/usr/bin/env python3
"""broken_copies_v1.py: does the test of the memory unit see a fault? Plays a sink's stream into xmem_unit_v1 alone (Icarus Verilog), reads the blocks with the card
script's own check() through a simulated byte link, for the unit as it is (must pass) and for copies broken on purpose (must fail). Quick: about a minute."""
import os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "../rtl"); os.environ.setdefault("CORE", "/home/claude/imago-unicell/s-core"); sys.path.insert(0, os.path.join(H, "../card")); import xmem6_card_v1 as X
TB = r"""`timescale 1ns/1ps
module tb; reg clk = 0; always #10 clk = ~clk; reg rst = 1; reg clr = 0, v = 0, b = 0, t = 0, kw = 0; reg [7:0] cell_ = 0, src = 0, kc = 0; reg [8:0] kd = 0; reg [7:0] rb = 0; reg rbv = 0; wire [7:0] tb_; wire ts, tr; reg [3:0] busy = 0;
xmem_unit_v1 #(.TICK(300)) u(.clk(clk), .rst(rst), .tap_clr(clr), .tap_vld(v), .tap_bit(b), .tap_tail(t), .tap_cell(cell_), .tap_src(src), .tap_kid_we(kw), .tap_kid_cell(kc), .tap_kid(kd), .rb_data(rb), .rb_valid(rbv), .tb_data(tb_), .tb_send(ts), .tb_busy(busy != 0), .trouble(tr));
integer f, r, i, gap; reg [31:0] w; reg [7:0] op, a, s; integer nblk = 0; reg [7:0] last;
always @(posedge clk) begin if (ts) begin busy <= 9; $display("TX %02x", tb_); last <= tb_; end else if (busy != 0) busy <= busy - 1; end
task tx(input [7:0] d); begin @(negedge clk) rb = d; rbv = 1; @(negedge clk) rbv = 0; end endtask
task cmd(input [7:0] d, input integer n); integer k; begin $display("CMD %s", d); tx(d); k = 0; while (k < n) begin @(negedge clk) if (ts) k = k + 1; end repeat (2) @(negedge clk); end endtask
initial begin f = $fopen("in.txt", "r"); repeat (5) @(negedge clk); rst = 0; repeat (5) @(negedge clk);
  while ($fscanf(f, "%h %h %h %h\n", op, a, s, w) == 4) begin
    if (op == 0) begin @(negedge clk) kw = 1; kc = a; kd = w[8:0]; @(negedge clk) kw = 0; end
    else begin @(negedge clk) clr = 1; @(negedge clk) clr = 0; cell_ = a; src = s; repeat (5) @(negedge clk);
      for (i = 0; i < 32; i = i + 1) begin v = 1; b = w[i]; t = (i == 31) || (op == 2 && i == 9); @(negedge clk); v = 0; t = 0; if (w[3:0] == 1) @(negedge clk); if (op == 2 && i == 9) i = 32; end
      repeat (1500) @(negedge clk); end end
  cmd("S", 19);
  for (nblk = 0; nblk < 4; nblk = nblk + 1) begin while (u.waiting == 0) @(negedge clk); cmd("B", 478); $display("CMD K"); tx("K"); tx(nblk + 1); tx(0); repeat (30) @(negedge clk); end
  cmd("S", 19); $finish; end
endmodule
"""
rr = random.Random(4); W = X.W; want = []; lines = ["0 %x 0 %x" % (c, 0x110 + i) for i, c in enumerate(W.SINK32) if i & 15] + ["0 71 0 110"]
def add(c, src, w, row=None):
    lines.append("1 %x %x %x" % (c, src, w))
    if row is not None: want.append((row, w & 0xffffff))
for k in range(160):
    if k == 80: lines.append("2 31 9 12345")                                                         # a word cut short, in the middle
    ch = rr.randrange(10); w = ch << 28 | rr.randrange(1 << 28); add(10, 0, w)                       # into the front end
    if ch < 4: add(127, 9, 0); add(113, 9, w); add(127, 16, w ^ 0x5a5a, ch)                          # slot answer, S-Core input, S-Core answer
    else: sl = ch + 16 * rr.randrange(2); add(127, 9, sl); add(W.SINK32[sl], 9, w ^ (3 << 28), ch)   # its channel is changed here, so that only the sink's ID gives the right row
class Fake:
    def __init__(s, txt): s.b = []; [s.b.append((l[4:], [])) if l.startswith("CMD") else s.b[-1][1].append(int(l[3:], 16)) for l in txt.split("\n") if l[:3] in ("CMD", "TX ")]
    def status(s):
        while s.b and s.b[0][0] != "S": s.b.pop(0)
        r = bytes(s.b.pop(0)[1]) if s.b else bytes(19); g = lambda a, b: int.from_bytes(r[a:b], "little"); st = dict(now=g(1, 5), waiting=r[5], lost=g(6, 8), flags=r[8], words=g(9, 13), short=g(13, 15) - 1, over=g(15, 17), diff=g(17, 19)); s.now = st["now"]; return st
    def block(s):
        while s.b and s.b[0][0] == "K": s.b.pop(0)
        if not s.b or s.b[0][0] != "B": raise SystemExit("FAIL: not enough blocks")
        q = bytes(s.b.pop(0)[1])[2:]
        if sum(q[:474]) & 0xffff != int.from_bytes(q[474:], "little"): raise SystemExit("FAIL: sum")
        return int.from_bytes(q[:2], "little"), [int.from_bytes(q[2+4*i:6+4*i], "little") for i in range(118)]
files = {f: open(os.path.join(R, f)).read() for f in ("xmem_store_v3.v", "xmem_live_v5.v", "xmem_unit_v1.v")}; U = "xmem_unit_v1.v"
cases = [("as it is", None, None, None), ("the slot answers kept too", U, "(cell1 == RETS && src1 == FRONT)", "1'b0"), ("the S-Core input kept too", U, "(cell1 == SKIP2)", "1'b0"),
 ("the row always from the word", U, "(kid[8] && !by_word)", "(1'b0)"), ("the sink IDs one cell off", U, "kidm[kc1] <= k1", "kidm[kc1 + 1] <= k1"), ("a short word not cleared", U, "if (tail2) begin bc <= 0;", "if (tail2) begin"),
 ("bits the other way round", U, "wire [31:0] full = {bit2, sh[31:1]}", "wire [31:0] full = {sh[30:0], bit2}"), ("a block freed without being read right: word address held", U, "rw <= bi[8:2]", "rw <= bi[8:2] & 7'h7e")]
bad = 0
for name, fn, a, b in cases:
    with tempfile.TemporaryDirectory() as d:
        for f, s in files.items():
            if f == fn: assert s.count(a) == 1, (name, s.count(a)); s = s.replace(a, b)
            open(os.path.join(d, f), "w").write(s)
        open(d + "/tb.v", "w").write(TB); open(d + "/in.txt", "w").write("\n".join(lines) + "\n")
        subprocess.check_call(["iverilog", "-g2012", "-o", "t", "tb.v"] + list(files), cwd=d); out = subprocess.run(["vvp", "t"], cwd=d, capture_output=True, text=True).stdout
    try: X.check(Fake(out), want, False, lambda s: None, False); r = "PASS"
    except SystemExit as e: r = str(e)
    ok = (r == "PASS") == (fn is None); bad += not ok; print("%-58s %s%s" % (name, r[:110], "" if ok else "   <-- NOT AS IT SHOULD BE"))
print("broken copies: %s" % ("PASS" if not bad else "FAIL")); sys.exit(bad != 0)
