#!/usr/bin/env python3
"""wfstk_card_v1.py [CONFIG.json] [--n N]: test of joined wirefabs (build wfstk1) on the Kintex card; tests/chip_sim_v1.py runs the same script against the whole chip in simulation.
Run (Alan's machine), with the bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk1/card/wfstk_card_v1.py
A word is {channel(4), group(4), value(24)}. The group says which out of the first wirefab, or which further wirefab; the channel says which out of that one."""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), "")
for p in (os.path.join(CORE, "wirefab", "tang"), CORE, os.path.join(HERE, "..", "build")): sys.path.insert(0, p)
import gen_stack_v1 as GS
class Fail(Exception): pass
def say(s): print(s, flush=True)
def ent(s, port, dst): return s << 8 | port << 18 | dst | 1 << 31
class Shared:
    def __init__(s, sc): s.sc = sc; s.ir = None
class View:
    def __init__(s, sh, ir): s.sh, s.ir = sh, ir
    def scan(s, w, v):
        if s.sh.ir != s.ir: s.sh.sc.cmd("irscan %s 0x%02x" % (s.sh.sc.tap, s.ir)); s.sh.ir = s.ir
        return s.sh.sc.scan(w, v)
    def close(s): pass
class Chip:
    LONG = 3                                                                     # seconds without a new word before it gives up
    PAUSE = 0.02                                                                 # longest wait for a byte in one look at the link
    def __init__(s, cfg):
        import jtagport_v3 as jp
        s.c = cfg; sc = jp.FastOpenOcdScanner("jtag"); s.sc = sc; sh = Shared(sc); s.g, s.t, s.p = (jp.JtagSerial("jtag", timeout=2, scanner=View(sh, ir)) for ir in (0x03, 0x22, 0x23)); s.rec = []; s.st = None; s.v = None; s.buf = b""
        for x in (s.g, s.t, s.p): x.reset_input_buffer()
        s.p.timeout = s.PAUSE
        while s.p.read(64): pass
        s.buf = b""; s.put(b"E\0V"); s.wait(lambda: s.v)
        if s.v[:8] != GS.mark(cfg): raise Fail("the card holds another chip than this configuration (mark %s, wanted %s)" % (s.v[:8].hex(), GS.mark(cfg).hex()))
    def put(s, b): s.p.write(b); s.p.flush()
    def poll(s):
        s.p.timeout = s.PAUSE; s.buf += s.p.read(1) + s.p.read(s.p.in_waiting)
        while len(s.buf) >= 12:
            f, s.buf = s.buf[:12], s.buf[12:]
            if f[:1] == b"O": s.rec.append((f[1], f[2], f[3], int.from_bytes(f[4:8], "big"), int.from_bytes(f[8:], "big")))
            elif f[:1] == b"S": s.st = dict(waiting=int.from_bytes(f[1:3], "big"), lost_in=int.from_bytes(f[3:5], "big"), flags=f[5], peak=f[6], held=int.from_bytes(f[7:11], "big"))
            elif f[:1] == b"V": s.v = f[1:]
            else: raise Fail("the reply is out of step: %s" % f.hex())
    def wait(s, f, t=30.0):
        t0 = time.time()
        while not f():
            if time.time() - t0 > t: raise Fail("no answer in %d s" % t)
            s.poll()
        return f()
    def words(s, n):
        """until n words are out; gives up when none has come for LONG seconds"""
        t0 = time.time(); m = len(s.rec)
        while len(s.rec) < n:
            s.poll()
            if len(s.rec) != m: m = len(s.rec); t0 = time.time()
            if time.time() - t0 > s.LONG: raise Fail("%d of %d words came out, then none for %s s; status %r" % (m, n, s.LONG, s.status()))
    def status(s): s.st = None; s.put(b"S"); return s.wait(lambda: s.st)
    def ask(s, x, b, n):
        x.timeout = 5; x.write(b); x.flush(); r = x.read(n)
        if len(r) != n: raise Fail("no full answer to %r (%r)" % (b[:1], r))
        return r
    def w(s, a, d):
        r = s.ask(s.g, b"W" + bytes([a]) + d.to_bytes(4, "big"), 1)
        if r != b"w" and r != b"W": raise Fail("RAM write: %r" % r)
    def page(s, p): assert s.ask(s.g, bytes([0x4F, p]), 2) == bytes([0x4F, p])
    def table(s, i, v):
        s.ask(s.t, b"W" + bytes([i]) + v.to_bytes(4, "little"), 2); r = s.ask(s.t, b"R" + bytes([i]), 6)
        if int.from_bytes(r[2:], "little") != v: raise Fail("table word %d reads back wrong" % i)
    def setup(s):
        s.put(b"E\0")
        for k, st in enumerate(s.c["stages"]):
            s.put(b"T" + bytes([k])); s.g.reset_input_buffer(); r = s.ask(s.g, b"V", 5)
            if r[:1] != b"V": raise Fail("stage %d does not answer" % k)
            din, dout = st["ports2"]; s.page(0); s.w(0xC0, 0x1F); s.w(0xC1, 0); s.w(0x34, ent(0, 2, din)); s.w(0x35, ent(dout, 2, st["key"])); s.w(0x37, ent(dout, 6, 0))
            for i in range(32): s.w(0x40 + 4 * i, 0)
            s.page(1); [s.w(c, (0x110 + i) << 16) for i, c in enumerate(st["sinks"])]; s.page(0); [s.table(i, i << 16) for i in range(16)]
        s.on = (1 << len(s.c["stages"])) - 1; s.put(b"E" + bytes([s.on]))
