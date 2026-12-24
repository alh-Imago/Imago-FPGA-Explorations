# modbus_rx_model_v1.py (build wfsens5): byte-level Python model of wf_modbus_rx_v1.v. Input: a list of items, ('b', byte) or ('gap',) (line quiet for at least GAP clocks). Output: list of ('ok', word) / ('bad', why) in order, plus the counters.
# why: 1 CRC, 2 format, 3 address, 4 truncated (quiet in the middle of a frame).
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from sp_protocols_v1 import crc16_modbus
def run(items):
    out = []; cnt = dict(ok=0, crc=0, fmt=0, addr=0, trunc=0, sat=0, gap=0)
    st = 'ADDR'; buf = []
    def reset(): nonlocal st, buf; st = 'ADDR'; buf = []
    for it in items:
        if it[0] == 'gap':
            if st != 'ADDR':
                if st != 'HUNT': out.append(('bad', 4)); cnt['trunc'] += 1
                cnt['gap'] += 1
            reset(); continue
        b = it[1]
        if st == 'HUNT': continue
        if st == 'ADDR':
            if 1 <= b <= 16: buf = [b]; st = 'FUNC'
            else: out.append(('bad', 3)); cnt['addr'] += 1; st = 'HUNT'
        elif st == 'FUNC':
            if b in (3, 4): buf.append(b); st = 'CNT'
            else: out.append(('bad', 2)); cnt['fmt'] += 1; st = 'HUNT'
        elif st == 'CNT':
            if b in (2, 4): buf.append(b); st = 'DATA'
            else: out.append(('bad', 2)); cnt['fmt'] += 1; st = 'HUNT'
        elif st == 'DATA':
            buf.append(b)
            if len(buf) == 3 + buf[2]: st = 'CRCL'
        elif st == 'CRCL': buf.append(b); st = 'CRCH'
        elif st == 'CRCH':
            buf.append(b); crc = crc16_modbus(bytes(buf[:-2])); got = buf[-2] | (buf[-1] << 8)
            if got == crc:
                n = buf[2]; v = int.from_bytes(bytes(buf[3:3 + n]), 'big'); v = v - (1 << (8 * n)) if v & (1 << (8 * n - 1)) else v
                sat = v > 0x7FFFFF or v < -0x800000; c = max(-0x800000, min(0x7FFFFF, v))
                out.append(('ok', ((buf[0] - 1) << 28) | (2 << 25) | (c & 0xFFFFFF))); cnt['ok'] += 1; cnt['sat'] += sat; reset()
            else: out.append(('bad', 1)); cnt['crc'] += 1; st = 'HUNT'
    return out, cnt
