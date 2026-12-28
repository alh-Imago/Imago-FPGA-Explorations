"""bridge_model_v2.py (bridges, build brg2): Modbus in, up to four copies of each word, three lines out (0 Modbus, 1 and 2 NMEA). Uses bridge_model_v1.py (build brg1) for the Modbus rules."""
from bridge_model_v1 import parse, frame, USE, FN4, TWO
from sp_protocols_v1 import nmea_sum
def route(line, ch): return 0x80 | line << 4 | ch
def sentence(ch, v): body = "PSNS,%d,%d" % (ch, v); return ("$%s*%02X\r\n" % (body, nmea_sum(body))).encode()
class Bridge:
    def __init__(s): s.t = [[0] * 16 for _ in range(4)]; s.r = [0] * 64; s.zero()
    def zero(s): s.L = [[], [], []]; s.X = []; s.N = [[], [], []]; s.Q = []; s.passed = 0
    def burst(s, b):
        for e in parse(bytes(b), s.t[0]):
            if e[0] == "bad": s.X.append(e[1]); continue
            s.passed += 1; _, ch, v = e; rs = [x for x in s.r[4 * ch:4 * ch + 4] if x & 0x80]
            if not rs: s.Q.append(ch)
            for x in rs:
                p = x >> 4 & 3; c = x & 15; t = s.t[p + 1][c]
                if not t & USE: s.N[p].append(1 << 4 | c)
                elif p == 0 and t & TWO and not -(1 << 15) <= v < 1 << 15: s.N[p].append(2 << 4 | c)
                else: s.L[p].append(frame(c, t, v) if p == 0 else sentence(c, v))
    def counters(s): return [s.passed] + [s.X.count(k) for k in range(1, 7)] + [x for p in range(3) for x in (len(s.L[p]), sum(a >> 4 == 1 for a in s.N[p]), sum(a >> 4 == 2 for a in s.N[p]))] + [len(s.Q), 0]
    def result(s): return (s.L, s.X, s.N, s.Q, s.counters())
class Reader:
    """the pairs from the card, put back together"""
    def __init__(s): s.clear()
    def clear(s): s.L = [[], [], []]; s.cur = [b"", b"", b""]; s.X = []; s.N = [[], [], []]; s.Q = []; s.dots = b""; s.v = b""; s.c = b""; s.odd = b""
    def pair(s, k, x):
        if chr(k) in "abcABC":
            p = (k & 31) - 1; s.cur[p] += bytes([x])
            if k < 97: s.L[p].append(s.cur[p]); s.cur[p] = b""
        elif k == 88: s.X.append(x)
        elif 78 <= k <= 80: s.N[k - 78].append(x)
        elif k == 81: s.Q.append(x)
        elif k == 46: s.dots += bytes([x])
        elif k == 118: s.v += bytes([x])
        elif k == 115: s.c += bytes([x])
        else: s.odd += bytes([k, x])
    def counters(s): return [s.c[i] | s.c[i + 1] << 8 for i in range(0, len(s.c) - 1, 2)]
    def result(s): return (s.L, s.X, s.N, s.Q, s.counters())
