#!/usr/bin/env python3
"""wft3_test_v1.py (build wfsens4, step 1): test of the id table over the Kintex card's JTAG USER3 register (chain 3, IR 0x22) with the small build wfk7_t3_top_v1 loaded (SRAM only).
Steps: (1) read all 64 table words as they are after loading (id entries must be 0xC0000000 = kind 3 drop, job words 0); (2) write 64 random words and read each back; (3) write the wfsens3 table (ids 0..3 = S-Core jobs 0..3, key slot 0; the job addresses of fused_image_v5.py) and read it back; (4) send two bad bytes and check the card still answers.
Run (Alan's machine): cd ~/Imago-Unicell-score/s-core; nix shell nixpkgs#openocd -c python3 $HOME/Imago-FPGA-Explorations/gps-chain/builds/wfsens4/card/wft3_test_v1.py        (--selftest: against a model of the table, no hardware)
Honest scope: this shows that register 3 carries the byte link and that the table keeps and returns what the host wrote. It does not yet route any word by the table."""
import os, sys, time, random
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
sys.path.insert(0, CORE)
IR_USER3 = 0x22
LOG = []
def say(s): print(s); LOG.append(s)

class ModelSerial:
    """the table link as a Python model (for --selftest)"""
    def __init__(self): self.m = [0xC0000000] * 16 + [0] * 48; self.buf = bytearray(); self.out = bytearray(); self.bad = 0
    def write(self, b):
        self.buf += b
        while self.buf:
            c = self.buf[0]
            if c == 0x57:
                if len(self.buf) < 2: return
                if self.buf[1] > 63: self.bad += 1; del self.buf[:2]; continue
                if len(self.buf) < 6: return
                self.m[self.buf[1]] = int.from_bytes(self.buf[2:6], 'little'); self.out += bytes([0x41, self.buf[1]]); del self.buf[:6]
            elif c == 0x52:
                if len(self.buf) < 2: return
                if self.buf[1] > 63: self.bad += 1; del self.buf[:2]; continue
                self.out += bytes([0x52, self.buf[1]]) + self.m[self.buf[1]].to_bytes(4, 'little'); del self.buf[:2]
            else: self.bad += 1; del self.buf[:1]
    def flush(self): pass
    def reset_input_buffer(self): pass
    def read(self, n): r = bytes(self.out[:n]); del self.out[:n]; return r
    def close(self): pass

def open_link():
    import jtagport_v3 as jp
    sc = jp.FastOpenOcdScanner('jtag')
    sc.cmd('irscan %s 0x%02x' % (sc.tap, IR_USER3))               # USER3 instead of USER1: the only difference to the S-Core's host link
    return jp.JtagSerial('jtag', timeout=1, scanner=sc)

class Table:
    def __init__(self, s): self.s = s
    def rd_n(self, n, t=3.0):
        got = b''; t0 = time.time()
        while len(got) < n and time.time() - t0 < t:
            got += self.s.read(n - len(got))
        return got
    def drain(self):
        """throw away replies left in the card's outbox by an earlier run (found on the card, wfsens4-2: a run that stopped early left a reply behind and every later reply came one behind)"""
        for _ in range(3): self.s.reset_input_buffer()
    def w(self, i, v):
        self.s.write(bytes([0x57, i]) + (v & 0xFFFFFFFF).to_bytes(4, 'little')); self.s.flush()
        for _ in range(4):                                  # a reply for another index is a stale one: drop it and wait for the right one
            r = self.rd_n(2)
            if r == bytes([0x41, i]): return
        raise RuntimeError('write %d: reply %r' % (i, r))
    def r(self, i):
        self.s.write(bytes([0x52, i])); self.s.flush()
        for _ in range(4):
            r = self.rd_n(6)
            if len(r) == 6 and r[0] == 0x52 and r[1] == i: return int.from_bytes(r[2:], 'little')
        raise RuntimeError('read %d: reply %r' % (i, r))

