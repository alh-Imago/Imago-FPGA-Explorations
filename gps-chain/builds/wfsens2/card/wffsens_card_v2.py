#!/usr/bin/env python3
"""wffsens_card_v2.py (build wfsens2): card test of the ID-KEYED front end with TWO SINKS PER ID (wf_id_front_v2 MB 1, grid with 32 stored routes): words of the SENSORPACK (CAN, Modbus and NMEA sensors, see ../../../../sensorpack) go into the wirefab and every word is routed by its CHANNEL ID (bits 31:28) to its own sink.
The host writes only the sink table words (ID 0x10 + id at the sink of that id); each word is checked: delivered unchanged at the sink of its id, not through the S-Core, first arrival of an id searched and repeats replayed.
Each id has two sinks and its words go to them in turn (member = number of earlier words of that id modulo 2). The last 32 words are two synthetic words per id (so all 32 sinks are used); the others are the first accepted words of the scenario. Options: --n N words (default 120, 32..256), --scenario FILE (default sensorpack workshop_v1.json), --selftest (against a model card, no hardware).
Run (Alan's machine): cd to s-core/wirefab/tang of the core repository, then  nix shell nixpkgs#openocd -c python3 THIS_FILE --n 120   (the script finds the core repository at ~/Imago-Unicell-score or CORE=...).
Honest scope: sensor data made by the sensorpack (simulated), checked against its own routing model; the S-Core is loaded with its (idle) GPS job image as in the earlier builds and takes no part."""
import os, sys, time, random, json, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..'); SP = os.path.join(B, '..', '..', '..', 'sensorpack')
CORE = os.environ.get('CORE') or next((p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p)), '')
for p in (os.path.join(CORE, 'wirefab', 'tang'), CORE, os.path.join(B, 'build'), SP, HERE): sys.path.insert(0, p)
import sp_pack_v1 as PK, sp_core_v1 as SC
IR_USER1, IR_USER2 = 0x02, 0x03
SRC, SRC2, DIN, DOUT, ANS, OUTC, IN = 0, 2, 10, 9, 127, 16, 113
SINK32 = [49, 51, 53, 55, 57, 59, 61, 63, 80, 82, 84, 86, 88, 90, 92, 94, 65, 67, 69, 71, 73, 75, 77, 79, 96, 98, 100, 102, 104, 106, 108, 110]       # key slot (member * 16 + id) -> sink cell (same as the simulation)
def ent(s, port, dst, last=0, role=0): return (s << 8) | (role << 16) | (port << 18) | dst | (last << 31)
class View:
    def __init__(self, sc, ir): self.sc, self.ir, self.on = sc, ir, False
    def scan(self, width, value):
        if not self.on: self.sc.cmd('irscan %s 0x%02x' % (self.sc.tap, self.ir)); self.on = True
        return self.sc.scan(width, value)
    def close(self): pass
class PortLike:
    def __init__(self, js): self.s = js
    def write(self, b): self.s.write(b); self.s.flush()
    def read(self, n, timeout=1.0): self.s.timeout = timeout; return self.s.read(n)

def make_words(n, scen=None):
    sc = json.load(open(scen or os.path.join(SP, 'scenarios', 'workshop_v1.json'))); fr = PK.build(sc).run(sc['duration_ms']); real = SC.words_of(fr)
    rr = random.Random(9); ids = [i for i in range(16) for _ in range(2)]; rr.shuffle(ids); synth = [SC.word(i, 1 + (i % 3), rr.randrange(-8000, 8000) * (i + 1))[0] for i in ids]
    return real[:max(0, n - 32)] + synth, len(real)
def expected(words):
    """round robin per id: member = number of earlier words of that id modulo 2; slot = member * 16 + id; first = the slot not used before"""
    cnt = {}; seen = set(); out = []
    for w in words:
        i = w >> 28; m = cnt.get(i, 0) % 2; cnt[i] = cnt.get(i, 0) + 1; slot = (m << 4) | i; out.append((w, SINK32[slot], slot, slot not in seen)); seen.add(slot)
    return out