def where(c, word):
    """the model: stage and sink cell of a word"""
    ch, g = word >> 28, word >> 24 & 15; st = c["stages"][0]; cell = st["sinks"][g]; j = st["joints"].get(str(cell)); return (0, cell) if j is None else (j, c["stages"][j]["sinks"][ch])
def run(k, words, bad=(), full=False):
    """full: all words (500 at most) are loaded before the entrance opens, so that no pause of the PC is in the measured pace. Sends the words and checks every one: right wirefab, right out, unchanged, in order at its out; returns the records"""
    k.rec = []; want = {}; [want.setdefault(where(k.c, w), []).append(w) for w in words if w not in bad]
    if full: assert len(words) <= 500; k.put(b"E\0")
    for i in range(0, len(words), 100):
        if i >= 300 and not full: k.words(i - 300)
        k.put(b"".join(b"D" + w.to_bytes(4, "big") for w in words[i:i + 100]))
    if full: k.put(b"E" + bytes([k.on]))
    k.words(len(words)); got = {}; [got.setdefault((s, c), []).append(w) for s, c, f, w, t in k.rec if not f & 1]; lost = sorted(w for s, c, f, w, t in k.rec if f & 1)
    if lost != sorted(bad): raise Fail("reported as not delivered: %s, expected %s" % ([hex(x) for x in lost], [hex(x) for x in bad]))
    for p in sorted(set(want) | set(got)):
        if want.get(p) != got.get(p): raise Fail("wirefab %d, out %d: %s, wanted %s" % (p[0], p[1], [hex(x) for x in got.get(p, [])][:6], [hex(x) for x in want.get(p, [])][:6]))
    s = k.status()
    if s["waiting"] or s["lost_in"] or s["flags"]: raise Fail("status %r" % s)
    return k.rec
