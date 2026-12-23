#!/usr/bin/env python3
"""wffsens_card_v4.py (build wfsens4, step 2): card test of a JOB PER ID with the HOST-LOADED id table: the host writes the table over JTAG user register 3 (chain 3, IR 0x22) and reads it back, then the same sensorpack test as wffsens_card_v3.py (build wfsens3) runs and every word is checked against what the loaded table says. --table A = the wfsens3 table (ids 0..3 jobs 0..3, ids 4..15 sink groups of 2); --table B = another table, same chip, no rebuild: id 4 is job 0 (peak hold), id 0 a plain sink group (slot 1), id 5 a catch-all (slot 9). Was: card test of a JOB PER ID: words of the SENSORPACK (simulated CAN, Modbus and NMEA sensors, see ../../../../sensorpack) go into the wirefab; ids 0..3 are job ids (front end wf_id_front_v3 JOBMASK 0x000F) and every such word is routed to the S-Core, whose adapter (wf_sc_adapter_v4) picks the JOB of its id: id 0 = peak hold (motor speed), id 1 = low-pass shift 2 (temperature), id 2 = low-pass shift 3 (pressure), id 3 = low-pass shift 1.
The answer comes back through the grid (sink 127, via S-Core) and is checked against the Python model (model/sens_jobs_model_v1.py) with the state of each id carried from word to word. Words of ids 4 and up go to their sinks as in wfsens2 (two sinks per id, round robin), checked unchanged.
The host writes only the sink table words: ID 0x10 at the S-Core input cell 113 (the job route, key slot 0) and ID 0x10 + slot at the sink of each plain slot. Options: --n N words (default 120, 40..300), --scenario FILE (default sensorpack workshop_v1.json), --selftest (against a model card, no hardware).
Run (Alan's machine): cd to s-core/wirefab/tang of the core repository, then  nix shell nixpkgs#openocd -c python3 THIS_FILE --n 120   (the script finds the core repository at ~/Imago-Unicell-score or CORE=...).
Honest scope: sensor data made by the sensorpack (simulated); the job answers are checked against their own Python model, the filters are test jobs (not tuned); each job word takes about 47,000 clocks through the S-Core."""
import os, sys, time, random, json, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..'); SP = os.path.join(B, '..', '..', '..', 'sensorpack')
CORE = os.environ.get('CORE') or next((p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p)), '')
for p in (os.path.join(CORE, 'wirefab', 'tang'), CORE, os.path.join(B, 'build'), os.path.join(B, 'model'), SP, HERE): sys.path.insert(0, p)
import sp_pack_v1 as PK, sp_core_v1 as SC, sens_jobs_model_v1 as MD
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

SHIFT = {1: 2, 2: 3, 3: 1}      # shift per JOB
IR_USER3 = 0x22
def entry(kind, job=0, mb=0, proto=0, slot=0, chk=0): return (kind << 30) | (job << 26) | (mb << 24) | (proto << 21) | (slot << 16) | (chk << 15)
def make_table(name):
    t = {i: entry(1, job=i) for i in range(4)}; t.update({i: entry(0, mb=1, slot=i) for i in range(4, 16)})
    if name == 'B': t[0] = entry(0, mb=1, slot=1); t[4] = entry(1, job=0); t[5] = entry(3, slot=9)
    return t
TAB = make_table('A'); TAB_NAME = 'A'
def jobof(i):
    e = TAB[i]; return (e >> 26) & 15 if (e >> 30) == 1 else None
def make_words(n, scen=None):
    """the first n - 16 words of the scenario, then 16 synthetic words (ids 6..9, four each) for the sinks"""
    sc = json.load(open(scen or os.path.join(SP, 'scenarios', 'workshop_v1.json'))); fr = PK.build(sc).run(sc['duration_ms']); real = SC.words_of(fr)
    rr = random.Random(9); ids = [i for i in range(6, 10) for _ in range(4)]; rr.shuffle(ids); synth = [SC.word(i, 1 + (i % 3), rr.randrange(-8000, 8000) * (i + 1))[0] for i in ids]
    return real[:max(0, n - 16)] + synth, len(real)
def expected(words):
    """(word, kind, wanted delivered word, sink cell, slot, first arrival) from the loaded table TAB: kind 1 -> model answer of its job at 127 via the S-Core (state per JOB carried); kind 0 -> member rotation per id over 2**mb sinks; kind 3 -> the catch-all slot"""
    cnt = {}; seen = set(); out = []; st = {}
    for w in words:
        i = w >> 28; e = TAB[i]; j = jobof(i)
        if j is not None:
            s0 = st.get(j, (0, 0)); ans, st[j] = (MD.peak(w, s0) if j == 0 else MD.ema(w, s0, SHIFT[j])); out.append((w, 'job', ans, ANS, 0, 0 not in seen)); seen.add(0)
        else:
            mb = (e >> 24) & 3; base = (e >> 16) & 31
            if (e >> 30) == 0: m = cnt.get(i, 0) % (1 << mb); cnt[i] = cnt.get(i, 0) + 1; slot = base + m * (32 >> mb)
            else: slot = base
            out.append((w, 'sink', w, SINK32[slot], slot, slot not in seen)); seen.add(slot)
    return out
