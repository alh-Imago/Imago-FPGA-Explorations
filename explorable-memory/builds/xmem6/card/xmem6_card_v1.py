#!/usr/bin/env python3
"""xmem6_card_v1.py (build xmem6): the wfsens4 card test with the explorable memory listening. The test of wfsens4 (wffsens_card_v4.py, used unchanged: table A,
S-Core jobs and plain sinks) runs as it did; then the memory's blocks are read over JTAG user register 4 (chain 4, IR 0x23) and every reading in them is compared
with the words that were delivered: value, row, order, and that the times never go backwards.
Run (Alan's machine), with the xmem6 bitstream loaded:
  cd ~/Imago-Unicell-score/s-core/wirefab/tang
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/explorable-memory/builds/xmem6/card/xmem6_card_v1.py
Options: --n N words (default 120, 40 to 300), --table A or B, --by-word (row = the channel in the word instead of the sink's ID), --show (print the readings).
Table B gives two channels one sink on purpose, so there the test uses --by-word by itself. Load the bitstream again before changing the table."""
import datetime, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); WS4 = os.path.normpath(os.path.join(HERE, "../../../../gps-chain/builds/wfsens4")); sys.path.insert(0, os.path.join(WS4, "card"))
import wffsens_card_v4 as W
IR_USER4, WORDS, ROWS = 0x23, 118, 13; SH = []; RESULT = []
class CapturedShared(W.Shared):
    def __init__(s, *a, **k): super().__init__(*a, **k); SH.append(s)
W.Shared = CapturedShared; plain_run = W.run

class Memory:
    def __init__(s, js):
        s.s = js
        for _ in range(4):                                   # answers left over from an earlier run
            js.reset_input_buffer(); r = s.ask(b"V", 11, 1.0, False)
            if r[:7] == b"VXMEM6 ": s.blocks = r[9]; assert r[10] == WORDS; return
        raise SystemExit("FAIL: no memory on JTAG user register 4 (answer %r). Is the xmem6 bitstream loaded?" % r)
    def ask(s, b, n, t=5.0, must=True):
        s.s.timeout = t; s.s.write(b); s.s.flush(); r = s.s.read(n)
        if must and len(r) != n: raise SystemExit("FAIL: no full answer to %r: %d of %d bytes" % (b[:1], len(r), n))
        return r
    def ok(s, b): assert s.ask(b, 1) == b".", b
    def status(s):
        r = s.ask(b"S", 19); g = lambda a, b: int.from_bytes(r[a:b], "little")
        return dict(now=g(1, 5), waiting=r[5], lost=g(6, 8), flags=r[8], words=g(9, 13), short=g(13, 15), over=g(15, 17), diff=g(17, 19))
    def block(s):
        r = s.ask(b"B", 2)
        if r[1] == 0: return None
        q = s.s.read(476)
        while len(q) < 476:
            m = s.s.read(476 - len(q))
            if not m: raise SystemExit("FAIL: block cut short, %d of 476 bytes" % len(q))
            q += m
        if sum(q[:474]) & 0xffff != int.from_bytes(q[474:], "little"): raise SystemExit("FAIL: block arrived damaged")
        num = int.from_bytes(q[:2], "little"); s.ok(b"K" + q[:2]); return num, [int.from_bytes(q[2+4*i:6+4*i], "little") for i in range(WORDS)]

def rows_of(words):
    T = words[0]; out = []
    for r in range(ROWS):
        h = words[1 + 9*r]; T += h >> 4 & 2047; t = T; c = []
        for x in reversed(words[2 + 9*r:10 + 9*r]): c.append((t, x & 0xffffff)); t -= x >> 24
        out.append((h & 15, h >> 15, c[::-1]))
    return out