def run(card, n, say, selftest=False, reset=None, scen=None):
    words, nreal = make_words(n, scen); NW = len(words); want = expected(words)
    say('%d words: %d from the sensorpack scenario (of %d it made), ids %s, then 32 synthetic (two per id)' % (NW, NW - 32, nreal, sorted({w >> 28 for w in words[:NW - 32]})))
    def page(p_):
        r_ = card.ask(b"\x4f" + bytes([p_]), 2, 5.0); assert r_[0:1] == b"\x4f", r_
    card.w(0xC0, 0x1f); card.w(0xC1, 0)
    card.w(0x34, ent(SRC, 2, DIN, 1, 0)); card.w(0x35, ent(DOUT, 2, ANS, 1, 0)); card.w(0x36, ent(OUTC, 2, ANS, 1, 0)); card.w(0x37, ent(DOUT, 6, 0, 1, 0))
    page(1)
    for i, cell in enumerate(SINK32): card.w(cell, (0x100 | (0x10 + i)) << 16)      # THE RULES: the sink of key slot i holds ID 0x10 + i
    page(0)
    for i in range(3): card.w(0x40 + i, 0)
    if reset: reset()
    def upload(ws):
        data = b''.join(x.to_bytes(4, 'big') for x in ws); r = card.ask(b"U" + len(ws).to_bytes(2, 'big') + data, 3, 30.0); return r[0:1] == b"U" and int.from_bytes(r[1:3], 'big') == len(ws)
    def readback(m):
        r = card.ask(b"Y" + m.to_bytes(2, 'big'), 1 + 4 * m, 30.0)
        if r[0:1] != b"Y": return None
        return [int.from_bytes(r[1 + 4 * i:5 + 4 * i], 'big') for i in range(m)]
    def try_ask(cmd, nb, t):
        if hasattr(card, 'p'): card.p.write(cmd); return card.p.read(nb, t)
        return card.ask(cmd, nb, t)
    def wait_rec(limit):
        time.sleep(0.05); t1 = time.time()
        while time.time() - t1 < limit:
            r = try_ask(b"A", 10, 0.3)
            if len(r) == 10 and r[0:1] == b"A" and (r[1] & 0x60): return r
            time.sleep(0.1)
        return None
    if not upload(words): say('upload failed'); return 1
    t1 = time.time(); ra = card.ask(b"h" + NW.to_bytes(2, 'big'), 2, 5.0)
    if ra != b"h\x00": say('loop start refused %r' % ra); return 1
    rec = wait_rec(120.0); dt = time.time() - t1
    if rec is None: say('no done report (120 s)'); return 1
    cnt = int.from_bytes(rec[7:9], 'big')
    if (rec[1] & 0x20) or not (rec[1] & 0x40) or cnt != NW: say('record done=%d bad=%d count=%d (want done, not bad, %d)  NOT OK' % (bool(rec[1] & 0x40), bool(rec[1] & 0x20), cnt, NW)); return 1
    ys = readback(2 * NW)
    if ys is None or len(ys) != 2 * NW: say('readback failed'); return 1
    bad_n = 0; per = {}; firsts = 0; clk_f = []; clk_r = []; slots = set()
    for i, (w, sink, slot, wf) in enumerate(want):
        r = ys[NW + i]; fst = r >> 31; via = (r >> 30) & 1; got = r & 255; cid = w >> 28; clk = (r >> 8) & 0xFFFF
        ok = ys[i] == w and got == sink and via == 0 and fst == (1 if wf else 0)
        (clk_f if wf else clk_r).append(clk); firsts += fst; slots.add(slot); per[got] = per.get(got, 0) + 1
        if not ok:
            bad_n += 1
            if bad_n <= 6: say('word %d id %d member %d (expect sink %d): got %08x want %08x sink %d via %d first %d  NOT OK' % (i, cid, slot >> 4, sink, ys[i], w, got, via, fst))
    say('words per sink: %s' % ', '.join('%d:%d' % (k, per[k]) for k in sorted(per)))
    say('every word checked (delivered unchanged at the sink its id and member name, not via the S-Core): %d of %d equal; first arrivals %d (searched) = key slots used %d of 32; clocks per word: first arrival min %d max %d, repeat min %d max %d; loop %.3f s = %.1f ms per word (includes polling over the link)' % (NW - bad_n, NW, firsts, len(slots), min(clk_f), max(clk_f), min(clk_r or [0]), max(clk_r or [0]), dt, 1000.0 * dt / NW))
    say('SINK GROUP CARD RESULT %s words=%d bad=%d' % ('PASS' if not bad_n else 'FAIL', NW, bad_n))
    return 1 if bad_n else 0