def run(card, n, say, selftest=False, reset=None, scen=None):
    words, nreal = make_words(n, scen); NW = len(words); want = expected(words)
    say('%d words: %d from the sensorpack scenario (of %d it made), ids %s, then 16 synthetic (ids 6..9); %d job words' % (NW, NW - 16, nreal, sorted({w >> 28 for w in words[:NW - 16]}), sum(1 for x in want if x[1] == 'job')))
    def page(p_):
        r_ = card.ask(b"\x4f" + bytes([p_]), 2, 5.0); assert r_[0:1] == b"\x4f", r_
    card.w(0xC0, 0x1f); card.w(0xC1, 0)
    card.w(0x34, ent(SRC, 2, DIN, 1, 0)); card.w(0x35, ent(DOUT, 2, ANS, 1, 0)); card.w(0x36, ent(OUTC, 2, ANS, 1, 0)); card.w(0x37, ent(DOUT, 6, 0, 1, 0))
    page(1)
    card.w(IN, (0x100 | 0x10) << 16)                                                   # THE RULES: the S-Core input holds ID 0x10 = key slot 0 (the job route)
    for i, cell in enumerate(SINK32):
        if (i & 15) != 0: card.w(cell, (0x100 | (0x10 + i)) << 16)                  # the sink of each plain key slot i holds ID 0x10 + i (slots 0 and 16 = the job route: none)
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
    bad_n = 0; per = {}; firsts = 0; clk_f = []; clk_r = []; clk_j = []; slots = set(); njob = 0
    for i, (w, kind, ans, sink, slot, wf) in enumerate(want):
        r = ys[NW + i]; fst = r >> 31; via = (r >> 30) & 1; got = r & 255; cid = w >> 28; clk = (r >> 8) & 0xFFFF
        ok = ys[i] == ans and got == sink and via == (1 if kind == 'job' else 0) and fst == (1 if wf else 0)
        (clk_j if kind == 'job' else clk_f if wf else clk_r).append(clk); firsts += fst; slots.add(slot); per[got] = per.get(got, 0) + 1; njob += kind == 'job'
        if not ok:
            bad_n += 1
            if bad_n <= 6: say('word %d id %d %s (expect sink %d): got %08x want %08x (input %08x) sink %d via %d first %d  NOT OK' % (i, cid, kind, sink, ys[i], ans, w, got, via, fst))
    say('words per cell: %s' % ', '.join('%d:%d' % (k, per[k]) for k in sorted(per)))
    say('every word checked (job words: answer equal to the Python model of its id with the state carried, via the S-Core; plain words: unchanged at the sink of their id and member, not via the S-Core): %d of %d equal (%d job words); first arrivals %d (searched) = key slots used %d; clocks: job words min %d max %d, plain first arrival min %d max %d, plain repeat min %d max %d; loop %.3f s = %.1f ms per word (includes polling over the link)' % (NW - bad_n, NW, njob, firsts, len(slots), min(clk_j or [0]), max(clk_j or [0]), min(clk_f or [0]), max(clk_f or [0]), min(clk_r or [0]), max(clk_r or [0]), dt, 1000 * dt / NW))
    say('JOB PER ID CARD RESULT table %s %s words=%d bad=%d' % (TAB_NAME, 'PASS' if not bad_n else 'FAIL', NW, bad_n))
    return 1 if bad_n else 0