def check(mem, want, by_word, say, show):
    """want = the delivered words in order: [(row, value)]"""
    st0 = mem.status(); T = st0["now"]; got = {}; last = {}; nb = 0; need = {r for r, _ in want}; fin = {}; t0 = time.time()
    if st0["words"] != len(want) or st0["short"] or st0["over"]: raise SystemExit("FAIL: the memory saw %d words, %d cut short, %d too many at once; %d were delivered" % (st0["words"], st0["short"], st0["over"], len(want)))
    while any(fin.get(r, -1) < T for r in need):               # until every row holds a time after the last word: a silent row fills by itself in 2 s
        b = mem.block()
        if b is None:
            if time.time() - t0 > 30: raise SystemExit("FAIL: rows %s never came" % sorted(r for r in need if fin.get(r, -1) < T))
            time.sleep(0.2); continue
        nb += 1; num, words = b
        if num != nb: raise SystemExit("FAIL: block %d came where %d was expected" % (num, nb))
        for r, (s, link, cells) in enumerate(rows_of(words)):
            if link != last.get(s, 0): raise SystemExit("FAIL: block %d row %d has a wrong link" % (num, r))
            last[s] = num << 4 | r; got.setdefault(s, []).extend(cells); fin[s] = cells[-1][0]
    if set(got) != need: raise SystemExit("FAIL: rows %s, expected %s" % (sorted(got), sorted(need)))
    stored = 0; beats = 0; at = {}
    for s, G in got.items():
        W_ = [(k, v) for k, (r, v) in enumerate(want) if r == s]; ch = [x for i, x in enumerate(W_) if i == 0 or W_[i-1][1] != x[1]]     # only changes are stored
        keep = [x for i, x in enumerate(G) if i == 0 or G[i-1][1] != x[1]]; beats += len(G) - len(keep); stored += len(keep)
        if [v for _, v in keep] != [v for _, v in ch]: raise SystemExit("FAIL: row %d: %r, expected %r" % (s, keep[:12], ch[:12]))
        for (k, _), (t, _) in zip(ch, keep): at[k] = t
    o = sorted(at)
    if any(at[a] > at[b] for a, b in zip(o, o[1:])): raise SystemExit("FAIL: a later word has an earlier time")
    st = mem.status()
    if st["lost"] or st["flags"]: raise SystemExit("FAIL: %r" % st)
    say("EXPLORABLE MEMORY: %d words seen, %d changes stored, %d rows used, %d still-here repeats, %d blocks read; every value, row, link and order right" % (st0["words"], stored, len(got), beats, nb))
    say("row by the %s; sink ID and channel differed for %d words; first to last word %d ms" % ("channel in the word" if by_word else "ID of the sink", st0["diff"], at[o[-1]] - at[o[0]]))
    if show:
        for k in o: say("%8d ms  row %2d  %8d" % (at[k], want[k][0], want[k][1] - (1 << 24) if want[k][1] >> 23 else want[k][1]))

def run(card, n, say, selftest=False, reset=None, scen=None):
    import jtagport_v3 as jp
    mem = Memory(jp.JtagSerial("jtag", timeout=2, scanner=W.View2(SH[-1], IR_USER4))); by_word = "--by-word" in sys.argv or W.TAB_NAME == "B"
    say("explorable memory: %d blocks of %d readings, on JTAG user register 4" % (mem.blocks, ROWS * 8)); mem.ok(b"M" + bytes([by_word])); mem.ok(b"C")
    rc = plain_run(card, n, say, selftest, reset, scen)
    try:
        want = [((ans >> 28) if by_word or kind == "job" else slot & 15, ans & 0xffffff) for _, kind, ans, _, slot, _ in W.expected(W.make_words(n, scen)[0])]
        check(mem, want, by_word, say, "--show" in sys.argv); mrc = 0
    except SystemExit as e: say(str(e)); mrc = 1
    say("RESULT: %s (wirefab and S-Core %s, explorable memory %s)" % ("PASS" if not rc and not mrc else "FAIL", "PASS" if not rc else "FAIL", "PASS" if not mrc else "FAIL")); return rc or mrc
W.run = run

def main():
    real = W.HERE; W.HERE = HERE                              # the results go next to this script
    try: return W.main(sys.argv[1:])
    finally: W.HERE = real
if __name__ == "__main__": sys.exit(main())
