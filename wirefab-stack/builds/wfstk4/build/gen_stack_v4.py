#!/usr/bin/env python3
"""gen_stack_v4.py SPEC.json OUTDIR: gen_stack_v3.py (build wfstk3) with a SPLITTER at the entrance.
New in SPEC:
  "copies": [{"group", "channel", "also": [{"group", "channel"}, ...]}, ...]   a word with this name also goes to these names; 16 lines (one for each "also") in all
Which names can be copied: those of units on lines in (also on their way to the S-Core), answers of the S-Core, and any other for words of the PC. A copy has a name of its own, which nothing else may have; it is not copied again. Nothing that comes from the S-Core may go to the S-Core again (that would make a circle), and a reading of a line may not be copied to the S-Core in this version.
"routes" are written for the names of the copies too.
JTAG: as gen_stack_v3; 'T' 5 = register 3 is the table of the splitter. It can be changed while the chip runs ('T' 5, write, 'T' 7)."""
import copy, inspect, json, os, re, sys, textwrap
H = os.path.dirname(os.path.abspath(__file__)); X = os.path.normpath(os.path.join(H, "../../../..")); sys.path.insert(0, os.path.join(H, "../../wfstk3/build"))
import gen_stack_v3 as S3, gen_stack_v2 as S2, gen_stack_v1 as V1
from gen_stack_v3 import Wrong, need, sub, G, JOBS
LINES = 16
# the parent numbers the names that the lines in give; the copies are numbered behind them (the test knows a copy as a channel of its own)
def changed(cls, a, b):
    """the __init__ of a proven class with one line changed; the file itself stays as it is"""
    f = cls.__init__; g = dict(sys.modules[f.__module__].__dict__); exec(sub(textwrap.dedent(inspect.getsource(f)), a, b), g); return g["__init__"]
