#!/usr/bin/env python3
"""test_frame_v1.py: the two blocks that follow a description, in_frame_v1 and out_frame_v1, against the model library_v1.Frame (Icarus Verilog).
  test_frame_v1.py                 the known parts; Modbus and PSNS also against the hand-made blocks that ran on the card; 60 protocols invented at random; copies broken on purpose
  test_frame_v1.py NAME|FILE.json  one part of the library; the result is noted in it"""
import os, random, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import library_v1 as L
BL = lambda f: os.path.join(HERE, "blocks", f)
def edges(F, r):
    e = [0, 1, -1, 9, 10, -10, 99, 100, 127, 128, -128, -129, 255, 256, 32767, 32768, -32768, -32769, 65535, 65536, 999999, 1000000, (1 << 23) - 1, -1 << 23] + [r.randrange(-1 << 23, 1 << 23) for _ in range(12)] + [r.randrange(-300, 300) for _ in range(8)]
    return e
def stimulus(F, seed, n):
    """-> lines, what must come: [("W", entry, value) | ("X", why) | ("J", entry)], bytes out [(frame or None, ident)]"""
    r = random.Random(seed); S = []; want = []; outs = []; top = 2047 if F.text or F.ab == 2 else 255; tab = r.sample(range(min(top, 40) + 1) if r.random() < .5 else range(top + 1), 16) if F.a else [0] + [None] * 15; last = {}; ctr = {}
    for i, a in enumerate(tab): S.append("t %d %d" % (i, 0 if a is None else 1 << 11 | a))
    def feed(b):
        S.extend("b %02x" % x for x in b); S.append("q")
        for m in F.read(bytes(b)):
            if m[0] == "bad": want.append(("X", m[1])); continue
            _, a, v, c, _ = m
            if a not in tab: want.append(("X", 3)); continue
            i = tab.index(a)
            if F.c:
                if i in last and c != (last[i] + 1) & (1 << 8 * F.cb) - 1: want.append(("J", i))
                last[i] = c
            want.append(("X", 5) if v is None else ("W", i, v))
    def good(v=None):
        a = r.choice([x for x in tab if x is not None]); ctr[a] = ctr.get(a, r.randrange(65536)) + 1; v = r.choice(E) if v is None else v
        while not F.fits(v): v = r.choice(E)
        return F.build(a, v, ctr[a])
    E = edges(F, r)
    for e in F.d.get("examples", []): feed(e["text"].encode("latin1") if "text" in e else bytes.fromhex(e["hex"]))
    for v in E:
        if F.fits(v): feed(good(v))
    if F.c:                                                                       # the counter going round
        a = next(x for x in tab if x is not None)
        for q in range((1 << 8 * F.cb) - 3, (1 << 8 * F.cb) + 3): feed(F.build(a, 1, q))
    for _ in range(n):
        k = r.randrange(13); g = bytearray(good())
        if k < 3: g[r.randrange(len(g))] ^= 1 << r.randrange(8)
        elif k == 3: g = g[:r.randrange(1, len(g))]
        elif k == 4: g = bytearray(r.randrange(256) for _ in range(r.randrange(1, 30)))
        elif k == 5: g = g + good() + good()
        elif k == 6: g = g[:r.randrange(1, len(g))] + good()
        elif k == 7: g = bytearray(F.build(r.randrange(top + 1), r.choice(E), 5, True))
        elif k == 8 and F.text: g = bytearray(F.build(r.choice([1, 2047, 2048, 9999, 12345]), r.choice([8388607, 8388608, -8388608, -8388609, 9999999, 10000000, 123456789]), 0, True))
        elif k == 8: g = bytearray(F.build(tab[0] or 0, r.choice([1 << 23, -(1 << 23) - 1, (1 << 31) - 1, -1 << 31, 1 << 24]), 7, True))
        elif k == 9 and F.mark is not None: g = bytearray([F.mark]) + g
        elif k == 10: g = bytearray(r.randrange(256) for _ in range(3)) + g
        elif k == 11: del g[r.randrange(len(g))]                                    # a byte missing, or twice
        elif k == 12: i = r.randrange(len(g)); g[i:i] = g[i:i + 1]
        if g: feed(g)
    for _ in range(40): a, v, q = r.randrange(top + 1) if F.a else 0, r.choice(E), r.randrange(65536); outs.append((F.build(a, v, q), a)); S.append("o %d %d %d" % (v & 0xFFFFFF, a, q))
    return S, want, outs