def speed(rec): t = [r[4] for r in rec]; return (t[-1] - t[len(t) // 4]) / (len(t) - 1 - len(t) // 4)     # clocks a word, once the way is full
def main(argv):
    f = [a for a in argv if a.endswith(".json")]; c = json.load(open(f[0] if f else os.path.join(HERE, "../build/wfstk1.json"))); n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 200; r = random.Random(7); V = lambda: r.randrange(1 << 24); t0 = time.time(); N = len(c["stages"]); k = None
    J = [g for g in range(16) if str(c["stages"][0]["sinks"][g]) in c["stages"][0]["joints"]]; D = [g for g in range(16) if g not in J]; W = lambda ch, g: ch << 28 | g << 24 | V()
    say("== joined wirefabs %s: %d of them, %d direct outs and %d behind joints, %s ==" % (c["name"], N, len(D), 16 * (N - 1), time.strftime("%Y-%m-%d %H:%M")))
    try:
        k = Chip(c); k.setup(); say("1. set up: %d wirefabs answer, tables read back right" % N)
        L = [W(ch, g) for g in range(16) for ch in range(16)]; r.shuffle(L); rec = run(k, L); say("2. all 256 names once: every word at its own out, unchanged; %d outs used" % len({x[:2] for x in rec}))
        a = speed(run(k, [W(r.randrange(16), r.choice(D)) for _ in range(n)], full=True)); say("3. %d words to direct outs: %.0f clocks a word, %.0f words a second at 50 MHz" % (n, a, 5e7 / a))
        b = speed(run(k, [W(r.randrange(16), J[0]) for _ in range(n)], full=True)); say("4. %d words, all through one joint: %.0f clocks a word" % (n, b))
        x = speed(run(k, [W(r.randrange(16), r.randrange(16)) for _ in range(n)], full=True)); say("5. %d words to all outs mixed: %.0f clocks a word" % (n, x))
        k.rec = []; k.put(b"Z"); one = W(3, J[0]); T = []
        for g in (D[0], J[0]):
            s = []
            for _ in range(5): k.rec = []; k.put(b"ZD" + W(3, g).to_bytes(4, "big")); k.words(1); s.append(k.rec[0][4])
            T.append(sorted(s)[2])
        say("6. one word alone: %d clocks to a direct out, %d through the joint (%.0f and %.0f us)" % (T[0], T[1], T[0] / 50, T[1] / 50))
        k.put(b"Z" + b"E" + bytes([k.on & ~2])); k.rec = []; L = [W(r.randrange(16), J[0]) for _ in range(40)]; k.put(b"".join(b"D" + w.to_bytes(4, "big") for w in L)); q = -1
        t1 = time.time()
        while True:
            s = k.status()
            if s["waiting"] == q and s["held"] > 20000: break
            if s["flags"] or time.time() - t1 > 5: raise Fail("a stopped wirefab does not hold the one in front of it; status %r" % s)
            q = s["waiting"]; time.sleep(0.05)
        if k.rec: raise Fail("a stopped wirefab gave something out")
        k.put(b"E" + bytes([k.on])); k.words(40); s = k.status()
        if [x[3] for x in sorted(k.rec, key=lambda x: x[4]) if not x[2] & 1] != L or s["flags"] or s["lost_in"]: raise Fail("after the stop: %r" % s)
        say("7. the second wirefab stopped: %d words waited at the joint, %d at the entrance; after that all 40 right, none lost" % (s["peak"], q))
        k.put(b"E\0T\1"); k.page(1); cell = c["stages"][1]["sinks"][5]; k.w(cell, 0); k.page(0); k.w(0x40 + 20, 0); k.put(b"E" + bytes([k.on])); L = [W(ch, g) for ch in (4, 5, 6) for g in (D[1], J[0])] * 2; rec = run(k, L, bad=[w for w in L if w >> 28 == 5 and w >> 24 & 15 == J[0]])
        say("8. an out that does not exist: its 2 words come back as not delivered, the other 10 are right")
        k.put(b"E\0T\1"); k.page(1); k.w(cell, 0x115 << 16); k.page(0); k.put(b"E" + bytes([k.on])); run(k, [W(5, J[0]) for _ in range(5)]); say("9. the out put back: right again"); rc = 0
    except (Fail, AssertionError) as e: say("FAIL: %s %r" % (e, k and k.st)); rc = 1
    say("JOINED WIREFABS %s %s (%.1f s)" % (c["name"], "FAIL" if rc else "PASS", time.time() - t0)); k and k.sc.close(); return rc
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
