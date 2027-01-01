#!/usr/bin/env python3
"""test_blocks_rtl_v1.py: the small parts of the block route on their own (iverilog): fork and join with partners that stall at random, the scale against the exact sums of units_v1.py, the taps; each also with a planted fault."""
import os, random, shutil, subprocess, sys, tempfile
from fractions import Fraction as F
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/.."); import gen_blocks_v1 as B, units_v1 as U
T = tempfile.mkdtemp(prefix="brtl_"); bad = 0; random.seed(20270101); R = H + "/../rtl/"; J = B.JOINT
def ck(n, ok, more=""):
    global bad; bad += not ok; print("%-112s %s%s" % (n, "right" if ok else "WRONG ", "" if ok else str(more)[:500]), flush=True)
def run(tb, files, change=None):
    o = tempfile.mkdtemp(dir=T); L = []
    for f in files:
        s = open(f).read(); n = o + "/" + os.path.basename(f)
        if change and change[0] in s: assert s.count(change[0]) == 1; s = s.replace(*change)
        open(n, "w").write(s); L.append(n)
    open(o + "/tb.v", "w").write(tb); r = subprocess.run(["iverilog", "-g2012", "-o", o + "/x", o + "/tb.v"] + L, capture_output=True, text=True)
    if r.returncode: print(r.stderr); sys.exit(1)
    return [l.split() for l in subprocess.run(["vvp", o + "/x"], capture_output=True, text=True, timeout=600).stdout.splitlines() if "$finish" not in l]
HEAD = "`timescale 1ns/1ps\nmodule tb; reg clk = 0, rst = 1; always #5 clk = !clk; integer seed = 7; initial begin #42 rst = 0; end\n"
def sides(ins, outs, n):
    """ins sources that send n words each (source number in the top byte), outs takers; both stall at random"""
    s = ""
    for i in range(ins): s += "reg v%d = 0; reg [31:0] w%d = 32'h%02x000000; wire r%d; integer k%d = 0; always @(posedge clk) if (!rst) begin if (v%d && r%d) begin v%d <= 0; k%d <= k%d + 1; end if ((!v%d || r%d) && k%d + (v%d && r%d) < %d && ($random(seed) & 3) != 0) begin v%d <= 1; w%d <= 32'h%02x000000 + k%d + (v%d && r%d); end end\n" % (i, i, i, i, i, i, i, i, i, i, i, i, i, i, i, n, i, i, i, i, i, i)
    for i in range(outs): s += "reg qr%d = 0; always @(posedge clk) qr%d <= ($random(seed) & %d) == 0;\n" % (i, i, (1, 3, 0, 7)[i % 4])
    return s
def fork(n, change=None):
    X = run(HEAD + sides(1, n, 400) + "wire [%d:0] qv; wire [31:0] q; wf_fork_v1 #(.N(%d)) f (.clk(clk), .rst(rst), .v(v0), .w(w0), .r(r0), .qv(qv), .q(q), .qr({%s}));\n" % (n - 1, n, ", ".join("qr%d" % i for i in reversed(range(n)))) + "".join("always @(posedge clk) if (!rst && qv[%d] && qr%d) $display(\"%d %%h\", q);\n" % (i, i, i) for i in range(n)) + "initial #200000 $finish; endmodule", [R + "wf_fork_v1.v"], change)
    return all([int(b, 16) for a, b in X if a == str(i)] == list(range(400)) for i in range(n))