_init2 = changed(S2.Stack, "    need(len(s.names) <= 16", "    L['named'] = []\n    for n in c.get('named', []): need(n not in s.no, 'the name %s is used twice' % (n,)); s.no[n] = len(s.names); L['named'].append(len(s.names)); s.names.append(n)\n    need(len(s.names) <= 16")
_design = next(k for k in G.Design.__mro__ if "chans = {}" in inspect.getsource(k.__init__)); _initd = changed(_design, "chans = {}", "chans = {x: 'the splitter' for x in spec.get('named', [])}")
class Stack(S3.Stack):
    def __init__(s, spec):
        sc = spec.get("score") or {"group": None, "jobs": []}; g = sc["group"]; tup = lambda q: (q["group"], q["channel"]); ans = {(g, j["channel"]): tup(j["answer"]) if j.get("answer") else None for j in sc["jobs"]}
        first = [(u["group"], u["channel"]) for l in spec["in"] for u in l["units"]]; line = set(first) | {ans[n] for n in first if ans.get(n)}; own = line | {a for a in ans.values() if a}; s.copies = {}; to = []
        for a in ans.values(): need(a is None or a[0] != g, "an answer of the S-Core can not go to the S-Core again")
        for q in spec.get("copies", []):
            n = tup(q); need(n not in s.copies, "the copies of %s are given twice" % (n,)); s.copies[n] = [tup(x) for x in q["also"]]
            for m in s.copies[n]:
                need(0 <= m[0] < 16 and 0 <= m[1] < 16 and 0 <= n[0] < 16 and 0 <= n[1] < 16, "group and channel are 0 to 15"); need(m not in to and m not in own, "the name %s of a copy is used twice" % (m,)); to.append(m)
                need(m[0] != g or g is None or n not in line, "copy of %s: a reading of a line can not be copied to the S-Core in this version" % (n,)); need(m[0] != g or g is None or m in ans, "copy of %s: the S-Core has no job for channel %d" % (n, m[1]))
                need(m[0] != g or g is None or n not in [a for a in ans.values() if a], "copy of %s: what comes from the S-Core can not go to it again" % (n,))
        need(not set(to) & set(s.copies), "a copy is not copied again: %s" % sorted(set(to) & set(s.copies))); need(len(to) <= LINES, "%d copies; the table has %d lines" % (len(to), LINES))
        c = dict(spec); c["named"] = [m for n in s.copies if n in line for m in s.copies[n]]; old = S2.Stack.__init__, _design.__init__; S2.Stack.__init__ = _init2; _design.__init__ = _initd
        try: S3.Stack.__init__(s, c)
        finally: S2.Stack.__init__, _design.__init__ = old
        s.c = spec; s.lines = [(n, m) for n in s.copies for m in s.copies[n]]
    @staticmethod
    def entry(n, m): return 1 << 31 | n[0] << 12 | n[1] << 8 | m[0] << 4 | m[1]
    def top(s, grids):
        t = S3.Stack.top(s, grids); N = len(grids)
        t = sub(t, "gen_stack_v3.py (from the text of gen_stack_v2.py): S-Core and explorable memory added;", "gen_stack_v4.py (from the text of gen_stack_v3.py): S-Core, explorable memory and splitter;")
        # two queues at the entrance: answers of the S-Core (and their copies) have their own and go first, also while the S-Core has no room; so nothing waits in a circle (tests/standstill_v2.py)
        i = t.index("    wire ent_v, pc_v;"); j = t.index("    // ---- the lines: a word that arrives"); t = t[:i] + """    wire ent_v, pc_v, ent_r, pc_take; wire [31:0] ent_w, pc_w; wire ar_, br_, awr, bwr, abz, bbz, aroom, broom, av, bv, aover, bover; wire [31:0] awd, bwd, aq, bq; wire [4:0] apk, bpk; wire [271:0] tab;
    wf_split_table_v1 splits (.clk(clk), .rst(rst), .we(tw && sel == 3'd5), .wa(twa), .wd(twd), .ra(tra), .rd(trd[191:160]), .tab(tab));
    wf_split_v1 splitb (.clk(clk), .rst(rst), .tab(tab), .v(ent_v || pc_v), .w(ent_v ? ent_w : pc_w), .r(br_), .room(broom), .wr(bwr), .wd(bwd), .busy(bbz)); assign ent_r = br_; assign pc_take = br_ && pc_v && !ent_v;
    wf_split_v1 splita (.clk(clk), .rst(rst), .tab(tab), .v(ans_v), .w(ans_w), .r(ar_), .room(aroom), .wr(awr), .wd(awd), .busy(abz)); assign ans_r = ar_;
    reg pick = 0; always @(posedge clk) pick <= av;      // the wirefab says 'taken' one clock after it has looked
    wf_joint_v1 joint0b (.clk(clk), .rst(rst), .wr(bwr), .wd(bwd), .room(broom), .v(bv), .q(bq), .rd(take[0] && !pick), .peak(bpk), .over(bover));
    wf_joint_v1 joint0a (.clk(clk), .rst(rst), .wr(awr), .wd(awd), .room(aroom), .v(av), .q(aq), .rd(take[0] && pick), .peak(apk), .over(aover));
    assign iv[0] = av || (bv && sc_room); assign iw[31:0] = av ? aq : bq; assign room[0] = broom; assign peak[4:0] = bpk > apk ? bpk : apk; assign over[0] = aover || bover;
""" + t[j:]
        t = sub(t, "&& (uv == 0) && !pc_v && !sc_active;", "&& (uv == 0) && !pc_v && !sc_active && !bv && !av && !abz && !bbz;"); t = sub(t, ".lv_on(on[0] && sc_room", ".lv_on(on[0]"); t = sub(t, "    assign trd[191:%d] = 0;" % (32*N), "    assign trd[159:%d] = 0;" % (32*N)); return t
    def files(s): return [f for f in S3.Stack.files(s) if not f.endswith("wf_joint_v2.v")] + [os.path.join(H, "../rtl/wf_split_v1.v")]
def mark(c): return V1.mark(c)
def main():
    try: s = Stack(json.load(open(sys.argv[1])))
    except Wrong as e: print("NOT POSSIBLE: %s" % e); return 1
    o = sys.argv[2]; g = s.write(o)
    for f in s.files(): open(os.path.join(o, os.path.basename(f)), "w").write(open(f).read())
    V1.gather(o); open(os.path.join(o, "mark.txt"), "w").write(s.d.mark.hex() + "\n"); print("%s: %s; all files of the chip are in %s" % (s.name, ", ".join(g), o)); return 0
if __name__ == "__main__": sys.exit(main())
