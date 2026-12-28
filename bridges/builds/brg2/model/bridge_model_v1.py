"""bridge_model_v1.py (bridges, build brg1): what Modbus in -> word -> Modbus out must do. Bursts of bytes in (a pause after each); out: the frames sent, the reasons of the refused
frames (X) and words (N), and the counters. Written from the Modbus frame rules, with sensorpack's CRC, not from the Verilog."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "../../../../sensorpack"))
from sp_protocols_v1 import crc16_modbus
USE, FN4, TWO = 1, 2, 4
def frame(ch, entry, value):
    n = 2 if entry & TWO else 4; body = bytes([ch + 1, 4 if entry & FN4 else 3, n]) + (value & ((1 << 8 * n) - 1)).to_bytes(n, "big")
    return body + crc16_modbus(body).to_bytes(2, "little")
def parse(burst, tin):
    """-> [("ok", channel, value) or ("bad", why)]"""
    out = []; i = 0; L = len(burst)
    while i < L:
        r = burst[i:]
        if not 1 <= r[0] <= 16: return out + [("bad", 3)]
        if len(r) > 1 and r[1] not in (3, 4) or len(r) > 2 and r[2] not in (2, 4): return out + [("bad", 2)]
        if len(r) < 3 or len(r) < 5 + r[2]: return out + [("bad", 4)]
        n = r[2]; f = r[:5 + n]; i += 5 + n
        if crc16_modbus(f[:-2]) != int.from_bytes(f[-2:], "little"): return out + [("bad", 1)]
        ch = f[0] - 1; v = int.from_bytes(f[3:3 + n], "big", signed=True)
        if tin[ch] != USE | (FN4 if f[1] == 4 else 0) | (TWO if n == 2 else 0): out.append(("bad", 6))
        elif not -(1 << 23) <= v < 1 << 23: out.append(("bad", 5))
        else: out.append(("ok", ch, v))
    return out
class Bridge:
    def __init__(s): s.tin = [0] * 16; s.tout = [0] * 16; s.zero()
    def zero(s): s.frames = []; s.X = []; s.N = []; s.passed = 0
    def burst(s, b):
        for e in parse(bytes(b), s.tin):
            if e[0] == "bad": s.X.append(e[1]); continue
            s.passed += 1; _, ch, v = e; t = s.tout[ch]
            if not t & USE: s.N.append(1 << 4 | ch)
            elif t & TWO and not -(1 << 15) <= v < 1 << 15: s.N.append(2 << 4 | ch)
            else: s.frames.append(frame(ch, t, v))
    def counters(s): return [s.passed] + [s.X.count(k) for k in (1, 2, 3, 4, 5, 6)] + [len(s.frames), sum(x >> 4 == 1 for x in s.N), sum(x >> 4 == 2 for x in s.N), 0]