for n in (2, 3, 5): ck("fork to %d: each gets every word once, in order, whoever stalls" % n, fork(n))
ck("   noticed: a place that gets a word twice", not fork(3, ("~has;", "{N{1'b1}};")))
def join(n, change=None):
    X = run(HEAD + sides(n, 1, 300) + "wire qv; wire [31:0] q; wf_join_v%d #(.N(%d)) f (.clk(clk), .rst(rst), .v({%s}), .w({%s}), .r({%s}), .qv(qv), .q(q), .qr(qr0));\n" % ((1 if n == 2 else 2, n) + tuple(", ".join("%s%d" % (c, i) for i in reversed(range(n))) for c in "vwr")) + "always @(posedge clk) if (!rst && qv && qr0) $display(\"%h\", q);\ninitial #400000 $finish; endmodule", [R + "wf_join_v%d.v" % (1 if n == 2 else 2), J], change); X = [int(a[0], 16) for a in X]
    return all([x & 0xFFFFFF for x in X if x >> 24 == i] == list(range(300)) for i in range(n)) and len(X) == 300 * n and (n == 1 or max(abs(sum(x >> 24 == i for x in X[:60 * n]) - 60) for i in range(n)) < 30)
for n in range(2, 9): ck("join of %d: nothing lost, each in its order, none waits for ever" % n, join(n))
ck("   noticed: a word that goes in without room", not join(3, ("some && room), .wd", "some), .wd")))
def scale(ms, raws, change=None):
    """ms: meanings for names 40, 41 ...; raws: [(index or None, raw)]. Gives the numbers that came"""
    E = [B.constants(m) for m in ms]; M = len(ms); p = lambda k, w: "{%s}" % ", ".join("%d'h%x" % (w, e[k] & ((1 << w) - 1)) for e in reversed(E)); names = "{%s}" % ", ".join("8'h%02x" % (0x40 + i) for i in reversed(range(M))); new = "{%s}" % ", ".join("8'h%02x" % (0xF0 + i) for i in reversed(range(M)))
    W = [((i if i is not None else 15) << 28) | 4 << 24 | r & 0xFFFFFF for i, r in raws]; open(T + "/w.hex", "w").write("\n".join("%08x" % w for w in W))
    X = run(HEAD + "reg [31:0] d [0:%d]; initial $readmemh(\"%s/w.hex\", d); integer k = 0; wire r, qv, clip; wire [31:0] q; reg qr = 0; reg c = 0; always @(posedge clk) begin qr <= $random(seed); if (!rst && r && k < %d) k <= k + 1; if (clip) c <= 1; if (!rst && qv && qr) begin $display(\"%%h %%b\", q, c | clip); c <= 0; if (k == %d && r) $finish; end end\n" % (len(W) - 1, T, len(W), len(W))
            + "wf_scale_v1 #(.M(%d), .NAME(%s), .NEW(%s), .K(%s), .NEG(%s), .SH(%s), .O(%s)) f (.clk(clk), .rst(rst), .v(k < %d), .w(d[k]), .r(r), .qv(qv), .q(q), .qr(qr), .clip(clip));\ninitial #%d $finish; endmodule" % (M, names, new, p("K", 32), p("NEG", 1), p("SH", 6), p("O", 64), len(W), len(W) * 1500 + 9000), [R + "wf_scale_v1.v"], change)
    return [(int(a, 16), c == "1") for a, c in X]
def judge(ms, raws, X):
    if len(X) != len(raws): return "%d words in, %d out" % (len(raws), len(X))
    for (i, r), (x, c) in zip(raws, X):
        if i is None:
            if x != 15 << 28 | 4 << 24 | r & 0xFFFFFF: return "a word of another name was changed: %08x" % x
            continue
        m = ms[i]; k, o = U.line_of(m)["shown"]; p = B.places(m); e = (F(r) * k + o) * 10 ** p; want = (e + F(1, 2)).__floor__(); got = (x & 0xFFFFFF) - ((x >> 23 & 1) << 24); near = abs(e - e.__floor__() - F(1, 2)) < F(1, 100)
        if x >> 24 != i << 4 | 15: return "name %02x" % (x >> 24)
        if not -8388608 <= want <= 8388607:
            if got not in (8388607, -8388608) or (got > 0) != (want > 0) or not c: return "%s of %s does not fit, and gave %d" % (r, m, got)
        elif c or got != want and not (near and abs(got - want) == 1): return "%d by %s: %s wanted, %d came" % (r, m, float(e), got)
    return ""