class ModelCard:
    """selftest card: delivers like the routing model"""
    def __init__(self): self.buf = []; self.n = 0
    def w(self, a, v): pass
    def ask(self, cmd, nb, t):
        if cmd[:1] == b"\x4f": return cmd
        if cmd[:1] == b"U":
            m = int.from_bytes(cmd[1:3], 'big'); self.buf = [int.from_bytes(cmd[3 + 4 * i:7 + 4 * i], 'big') for i in range(m)]; return b"U" + cmd[1:3]
        if cmd[:1] == b"h":
            self.n = int.from_bytes(cmd[1:3], 'big'); ex = expected(self.buf); self.sk = [((1 if wf else 0) << 31) | ((1 if kind == 'job' else 0) << 30) | ((47000 if kind == 'job' else 1870) << 8) | sink for (w, kind, ans, sink, slot, wf) in ex]
            self.ans = [a_ for (w, kind, a_, sink, slot, wf) in ex]; return b"h\x00"
        if cmd == b"A": return b"A" + bytes([0x40, 3]) + b"\0\0\0\0" + self.n.to_bytes(2, 'big') + b"\x00"
        if cmd[:1] == b"Y":
            m = int.from_bytes(cmd[1:3], 'big'); fr = self.ans + self.sk; return b"Y" + b"".join(x.to_bytes(4, 'big') for x in fr[:m])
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
    global TAB, TAB_NAME; tname = argv[argv.index('--table') + 1] if '--table' in argv else 'A'; TAB = make_table(tname); TAB_NAME = tname
    log = []
    def say(s): print(s, flush=True); log.append(s)
    say('== JOB PER ID card test with the host-loaded table %s, %d words, %s ==' % (tname, n, datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
    if '--selftest' in argv: rc = run(ModelCard(), n, say, True, None, scen); return rc
    import host_sc as hs, sdt_host as H, fused_image_v5 as FI
    sh = Shared(jp.FastOpenOcdScanner('jtag'))
    b = hs.Board.__new__(hs.Board); b.s = jp.JtagSerial('jtag', timeout=2, scanner=View2(sh, IR_USER1)); b.flush_input()
    v = b.version(); say('S-Core: version %d, %d slices' % (v['version'], v['S']))
    d = FI.build(); img = d['image']
    assert (d['in_base'], d['len_a'], d['results'], d['script']) == ([1132, 1146, 1160, 1174], [1125, 1139, 1153, 1167], 4096, [256, 384, 512, 640]), 'the build was made for the job table of fused_image_v5.py (windows 1132.., scripts 256, 384, 512, 640, results 4096)'
    b.s.write(H.c_D(0x100, 0x1000))
    for a_ in sorted(img): b.s.write(H.c_w(a_, img[a_]))
    b.s.flush(); time.sleep(0.3)
    def far_r(a_): b.s.write(H.c_r(a_)); b.s.flush(); return H.dec_r(b._rd(4))
    for j_, (sa_, la_) in enumerate(zip(d['script'], d['len_a'])):
        sw = [far_r(sa_ + i) for i in range(4)]
        if sw != [img[sa_ + i] for i in range(4)]: say('S-Core image NOT read back correctly (script of job %d): %r' % (j_, sw)); return 1
        hdr = [far_r(la_ + k) for k in (0, 2)]
        if hdr != [1, 1]: say('S-Core job header of job %d wrong: %r (want 1 word in, 1 out)' % (j_, hdr)); return 1
    say('S-Core: image of %d words written and read back: 4 jobs (peak hold, low-pass shift 2, shift 3, shift 1), each 1 word in, 1 answer word out, state kept in its own window' % len(img))
    # the id table over chain 3: written (entries, then the job addresses of the S-Core image), read back word by word
    import wft3_test_v1 as T3
    js3 = jp.JtagSerial('jtag', timeout=1, scanner=View2(sh, IR_USER3)); tb = T3.Table(js3); tb.drain()
    tabw = [TAB[i] for i in range(16)] + [0] * 48
    for j_ in range(len(d['jobs'])): tabw[16 + 3 * j_:19 + 3 * j_] = [d['in_base'][j_], d['len_a'][j_], d['script'][j_]]
    for i_, v_ in enumerate(tabw): tb.w(i_, v_)
    back = [tb.r(i_) for i_ in range(64)]; nd = sum(1 for a_, b_ in zip(tabw, back) if a_ != b_)
    say('id table %s written over JTAG user register 3 and read back: %d differences of 64 words' % (tname, nd))
    if nd: return 1
    js2 = jp.JtagSerial('jtag', timeout=2, scanner=View2(sh, IR_USER2))
    for _ in range(3):
        time.sleep(0.3); js2.reset_input_buffer(); js2.write(b'V'); js2.flush(); r = js2.read(5)
        if len(r) == 5 and r[0:1] == b'V': break
    else: say('wirefab link: no V answer after 3 flushes (got %r)' % r); return 1
    card = v3.Card(PortLike(js2)); v1.show_id(card)
    def reset():
        for ib_ in d['in_base']:
            for k in (1, 2): b.s.write(H.c_w(ib_ + k, 0))
        b.s.flush(); time.sleep(0.2)
    rc = run(card, n, say, False, reset, scen)
    for _ in range(2): js2.reset_input_buffer(); b.s.reset_input_buffer()
    with open(os.path.join(HERE, 'wffsens4_card_results.txt'), 'a') as f: f.write('\n'.join(log) + '\n')
    return rc
if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