class ModelCard:
    """selftest card: delivers like the routing model"""
    def __init__(self): self.buf = []; self.n = 0
    def w(self, a, v): pass
    def ask(self, cmd, nb, t):
        if cmd[:1] == b"\x4f": return cmd
        if cmd[:1] == b"U":
            m = int.from_bytes(cmd[1:3], 'big'); self.buf = [int.from_bytes(cmd[3 + 4 * i:7 + 4 * i], 'big') for i in range(m)]; return b"U" + cmd[1:3]
        if cmd[:1] == b"h": self.n = int.from_bytes(cmd[1:3], 'big'); self.sk = [((1 if wf else 0) << 31) | (1870 << 8) | sink for (w, sink, slot, wf) in expected(self.buf)]; return b"h\x00"
        if cmd == b"A": return b"A" + bytes([0x40, 3]) + b"\0\0\0\0" + self.n.to_bytes(2, 'big') + b"\x00"
        if cmd[:1] == b"Y":
            m = int.from_bytes(cmd[1:3], 'big'); fr = self.buf + self.sk; return b"Y" + b"".join(x.to_bytes(4, 'big') for x in fr[:m])
class Shared:
    """one scanner (one OpenOCD) and the IR it is on"""
    def __init__(self, sc, ir=IR_USER1): self.sc, self.ir = sc, ir
    def select(self, ir):
        if ir != self.ir: self.sc.cmd('irscan %s 0x%02x' % (self.sc.tap, ir)); self.ir = ir
class View2:
    def __init__(self, shared, ir): self.sh, self.ir = shared, ir
    def scan(self, width, value): self.sh.select(self.ir); return self.sh.sc.scan(width, value)
    def close(self): pass
def main(argv, card=None):
    import jtagport_v3 as jp, wfgrid_host_v3 as v3, wfgrid_host_v1 as v1
    n = int(argv[argv.index('--n') + 1]) if '--n' in argv else 120
    scen = argv[argv.index('--scenario') + 1] if '--scenario' in argv else None
    log = []
    def say(s): print(s, flush=True); log.append(s)
    say('== SINK GROUP card test (2 sinks per id), %d words, %s ==' % (n, datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
    if '--selftest' in argv: rc = run(ModelCard(), n, say, True, None, scen); return rc
    import host_sc as hs, sdt_host as H, fused_image_v4 as FI
    sh = Shared(jp.FastOpenOcdScanner('jtag'))
    b = hs.Board.__new__(hs.Board); b.s = jp.JtagSerial('jtag', timeout=2, scanner=View2(sh, IR_USER1)); b.flush_input()
    v = b.version(); say('S-Core: version %d, %d slices' % (v['version'], v['S']))
    d = FI.build(); img = d['image']
    assert (d['in_base'], d['len_a'], d['out_base'], d['script'], d['outw']) == (813, 806, 4096, 256, 1), 'the build was made for IN_BASE 813, LEN_A 806, OUT_BASE 4096, SCRIPT_A 256'
    b.s.write(H.c_D(0x100, 0x1000))
    for a_ in sorted(img): b.s.write(H.c_w(a_, img[a_]))
    b.s.flush(); time.sleep(0.3)
    def far_r(a_): b.s.write(H.c_r(a_)); b.s.flush(); return H.dec_r(b._rd(4))
    sw = [far_r(d['script'] + i) for i in range(4)]
    if sw != [img[d['script'] + i] for i in range(4)]: say('S-Core image NOT read back correctly: %r' % sw); return 1
    hdr = [far_r(d['len_a'] + k) for k in (0, 2)]
    if hdr != [1, 1]: say('S-Core job header wrong: %r (want 1 word in, 1 out)' % hdr); return 1
    say('S-Core: image of %d words written and read back, idle GPS job image, takes no part' % len(img))
    js2 = jp.JtagSerial('jtag', timeout=2, scanner=View2(sh, IR_USER2))
    for _ in range(3):
        time.sleep(0.3); js2.reset_input_buffer(); js2.write(b'V'); js2.flush(); r = js2.read(5)
        if len(r) == 5 and r[0:1] == b'V': break
    else: say('wirefab link: no V answer after 3 flushes (got %r)' % r); return 1
    card = v3.Card(PortLike(js2)); v1.show_id(card)
    def reset():
        for k in range(1, 22): b.s.write(H.c_w(d['in_base'] + k, 0))
        b.s.flush(); time.sleep(0.2)
    rc = run(card, n, say, False, reset, scen)
    for _ in range(2): js2.reset_input_buffer(); b.s.reset_input_buffer()
    with open(os.path.join(HERE, 'wffsens2_card_results.txt'), 'a') as f: f.write('\n'.join(log) + '\n')
    return rc
if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