ms = [dict(raw=[0, 256], real=[0, 100], unit="bar", show="atm", places=1), dict(times=0.1, add=-40, unit="°C", show="°F"), dict(raw=[4000, 20000], real=[-50, 150], unit="°C"), dict(raw=[0, 1000], real=[100, 0], unit="%"), dict(times=1)]
raws = [(0, 128), (0, 256), (0, 0), (1, 655), (2, 12000), (2, 4000), (3, 250), (3, 1000), (4, -8388608), (4, 8388607), (None, 77)] + [(random.choice([0, 1, 2, 3, 4, None]), random.randrange(-32768, 65536)) for _ in range(1500)]; X = scale(ms, raws); e = judge(ms, raws, X); ck("scale: 128 is %.1f atm; 1,511 numbers by 5 meanings as by the exact sums" % ((X[0][0] & 0xFFFFFF) / 10), not e and X[0][0] & 0xFFFFFF == 493, e)
odd = []
for _ in range(25):
    q = []
    while len(q) < 8:
        m = random.choice([dict(raw=sorted(random.sample(range(-32768, 65536), 2)), real=[round(random.uniform(-1, 1) * 10 ** random.randrange(-2, 5), 3) for _ in range(2)], places=random.randrange(4)), dict(times=round(random.uniform(-5, 5), 4) or 1, add=random.randrange(-999, 999), places=random.randrange(4))])
        try: B.constants(m); q.append(m)
        except U.No: pass
    raws = [(random.randrange(8), random.choice([random.randrange(-32768, 65536), random.randrange(-8388608, 8388608)])) for _ in range(300)]; e = judge(q, raws, scale(q, raws)); odd += [e] if e else []
ck("scale: 200 meanings at random, 7,500 numbers, those that do not fit stay at the end and say so", not odd, odd)
raws = [(random.randrange(5), random.randrange(-32768, 65536)) for _ in range(300)]
for n, c in (("the sign of the slope forgotten", ("h[23] ^ NEG[i]", "h[23]")), ("one shift too few", ("if (s == 0) st <= END", "if (s <= 1) st <= END"))): ck("   noticed: " + n, judge(ms, raws, scale(ms, raws, c)) != "")
def taps(every, change=None):
    X = run(HEAD + "integer t = 0; reg [2:0] p = 0; reg [95:0] w = 0; always @(posedge clk) if (!rst) begin t <= t + 1; p <= t < 20000 ? {t %% 97 == 0, t %% 50 < 6, t %% 1000 == 3} : 3'd0; w <= {8'h20, t[23:0], t[3:0], 4'h1, t[23:0], 8'h00, t[23:0]}; end\nwire v; wire [3:0] at; wire [31:0] q; wire [15:0] lost; reg [2:0] c = 0; always @(posedge clk) c <= c + 1; wf_taps_v1 #(.N(3), .EVERY({32'd0, 32'd%d, 32'd0})) f (.clk(clk), .rst(rst), .p(p), .w(w), .qv(v), .at(at), .q(q), .qr(c == 0), .n_lost(lost)); always @(posedge clk) if (!rst) begin if (p[0]) $display(\"in 0 %%h\", w[31:0]); if (p[1]) $display(\"in 1 %%h\", w[63:32]); if (p[2]) $display(\"in 2 %%h\", w[95:64]); if (v && c == 0) $display(\"out %%0d %%h\", at, q); end initial #260000 begin $display(\"lost %%0d 0\", lost); $finish; end endmodule" % every, [R + "wf_taps_v1.v", J], change)
    I = {i: [b for k, a, b in X if k == "in" and a == str(i)] for i in range(3)}; O = {i: [b for k, a, b in X if k == "out" and a == str(i)] for i in range(3)}; return I, O, int(X[-1][1])