def raw():
    """diagnostic (--raw): log every scan of the link while reading table words 0, 1, 2 one after the other"""
    import jtagport_v3 as jp
    sc = jp.FastOpenOcdScanner('jtag'); sc.cmd('irscan %s 0x%02x' % (sc.tap, IR_USER3)); orig = sc.scan; n = [0]
    def logscan(width, value):
        v = orig(width, value); n[0] += 1; K = (width - 16) // 8
        tx = [(value >> (16 + 8 * i)) & 255 for i in range(value & 255)] if (value & 255) <= K else []
        rx = [(v >> (16 + 8 * i)) & 255 for i in range(v & 255)] if (v & 255) <= K else []
        print('scan %3d: sent n=%d ack=%d %s | got marker %x n=%d ready=%d %s' % (n[0], value & 255, (value >> 8) & 1, bytes(tx).hex(), (v >> 12) & 15, v & 255, (v >> 8) & 1, bytes(rx).hex())); return v
    sc.scan = logscan
    s = jp.JtagSerial('jtag', timeout=1, scanner=sc)
    for i in (0, 1, 2):
        print('--- send R %d' % i); s.write(bytes([0x52, i])); s.flush(); r = s.read(6); print('read(6) ->', r.hex(), '  rxq left:', bytes(s.rxq).hex())
    s.close()

def main():
    if '--raw' in sys.argv: return raw()
    selftest = '--selftest' in sys.argv; s = ModelSerial() if selftest else open_link(); T = Table(s); bad = 0
    if not selftest: T.drain()
    say('== id table over JTAG user register 3, %s, %s ==' % ('SELFTEST (model)' if selftest else 'card', time.strftime('%Y-%m-%d %H:%M')))
    # (1) the state after loading
    first = [T.r(i) for i in range(64)]
    ok1 = all(first[i] == 0xC0000000 for i in range(16)) and all(first[i] == 0 for i in range(16, 64))
    say('1. after loading: id entries %s, job words %s' % ('all 0xC0000000 (drop)' if all(first[i] == 0xC0000000 for i in range(16)) else 'NOT all 0xC0000000: %s' % ['%08x' % x for x in first[:16]], 'all 0' if all(first[i] == 0 for i in range(16, 64)) else 'NOT all 0'))
    if not ok1: say('   (not a failure of the link if the card was not freshly loaded: an earlier run leaves its table in place)'); 
    # (2) random words
    rr = random.Random(5); ws = [rr.getrandbits(32) for _ in range(64)]; t0 = time.time()
    for i, v in enumerate(ws): T.w(i, v)
    back = [T.r(i) for i in range(64)]; dt = time.time() - t0; n2 = sum(1 for a, b in zip(ws, back) if a != b); bad += n2
    say('2. 64 random words written and read back: %d differences, %.2f s' % (n2, dt))
    # (3) the wfsens3 table
    d = dict(in_base=[1132, 1146, 1160, 1174], len_a=[1125, 1139, 1153, 1167], script=[256, 384, 512, 640])      # the job table of wfsens3 (build/fused_image_v5.py there)
    tab = [0xC0000000] * 16 + [0] * 48
    for i in range(4): tab[i] = (1 << 30) | (i << 26) | (0 << 24) | (0 << 21) | (0 << 16)          # kind 1 (S-Core job), job i, key slot 0
    for j in range(4): tab[16 + 3 * j:19 + 3 * j] = [d['in_base'][j], d['len_a'][j], d['script'][j]]
    for i, v in enumerate(tab): T.w(i, v)
    back = [T.r(i) for i in range(64)]; n3 = sum(1 for a, b in zip(tab, back) if a != b); bad += n3
    say('3. the wfsens3 table (ids 0..3 = jobs 0..3, addresses %s / %s / %s) written and read back: %d differences' % (d['in_base'], d['len_a'], d['script'], n3))
    # (4) bad bytes
    s.write(bytes([0x99, 0x57, 64])); s.flush(); time.sleep(0.2)
    try: v = T.r(0); n4 = 0 if v == tab[0] else 1
    except Exception as e: n4 = 1; say('   after bad bytes: %s' % e)
    bad += n4; say('4. two bad bytes and a bad index sent, then word 0 read: %s' % ('still answers and equals what was written' if not n4 else 'WRONG'))
    s.close(); say('ID TABLE LINK TEST %s' % ('PASS' if not bad else 'FAIL (%d)' % bad))
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
