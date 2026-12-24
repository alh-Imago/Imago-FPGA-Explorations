#!/usr/bin/env python3
"""wfmb_card_v1.py (build wfsens5, step 1): card test of the Modbus RTU parser over the Kintex card's JTAG USER4 register (chain 4, IR 0x23) with the small build wfk7_t4_top_v1 loaded (SRAM only).
The host plays the Modbus wire: every byte written is a byte on the wire. After each write the line is quiet for much longer than the parser's gap (100 us), as the RTU frame boundary. The card answers with events: 'F' + 4 bytes (a good frame: the sensorpack word) or 'X' + why (1 CRC, 2 format, 3 address, 4 truncated).
Run (Alan's machine): cd ~/Imago-Unicell-score/s-core; nix shell nixpkgs#openocd -c python3 $HOME/Imago-FPGA-Explorations/gps-chain/builds/wfsens5/card/wfmb_card_v1.py        (--selftest: against a model of the card, no hardware)
Steps: (1) 16 good frames, one per id, one value each, one write each; (2) bad frames one at a time (CRC, function, byte count, address, truncated); (3) three good frames in ONE write (back to back, no gap); (4) a bad frame followed at once by a good one in the same write (the good one is eaten by the hunt, as designed); (5) the sensorpack workshop scenario: its Modbus words as frames, 100 of them, every word checked against sensorpack's own word().
Honest scope: this shows the parser working on the card from bytes the host sends through the JTAG link. It is NOT a UART: no pin, no baud rate, no real bus timing; the real receiver is the next step."""
import os, sys, time, random, json
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(HERE)
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
sys.path.insert(0, CORE); sys.path.insert(0, os.path.join(B, 'model'))
SP = os.path.join(B, '..', '..', '..', 'sensorpack'); sys.path.insert(0, SP)
import modbus_rx_model_v1 as M, sp_protocols_v1 as P
IR_USER4 = 0x23
LOG = []
def say(s): print(s); LOG.append(s)
class ModelSerial:
    """the card, as a model: each write is followed by a long quiet (gap); events go to an outbox"""
    def __init__(self): self.out = bytearray()
    def write(self, b):
        ev, _ = M.run([('b', x) for x in b] + [('gap',)])
        for k, v in ev: self.out += (b'F' + v.to_bytes(4, 'little')) if k == 'ok' else (b'X' + bytes([v]))
    def flush(self): pass
    def reset_input_buffer(self): pass
    def read(self, n): r = bytes(self.out[:n]); del self.out[:n]; return r
    def close(self): pass
def open_link():
    import jtagport_v3 as jp
    sc = jp.FastOpenOcdScanner('jtag'); sc.cmd('irscan %s 0x%02x' % (sc.tap, IR_USER4))
    return jp.JtagSerial('jtag', timeout=1, scanner=sc)
def rd_n(s, n, t=3.0):
    got = b''; t0 = time.time()
    while len(got) < n and time.time() - t0 < t: got += s.read(n - len(got))
    return got
def expect_bytes(items):
    ev, _ = M.run(items); b = b''
    for k, v in ev: b += (b'F' + v.to_bytes(4, 'little')) if k == 'ok' else (b'X' + bytes([v]))
    return b, ev
def send(s, data, quiet_after=True):
    """write the bytes (at most 27 so that they go out in one scan), then read exactly the events the model expects; returns (ok, got, want)"""
    assert len(data) <= 27
    want, ev = expect_bytes([('b', x) for x in data] + [('gap',)])
    s.write(bytes(data)); s.flush(); got = rd_n(s, len(want))
    return got == want, got, want
def frame(addr, func, n, val, crc_xor=0):
    body = bytes([addr, func, n]) + (val & ((1 << (8 * n)) - 1)).to_bytes(n, 'big'); c = P.crc16_modbus(body) ^ crc_xor
    return body + c.to_bytes(2, 'little')
def main():
    selftest = '--selftest' in sys.argv; s = ModelSerial() if selftest else open_link(); bad = 0
    if not selftest:
        for _ in range(3): s.reset_input_buffer()
    say('== Modbus RTU parser over JTAG user register 4, %s, %s ==' % ('SELFTEST (model)' if selftest else 'card', time.strftime('%Y-%m-%d %H:%M')))
    rr = random.Random(11)
    # 1. good frames, one per id
    n1 = 0
    for a in range(1, 17):
        ok, got, want = send(s, frame(a, 3, 4, rr.randint(-100000, 100000)))
        if not ok: n1 += 1; say('   id %d: got %r want %r' % (a - 1, got, want))
    bad += n1; say('1. 16 good frames (ids 0..15), one write each: %d wrong' % n1)
    # 2. bad frames
    cases = [('bad CRC', frame(3, 3, 4, 777, crc_xor=0x0101)), ('function 6', frame(3, 6, 4, 5)), ('byte count 3', frame(3, 3, 3, 5)), ('address 0', frame(0, 3, 4, 5)), ('address 17', frame(17, 3, 4, 5)), ('truncated (5 bytes)', frame(3, 3, 4, 5)[:5]), ('function 4, 2 bytes, good', frame(2, 4, 2, -7)), ('saturating value', frame(5, 3, 4, 0x7FFFFFFF))]
    n2 = 0
    for name, fr in cases:
        ok, got, want = send(s, fr)
        if not ok: n2 += 1
        say('   %-26s got %-12s want %-12s %s' % (name, got.hex(), want.hex(), 'ok' if ok else 'WRONG'))
    bad += n2; say('2. bad and edge frames, one write each: %d wrong' % n2)
    # 3. three good frames in one write
    ok, got, want = send(s, frame(1, 3, 4, 11) + frame(2, 3, 4, -22) + frame(16, 4, 2, 33)); n3 = 0 if ok else 1; bad += n3
    say('3. three good frames back to back in one write (27 bytes): %s' % ('3 events in order, all correct' if ok else 'WRONG got %r want %r' % (got, want)))
    # 4. bad frame then good frame at once
    ok, got, want = send(s, frame(3, 3, 4, 5, crc_xor=1) + frame(4, 3, 4, 6)); n4 = 0 if ok else 1; bad += n4
    say('4. bad CRC frame then a good one in the same write: %s (the good one is thrown away by the hunt, one X event only)' % ('as the model says' if ok else 'WRONG got %r want %r' % (got, want)))
    # 5. sensorpack scenario
    import sp_core_v1 as C, sp_pack_v1 as SPK
    sc = json.load(open(os.path.join(SP, 'scenarios', 'workshop_v1.json'))); frames = SPK.build(sc).run(sc['duration_ms']); words = [w for w in C.words_of(frames) if (w >> 25) & 7 == 2][:100]
    n5 = 0
    for w in words:
        cid, _, counts = C.unword(w); fr = P.Modbus([cid]).encode([(cid, counts)], 0, 0); ok, got, want = send(s, fr)
        if not ok or got != b'F' + w.to_bytes(4, 'little'): n5 += 1
    bad += n5; say('5. sensorpack workshop scenario: %d Modbus words sent as frames, %d wrong (each answer compared with sensorpack\'s own word)' % (len(words), n5))
    time.sleep(0.5); extra = s.read(8); n6 = 1 if extra else 0; bad += n6; say('6. nothing extra left in the card\'s outbox: %s' % ('yes' if not extra else 'NO: %r' % extra))
    s.close(); say('MODBUS PARSER CARD TEST %s' % ('PASS' if not bad else 'FAIL (%d)' % bad))
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