def run(F, S, eng=None, hand=None):
    with tempfile.TemporaryDirectory() as d:
        open(d + "/stim.txt", "w").write("\n".join(S) + "\n"); f = [BL("in_frame_v1.v"), BL("out_frame_v1.v")]
        for i, x in enumerate(eng or []): open(d + "/e%d.v" % i, "w").write(x); f[i] = d + "/e%d.v" % i
        o = ["-DPARAMS_IN=" + F.params(), "-DPARAMS_OUT=" + F.params(True)] + (["-DHAND=" + hand[0], "-DHTAB=" + hand[1]] + [BL(x) for x in hand[2]] if hand else [])
        p = subprocess.run(["iverilog", "-g2012", "-o", d + "/t"] + o + [os.path.join(HERE, "tests/tb_frame_v1.v")] + f, capture_output=True, text=True)
        if p.returncode: raise SystemExit("does not compile:\n" + p.stderr[:800])
        try: return subprocess.run(["vvp", d + "/t"], cwd=d, capture_output=True, text=True, timeout=60).stdout.split("\n")
        except subprocess.TimeoutExpired: return []
def compare(F, S, want, outs, lines):
    if not any(l.startswith("E") for l in lines): return "it hung"
    got = [(l[0],) + tuple(int(x) for x in l.split()[1:]) for l in lines if l[:2] in ("W ", "X ", "J ")]; srt = lambda x: x
    for i, (a, b) in enumerate(zip(got + [None], want + [None])):
        if a != b: return "reading %d: %s, wanted %s" % (i, a, b)
    fr = []; cur = b""
    for l in lines:
        if l[:2] in ("B ", "L "):
            cur += bytes([int(l[2:], 16)])
            if l[0] == "L": fr.append(cur); cur = b""
        elif l[:2] == "N ": fr.append(int(l[2:]))
    for i, (g, (b, a)) in enumerate(zip(fr + [None] * len(outs), outs)):
        if g != (b if b is not None else a & 15): return "writing %d: %r, wanted %r" % (i, g, b)
    return "too many written" if len(fr) != len(outs) else "a pause too short" if not lines[[l[:1] for l in lines].index("E")].endswith(" 0") else "PASS"
