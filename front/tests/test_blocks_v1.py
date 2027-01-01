#!/usr/bin/env python3
"""test_blocks_v1.py [SECONDS] [--build]: gen_blocks_v1.py: what it refuses; its designs in simulation with the ESP32 sketch, watched by watch_v2.py and by page 2's own reader, each number at a watch against the exact sums; planted faults. --build: also placed for the Tang."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); F = H + "/.."; RW4 = F + "/../bridges/builds/rw4"; sys.path[:0] = [F, RW4 + "/card"]; import gen_lines_v2 as G, gen_blocks_v1 as B, units_v1 as U, use_v1 as P, watch_v2 as W
A = [x for x in sys.argv[1:] if x != "--build"]; S = int(A[0]) if A else 14; bad = 0; D = lambda n: json.load(open(F + "/blocks/%s.json" % n)); T = tempfile.mkdtemp(prefix="blk_")
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-108s %s%s" % (name, "right" if ok else "WRONG ", "" if ok else more), flush=True)
def sim(d, out, change=None, ino=None):
    """builds the simulation of a made folder; ino: another sketch than its own"""
    o = tempfile.mkdtemp(prefix="s_", dir=T); n = d["name"]; [shutil.copy(out + "/rtl/" + f, o) for f in os.listdir(out + "/rtl")]; shutil.copy(out + "/%s_top.v" % n, o); shutil.copy(H + "/lines_main_v2.cpp", o); shutil.copy(H + "/stub/Arduino.h", o); shutil.copy(ino or out + "/esp32/%s_player/%s_player.ino" % (n, n), o + "/sketch.cpp")
    for f, a, b in [change] if change else []: s = open(o + "/" + f).read(); assert s.count(a) == 1, (f, a, s.count(a)); open(o + "/" + f, "w").write(s.replace(a, b))
    L = d["lines"]; w = ["0,0,0", "0,0,0"]
    for i, l in enumerate(L): w[i] = "%d,%s,%s" % (l["baud"], G.PLAY[i]["rx"][2:], G.PLAY[i]["tx"][2:]) if l["protocol"] == "modbus" else "%d,-1,4" % l["baud"]
    asks = lambda i: i < len(L) and L[i]["protocol"] == "modbus"; top = "V%s_top" % n
    hz = G.man_v1.role(G.man_v1.card(d["board"]), "clock")["hz"]; open(o + "/bufg.v", "w").write("module BUFG (input wire I, output wire O); assign O = I; endmodule\n") if "BUFG" in open(out + "/%s_top.v" % n).read() else None; df = ["HZ %d" % hz, "USBCPB ((double)HZ / %d)" % d["report_baud"], "TOP " + top, 'TOPH "%s.h"' % top, "WANT0 " + w[0], "WANT1 " + w[1], "SET1(b) " + ("(d->LINE1_IN = (b))" if len(L) > 1 else "(void)(b)")] + ["OUT%d %s" % (i, "d->LINE%d_OUT" % i if asks(i) else "1") for i in (0, 1)]; open(o + "/conf.h", "w").write("".join("#define %s\n" % x for x in df))
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", n + "_top", "-CFLAGS", "-O2 -I" + o, "-Mdir", o + "/o"] + [o + "/" + f for f in sorted(os.listdir(o)) if f.endswith((".v", ".cpp"))], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-2500:], r.stderr[-1500:]); sys.exit(1)
    return o + "/o/" + top
def lines(exe, t=S, err=0, fault=0): return subprocess.run([exe, str(t), str(err), str(fault)], capture_output=True, text=True).stdout.splitlines()
def judge(d, X):
    w = W.Watch(d)
    for x in X:
        if x[0] == "T": w.line(x[2:])
        elif x[0] == "E": w.esp32(x[2:])
        else: w.odd.append(x)
    return w, w.verdict()
def say(w): return "; ".join("%s %d good, %d refused%s" % (l["name"], j.n["good"], j.n["refused"], ", %d silent" % j.n["none"] if "none" in j.n else ", %d fixes" % j.n["fixes"]) for l, j in zip(w.D["lines"], w.J))
def ofline(R, d, i): return [x for x in R if x.startswith(d["lines"][i]["name"] + ": ")]
# ---- what is refused, and that it says why
def no(name, change, word, base="units_in_card"):
    d = D(base); change(d)
    try: G.make(d, check=True); ck("refused: " + name, False, "was taken")
    except G.No as e: ck("refused: " + name, word in str(e), str(e)); 
    except Exception as e: ck("refused: " + name, False, repr(e))
b = lambda d, n: next(x for x in d["blocks"] if x["name"] == n)
for x in (("a block that is not made", lambda d: d["blocks"].append({"block": "wirefab"}), "not made yet"), ("a circle", lambda d: b(d, "all").update({"in": ["sums", "twice"]}), "a circle"), ("an input from nowhere", lambda d: b(d, "sums").update({"in": "metres"}), "no block 'metres'"), ("a name that does not come in", lambda d: b(d, "sums")["of"].update(unit_9={"times": 1}), "no 'unit_9' comes in"),
          ("one name twice at a join", lambda d: (b(d, "sums")["of"]["unit_1"].pop("as"), b(d, "all").update({"in": ["sums", "speed", "meters"]}), b(d, "twice").update(copies=[{"from": "unit_3", "to": "x"}])), "comes in twice"), ("scaled twice", lambda d: d["blocks"].append({"name": "more", "block": "scale", "in": "all", "of": {"pressure": {"times": 2}}}), "scaled already"), ("a time to be scaled", lambda d: b(d, "speed")["of"].update(gps_time={"times": 2}), "nothing to work out"),
          ("bar into metres", lambda d: b(d, "sums")["of"]["unit_1"].update(show="m"), "can not be turned into"), ("more than 24 bits", lambda d: b(d, "sums")["of"]["unit_1"].update(real=[0, 999999], places=3), "does not fit the word"), ("a further name that is there", lambda d: b(d, "twice")["copies"][0].update(to="unit_2"), "is there already"), ("no line at all", lambda d: d.update(blocks=[x for x in d["blocks"] if x["block"] not in ("modbus", "gps")]), "one or two lines"), ("a misspelt key", lambda d: b(d, "sums").update(fo=1), "fo"),
          ("a watch at nothing", lambda d: d["watch"].append({"at": "nix"}), "no block 'nix'"), ("two values of one name on page 2", lambda d: d["watch"][0].update(names={"pressure": "unit_3"}), "is there already"), ("a wrong line, said as ever", lambda d: b(d, "meters")["readings"][0].update(address=17), "1 to 16"), ("every_ms where channels meet", lambda d: d["watch"][0].update(every_ms=500), "same channel"), ("a join of one", lambda d: b(d, "all").update({"in": ["sums"]}), "2 to 8"), ("a watch of a value that does not pass", lambda d: d["watch"][0].update(only=["unit_1"]), "no 'unit_1' passes"), ("blocks that are no list", lambda d: d.update(blocks="x"), "a list of blocks")): no(*x)
def page2(d, X):
    """every number page 2 takes from the stream: {name: [(raw, number shown)]}"""
    o = tempfile.mkdtemp(dir=T); json.dump(d, open(o + "/design.json", "w")); p = P.Design(o); p.begin(); p.set("", True); O = {}; raw = p.word
    def word(x, w=None):
        raw(x, w); v = p.at.get((x >> 25 & 7, x >> 28) if w is None else (("V", w), (x >> 24 & 15, x >> 28)))
        if v: r = p.val[v["name"]][0]; O.setdefault(v["name"], []).append((r, p.show(v, r)[0]))
    p.word = word; [p.line(x[2:].strip()) for x in X if x[0] == "T"]; p.tidy(); return O, p
def pairs(O, a, b): """the numbers of a and b one by one; b comes a little later, so the last may be missing""" ; n = min(len(O.get(a, [])), len(O.get(b, []))); return list(zip([x[0] for x in O[a][:n]], [x[1] for x in O[b][:n]])) if n and len(O[a]) - n <= 1 else []
made = {n: G.make(D(n), T + "/" + n) for n in ("two_lines_blocks", "units_in_card")}; d1, _, o1 = made["two_lines_blocks"]; d2, _, o2 = made["units_in_card"]
ck("made again from its own design.json it is the same design", all(G.make(json.load(open(T + "/" + n + "/design.json")), check=True)[0]["id"] == x[0]["id"] for n, x in made.items()))
many = copy.deepcopy(D("units_in_card")); many["name"] = "forked"; many["blocks"] = many["blocks"][:2] + [{"name": "sums", "block": "scale", "in": "meters", "of": {"unit_%d" % i: {"raw": [-2000, 2000], "real": [0, 10.0 * i], "unit": "bar", "places": i - 1, "as": "p%d" % i} for i in (1, 2, 3)}}, {"name": "all", "block": "join", "in": ["sums", "meters_too", "gps"]}, {"name": "meters_too", "block": "scale", "in": "meters", "of": {"unit_%d" % i: {"times": -0.5, "places": 1, "as": "q%d" % i} for i in (1, 2, 3, 4)}}]; many["blocks"][2]["of"]["unit_4"] = {"times": 3, "as": "p4"}; many["watch"] = [{"at": "sums", "name": "mid", "every_ms": 3000}, {"at": "all", "name": "end", "only": ["p1", "p2", "p3", "p4", "q1", "q2", "q3", "q4", "gps_speed"]}]; d3, _, o3 = G.make(many, T + "/forked")
with ThreadPoolExecutor(os.cpu_count()) as Q: E1, E2, E3 = Q.map(lambda a: sim(*a), ((d1, o1), (d2, o2), (d3, o3)))
X1, X2, X3 = (lines(e, S) for e in (E1, E2, E3))
w, r = judge(d1, X1); ck("two_lines made of blocks passes the test that the real one passed: " + say(w), not r and w.J[0].n["good"] > 5 * S and getattr(w, "seen", 0) == 0, r[:3])
w, r = judge(d2, X2); ck("units_in_card, its lines: " + say(w), not r, r[:3]); O, p = page2(d2, X2); m = {x["name"]: x for x in d2["blocks"]}
for a, z, k in (("unit_1", "pressure", m["sums"]["of"]["unit_1"]), ("unit_2", "outside", m["sums"]["of"]["unit_2"]), ("gps_speed", "speed_kmh", m["speed"]["of"]["gps_speed"])):
    q = pairs(O, a, z); mm = {x: y for x, y in k.items() if x != "as"}; e = [(x, y) for x, y in q if abs(y - U.shown(U.clean(mm)[0], x)[0]) > 1e-9]; ck("   worked out in the card as page 2 would: %s -> %s, %d numbers, the last %s %s" % (a, z, len(q), q[-1][1] if q else "-", k["show"]), len(q) > (S if a != "gps_speed" else 1) and not e, e[:4] or {n: len(x) for n, x in O.items()})
q = pairs(O, "unit_3", "unit_3_end"); ck("   a reading that is not scaled goes through as it is", len(q) > S and all(x == y for x, y in q)); ck("   the further name carries the same number", [x[1] for x in O["pressure"]][:S] == [x[1] for x in O["pressure_log"]][:S]); ck("   the position stays hidden at a watch too", p.hidden(p.by["gps_latitude_end"]) and not p.hidden(p.by["speed_kmh"]))
w, r = judge(d3, X3); O, p = page2(d3, X3); ck("one line to two blocks and together again: " + say(w), not r and all(len(q) > S / 2 and all(abs(y - U.shown(U.clean({k: v for k, v in b(d3, "sums")["of"]["unit_%d" % i].items() if k != "as"})[0], x)[0]) < 1e-9 for x, y in q) for i in (1, 2, 3, 4) for q in [pairs(O, "unit_%d" % i, "p%d_end" % i)]) and all(len(pairs(O, "unit_%d" % i, "q%d" % i)) > S / 2 and all(abs(y + x / 2) < 1e-9 for x, y in pairs(O, "unit_%d" % i, "q%d" % i)) for i in (1, 2, 3, 4)), (r[:3], {n: len(x) for n, x in O.items()}))
n = [len(O.get("p%d_mid" % i, O.get("p%d" % i, []))) for i in (1, 2, 3, 4)]; names = [q["name"] for x in d3["watch"] for q in x.get("words", [])]; ck("   watched every 3 s only: %s in %d s" % (n, S), all(S / 3 - 2 <= k <= S / 3 + 2 for k in n), names)
ck("   of what passes only what was picked is sent", "gps_speed_end" in O and not any(x.startswith("gps_") and x.endswith("_end") and x != "gps_speed_end" for x in O) and not any(x[:2] == "T " and re.match(r"V1[0-7]6", x[2:]) and x[4] != "2" for x in X3), sorted(O))
bad3 = lambda f, a, c, e, d, o: judge(d, lines(sim(d, o, (f, a, c)), S))
x = sim(d2, o2, ("units_in_card_top.v", "32'd2649251971", "32'd2649200000")); O, p = page2(d2, lines(x, S)); ck("noticed: a wrong number in the scale", any(abs(y - U.shown(U.clean({k: v for k, v in m["sums"]["of"]["unit_1"].items() if k != "as"})[0], r_)[0]) > 1e-9 for r_, y in pairs(O, "unit_1", "pressure")))
w, r = judge(d1, lines(sim(d1, o1, ("wf_taps_v1.v", "assign q = h[32*sel +: 32];", "assign q = h[32*sel +: 32] ^ (sel == 0);")), S)); ck("noticed: a word changed on its way to the report", bool(r))
if "--build" in sys.argv:
    made["forked"] = (d3, 0, o3)
    for n, x in made.items(): r = subprocess.run(["bash", x[2] + "/build.sh"], capture_output=True, text=True); ck("%s for the Tang: %s" % (n, " ".join(re.findall(r"LUT4: *\d+/ *\d+ +\d+%|[\d.]+ MHz \(PASS[^)]*\)", r.stdout))), r.returncode == 0 and "made: out/" in r.stdout, r.stdout[-300:] + r.stderr[-300:])
shutil.rmtree(T, ignore_errors=True); print("FRONT, BLOCKS", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