I, O, lost = taps(0); n = sum(map(len, I.values())) - sum(map(len, O.values())); ck("taps: too much on purpose: %d of %d lost, and that is what it says" % (n, sum(map(len, I.values()))), n == lost > 0 and all(set(O[i]) <= set(I[i]) and O[i] == sorted(O[i], key=I[i].index) for i in O), (n, lost))
I, O, lost = taps(5000); ck("taps: one word of a channel in 5,000 clocks: %d of %d at that place, all of the others" % (len(O[1]), len(I[1])), lost == 0 and O[0] == I[0] and O[2] == I[2] and 4 * 16 <= len(O[1]) <= 5 * 16 + 16, (len(O[1]), lost))
def newest(busy, every=0, change=None):
    """words of 5 names, 4 of them wanted, the name 7C in two groups; the line takes one every BUSY clocks"""
    X = run(HEAD + "integer t = 0; reg v = 0; reg [31:0] w = 0; always @(posedge clk) if (!rst) begin t <= t + 1; v <= t < 60000 && ($random(seed) & 63) == 0; case ($random(seed) & 7) 0: w <= {8'hC7, t[23:0]}; 1: w <= {8'hC4, t[23:0]}; 2: w <= {8'h04, t[23:0]}; 3: w <= {8'h1F, t[23:0]}; default: w <= {8'h24, t[23:0]}; endcase if (v) $display(\"in %%h\", w); end\nwire qv; wire [31:0] q; wire [15:0] over; integer b = 0; wire qr = (b == 0); always @(posedge clk) if (rst) b <= 0; else if (qv && qr) begin b <= %d; $display(\"out %%h %%0d\", q, t); end else if (b != 0) b <= b - 1; wf_newest_v1 #(.M(4), .NAME({8'hF1, 8'h40, 8'h4C, 8'h7C}), .EVERY(%d)) f (.clk(clk), .rst(rst), .v(v), .w(w), .qv(qv), .q(q), .qr(qr), .n_over(over)); initial #650000 begin $display(\"over %%0d\", over); $finish; end endmodule" % (busy, every), [R + "wf_newest_v1.v"], change)
    names = {0xC7: 0, 0xC4: 1, 0x04: 2, 0x1F: 3}; came = {i: [] for i in range(4)}; went = {i: [] for i in range(4)}; old = 0; seen = 0
    for x in X:
        if x[0] == "in": n = names.get(int(x[1][:2], 16)); n is not None and came[n].append(int(x[1][2:], 16))
        elif x[0] == "out":
            i = int(x[1][0], 16); u = int(x[1][2:], 16); seen += 1
            if x[1][1] != "0" or i > 3 or u not in came[i][-2:]: old += 1                       # the word it holds ready may be one older than the newest
            else: went[i].append((u, int(x[2])))
        else: over = int(x[1])
    return old, came, went, over
o, c, w, v = newest(0); ck("newest: a fast line gets every word of its names once, and no other", o == 0 and v == 0 and all([u for u, _ in w[i]] == c[i] and len(c[i]) > 80 for i in c), (o, v, [(len(c[i]), len(w[i])) for i in c]))
o, c, w, v = newest(400); ck("newest: a slow line gets the newest, each name in its turn, and the rest is counted: %d sent, %d replaced" % (sum(map(len, w.values())), v), o == 0 and v == sum(len(c[i]) - len(w[i]) for i in c) and all(w[i] and w[i][-1][0] == c[i][-1] for i in c) and max(map(len, w.values())) - min(map(len, w.values())) < 4, (o, v, [(len(c[i]), len(w[i])) for i in c]))
o, c, w, v = newest(3, 10000); ck("newest: each name once in 10,000 clocks: %s in 60,000" % [len(x) for x in w.values()], o == 0 and all(6 <= len(x) <= 7 for x in w.values()))
ck("   noticed: a word that is sent and stays there", newest(3, 0, ("else if (go && i == k) fresh[k] <= 1'b0", "else if (0) fresh[k] <= 1'b0"))[1:3] != newest(3)[1:3])
shutil.rmtree(T); print("BLOCKS, PARTS", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