def test(F, seed=1, n=120, eng=None): S, w, o = stimulus(F, seed, n); return compare(F, S, w, o, run(F, S, eng)), S, w
def invent(k):
    """a protocol nobody made by hand"""
    r = random.Random(k); o = lambda: r.choice(["high first", "low first"]); hx = lambda n: " ".join("%02x" % r.randrange(256) for _ in range(n)); d = {"name": "invented_%d" % k, "form": r.choice(["binary", "binary", "text"]), "silence": 3.5}
    def check(): c = r.choice(["xor", "sum", "crc16_low_first", "crc16_high_first", "none"]); return None if c == "none" else dict({"is": "check", "kind": c, "start": r.choice([0, 255 if c in ("xor", "sum") else 65535]), "xor": r.choice([0, 255 if c in ("xor", "sum") else 65535]), "order": o()}, **({"poly": r.choice([0xA001, 0x8408] if c == "crc16_low_first" else [0x1021, 0x8005])} if "crc" in c else {}))
    c = check()
    if d["form"] == "binary":
        n = r.randrange(1, 5); F = [{"is": "value", "bytes": n, "order": o(), "signed": r.random() < .6}]
        if r.random() < .85: F.append({"is": "address", "bytes": r.choice([1, 1, 2]), "order": o()})
        if r.random() < .4: F.append({"is": "counter", "bytes": r.choice([1, 2]), "order": o()})
        if r.random() < .4: F.append({"is": "any", "bytes": r.randrange(1, 4), "send": r.randrange(256)})
        if r.random() < .4: F.append({"is": "fixed", "hex": hx(r.randrange(1, 3))})
        r.shuffle(F); F = ([{"is": "fixed", "hex": hx(r.randrange(1, 4))}] if r.random() < .7 else []) + F
        if c: a = r.randrange(1, len(F) + 1); c["covers"] = [a, r.randrange(a, len(F) + 1)] if r.random() < .5 else [1, len(F)]; F.append(c)
        if r.random() < .3: F.append({"is": "fixed", "hex": hx(r.randrange(1, 3))})
    else:
        A = [{"is": "value", "places": r.choice([0, 0, 1, 2, 3, 6])}] + ([{"is": "address"}] if r.random() < .8 else []); r.shuffle(A); F = [{"is": "fixed", "text": r.choice("$#!:>@")}] + ([{"is": "fixed", "text": r.choice(["T", "PSNS,", "val=", "id "])}] if r.random() < .7 else [])
        for i, x in enumerate(A): F += [x, {"is": "fixed", "text": r.choice([",", ";", " ", "/", "kg,", " V "])}]
        if c: c.pop("order"); c["covers"] = [r.randrange(1, 3), len(F)]; F.append(c)
        F.append({"is": "fixed", "text": r.choice(["\r\n", "\n", "\r", "%"])})
    d["frame"] = F; return d
def main():
    a = [x for x in sys.argv[1:] if x[0] != "-"]; bad = 0
    if a:
        d = L.load(a[0]); F = L.Frame(d); e = F.examples()
        if e: print("NOT TESTED, the examples do not come out right:\n" + e); return 1
        res = [test(F, s, 300)[0] for s in (1, 2, 3)]; r = next((x for x in res if x != "PASS"), "PASS"); print("%s: %s" % (F.name, r))
        if not a[0].endswith(".json"): L.note(F.name, "simulation", "PASS" if r == "PASS" else "FAILED", "the two blocks alone against the model, 3 x 300 messages, many damaged" + ("" if r == "PASS" else ": " + r))
        return r != "PASS"
    for n in sorted(f[:-5] for f in os.listdir(L.KNOWN) if f.endswith(".json")): F = L.Frame(L.load(n)); r = test(F, 1, 300)[0]; print("known part %-20s %s" % (n, r)); bad += r != "PASS"
    # the same traffic into a hand-made block that ran on the card
    for n, hand, ent in (("modbus_fn3_4byte", ("in_modbus_v1", "12'd1", ["wf_modbus_rx_v2.v", "in_modbus_v1.v"]), lambda i: i + 1), ("psns_text", ("in_nmea_v1", "12'd0", ["in_nmea_v1.v"]), lambda i: i)):
        F = L.Frame(L.load(n)); S, w, o = stimulus(F, 5, 1500); S = ["t %d %d" % (i, 1 << 11 | ent(i)) for i in range(16)] + S[16:]; r = random.Random(3); T = []
        for _ in range(1500):
            g = bytearray(F.build(ent(r.randrange(16)), r.randrange(-1 << 23, 1 << 23)));
            if r.random() < .5: g[r.randrange(len(g))] ^= 1 << r.randrange(8)
            if r.random() < .1: g = g[:r.randrange(1, len(g))]
            T += ["b %02x" % x for x in g] + ["q"]
        def both(traffic): l = run(F, S[:16] + traffic, None, hand); return [x[2:] for x in l if x[:2] == "W "], [x[2:] for x in l if x[:2] == "H "]
        A, H = both(T); same = A == H and len(A) > 500; print("%-18s against %-13s that ran on the card, one message at a time: %d and %d readings, %s" % (n, hand[0], len(A), len(H), "all the same" if same else "NOT THE SAME")); bad += not same
        # messages without a pause after a damaged one: each block may only take readings that are really there
        A, H = both([x for x in S[16:] if x[0] in "bq"]); bursts = " ".join(x[2:] if x[0] == "b" else "|" for x in S[16:] if x[0] in "bq").split("|"); real = ["%d %d" % (m[1] - ent(0), m[2]) for b in bursts for m in F.read(bytes.fromhex(b)) if m[0] == "msg" and m[2] is not None and 0 <= m[1] - ent(0) < 16]
        it = iter(A); sub = all(x in it for x in H); print("%-18s   several in a row, some damaged: %d really there, the new block takes %d, the hand-made one %d, all of them among those: %s" % ("", len(real), len(A), len(H), "yes" if sub and A == real else "NO")); bad += not (sub and A == real)
    kinds = {}
    for k in range(1, 61):
        F = L.Frame(invent(k)); r, S, w = test(F, k, 150); bad += r != "PASS"; kinds[(F.d["form"], F.kind)] = kinds.get((F.d["form"], F.kind), 0) + 1
        if r != "PASS": print("invented %d %s: %s\n   %s" % (k, "text" if F.text else "binary", r, F.d["frame"]))
    print("60 invented protocols: %s   (%s)" % ("PASS" if not bad else "see above", ", ".join("%s %s %d" % (a, b, n) for (a, b), n in sorted(kinds.items()))))
    I, O = open(BL("in_frame_v1.v")).read(), open(BL("out_frame_v1.v")).read(); T = [L.Frame(invent(k)) for k in range(1, 61)]
    for name, w, x, y in [("IN: check not looked at", 0, "if (!ck_ok)", "if (0)"), ("IN: unknown address taken", 0, "else if (!hit)", "else if (0)"), ("IN: large value cut", 0, "if (big) begin", "if (0) begin"), ("IN: always signed", 0, "SIGNED && !TEXT", "!TEXT"), ("IN: digits after the point not counted", 0, "(pt0 && np0 == PLACES);", "pt0;"), ("IN: no new start at a mark", 0, "(!act || UNIQ)", "!act"),
            ("IN: a mark at the place of an error is missed", 0, "if (mark) begin act <= 1;", "if (0) begin act <= 1;"), ("IN: old number not cleared", 0, "nd <= n0 + 4'd1; end\n                        4'd7", "nd <= 4'd1; end\n                        4'd7"), ("IN: jump of an 8-bit counter compared in 16 bits", 0, "& cm) != 0", ") != 0"), ("IN: silence does not end a message", 0, "quiet == GAP - 24'd1", "0"),
            ("OUT: value not fitted", 1, "if (!fits)", "if (0)"), ("OUT: point missing", 1, "dk == PLACES) point <= 1;", "0) point <= 1;"), ("OUT: leading zero before the point missing", 1, "top = (op == 4'd7) ? PLACES : 0;", "top = 0;"), ("OUT: check over everything", 1, "if (s[11]) ck", "if (1) ck"), ("OUT: end value of the check not used", 1, "ck ^ XOROUT", "ck"), ("OUT: no pause", 1, "q <= PAUSE", "q <= 0"), ("OUT: old check kept", 1, "ck <= INIT; p", "p")]:
        s = [I, O]; assert s[w].count(x) == 1, name; s[w] = s[w].replace(x, y); r = next((q for k, F in enumerate(T) for q in [test(F, k + 1, 60, s)[0]] if q != "PASS"), "PASS"); print("broken: %-52s %s" % (name, "caught (%s)" % r[:90] if r != "PASS" else "NOT CAUGHT"), flush=True); bad += r == "PASS"
    print("FRAME BLOCKS %s" % ("PASS" if not bad else "FAIL: %d" % bad)); return bad != 0
if __name__ == "__main__": sys.exit(main())
