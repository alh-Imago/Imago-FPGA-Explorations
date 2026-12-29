"""bridge_model_v4.py (bridges, build brg4): Modbus, CAN and NMEA in, one line of NMEA text out. What each line in must give is foretold exactly. In which order the lines are merged depends on time, so the
account is kept for each place on the way out (one channel, one entry of its list): every reading was sent there, in order, or reported as not sent."""
import re
from bridge_model_v1 import frame, USE, FN4, TWO, parse as parse_modbus
from sp_protocols_v1 import crc15_can, _bits, nmea_sum
MODBUS, CAN, NMEA = 0, 1, 2
def out(num): return 1 << 12 | num
def fits(v): return -(1 << 23) <= v < 1 << 23
def can_frame(ident, v, seq):
    d = (v & 0xFFFFFFFF).to_bytes(4, "big") + (seq & 0xFFFF).to_bytes(2, "big"); return bytes([ident >> 8, ident & 255, 6]) + d + can_crc(ident, d).to_bytes(2, "big")
def can_crc(ident, d): return crc15_can([0] + _bits(ident, 11) + [0, 0, 0] + _bits(len(d), 4) + [b for x in d for b in _bits(x, 8)])
def sentence(num, v): body = "PSNS,%d,%d" % (num, v); return ("$%s*%02X\r\n" % (body, nmea_sum(body))).encode()
WHOLE = re.compile(r"\$(PSNS,([0-9]{1,2}),(-?[0-9]+))\*([0-9A-F]{2})\r\n"); part = r"\r?"
for x in ("[0-9A-F]", "[0-9A-F]", r"\*", "-?[0-9]+", ",", "[0-9]{1,2}", ",", "S", "N", "S", "P"): part = "(-|%s(%s)?)?" % (x, part) if x.startswith("-") else "(%s(%s)?)?" % (x, part)
BEGUN = re.compile(r"\$" + part)
def parse_nmea(burst):
    t = burst.decode("latin1"); res = []; i = t.find("$"); i = len(t) if i < 0 else i
    if i: res.append(("bad", 2))
    while i < len(t):
        j = t.find("$", i + 1); j = len(t) if j < 0 else j; seg = t[i:j]; i = j; m = WHOLE.match(seg)
        if not m: res.append(("bad", 4 if BEGUN.fullmatch(seg) else 2)); continue
        v = int(m[3]); digits = len(m[3].lstrip("-"))
        res.append(("bad", 1) if int(m[4], 16) != nmea_sum(m[1]) else ("bad", 3) if int(m[2]) > 15 else ("bad", 5) if digits > 7 or not fits(v) else ("ok", int(m[2]), v))
        if m.end() < len(seg): res.append(("bad", 2))
    return res
class Bridge:
    def __init__(s): s.t = [[0] * 16 for _ in range(3)]; s.map = [0] * 64; s.r = [0] * 64; s.newest = 0; s.last = {}; s.zero()
    def zero(s): s.R = []; s.X = [[], [], []]; s.J = []; s.U = [[], [], []]; s.ok = [0, 0, 0]; s.none = []
    def parse_can(s, b):
        res = []; i = 0
        while i < len(b):
            f = b[i:i + 11]; i += 11
            if f[0] > 7 or (len(f) > 2 and f[2] != 6): return res + [("bad", 2)]
            if len(f) < 11: return res + [("bad", 4)]
            ident = f[0] << 8 | f[1]; d = f[3:9]
            if can_crc(ident, d) != int.from_bytes(f[9:], "big"): res.append(("bad", 1)); continue
            if 1 << 11 | ident not in s.t[CAN]: res.append(("bad", 3)); continue
            n = s.t[CAN].index(1 << 11 | ident); q = int.from_bytes(d[4:], "big"); v = int.from_bytes(d[:4], "big", signed=True)
            if n in s.last and q != (s.last[n] + 1) & 0xFFFF: s.J.append(CAN << 4 | n)
            s.last[n] = q; res.append(("ok", n, v) if fits(v) else ("bad", 5))
        return res
    def burst(s, line, b):
        b = bytes(b)
        for e in (parse_modbus(b, s.t[MODBUS]) if line == MODBUS else s.parse_can(b) if line == CAN else parse_nmea(b)):
            if e[0] == "bad": s.X[line].append(line << 4 | e[1]); continue
            s.ok[line] += 1; _, n, v = e; m = s.map[line << 4 | n]
            if not m & 16: s.U[line].append(line << 4 | n); continue
            ch = m & 15; outs = [(k, x & 15) for k, x in enumerate(s.r[4 * ch:4 * ch + 4]) if x >> 12 & 1]; s.R.append((ch, v, outs))
            if not outs: s.none.append(ch)
    def due(s): return sum(len(o) for *_, o in s.R)
    def refusals(s): return sum(map(len, s.X)) + len(s.J) + sum(map(len, s.U)) + len(s.none)
class Reader:
    def __init__(s): s.clear()
    def clear(s): s.text = b""; s.E = {k: [] for k in "XJUWGFQ"}; s.dots = b""; s.v = b""; s.c = b""; s.odd = b""
    def pair(s, k, x):
        q = chr(k)
        if q == "a": s.text += bytes([x])
        elif q in s.E: s.E[q].append(x)
        elif q == ".": s.dots += bytes([x])
        elif q == "v": s.v += bytes([x])
        elif q == "s": s.c += bytes([x])
        else: s.odd += bytes([k, x])
    def lines(s): return s.text.split(b"\n")[:-1]
    def refusals(s): return sum(len(s.E[q]) for q in "XJUQ")
    def counters(s): return [s.c[i] | s.c[i + 1] << 8 for i in range(0, len(s.c) - 1, 2)]
    def accounted(s, m):
        w = [sum(x >> 12 & 1 for x in m.r[4 * c:4 * c + 4]) for c in range(16)]
        return s.text.count(b"\n") + sum(bin(x >> 4).count("1") for q in "WG" for x in s.E[q]) + sum(w[x] for x in s.E["F"])
NAMES = "modbus_ok modbus_bad can_ok can_bad nmea_ok nmea_bad jumps no_channel sent replaced gave_up buffer_full no_out peak lost".split()
def check(g, m):
    """'' or what is wrong. Each number on the line out must be used by one place (channel, entry) only"""
    if g.odd or not (g.text == b"" or g.text.endswith(b"\r\n")): return "odd bytes"
    for i, n in enumerate(("Modbus", "CAN", "NMEA")):
        if [x for x in g.E["X"] if x >> 4 == i] != m.X[i]: return "frames refused on the %s line: %s, wanted %s" % (n, [x & 7 for x in g.E["X"] if x >> 4 == i][:20], [x & 7 for x in m.X[i]][:20])
        if [x for x in g.E["U"] if x >> 4 == i] != m.U[i]: return "readings without a channel on the %s line" % n
    if g.E["J"] != m.J: return "sequence jumps %s, wanted %s" % (g.E["J"], m.J)
    if sorted(g.E["Q"]) != sorted(m.none): return "channels without an out"
    want = {}
    for ch, v, outs in m.R:
        for k, num in outs: want.setdefault(num, []).append((sentence(num, v), ch, k))
    got = {n: [] for n in want}
    for l in g.lines():
        try: got[int(l.split(b",")[1])].append(l + b"\n")
        except (KeyError, ValueError, IndexError): return "unexpected line %r" % l
    miss = {}
    for num, w in want.items():
        if len({(c, k) for _, c, k in w}) > 1: return "the test uses number %d twice" % num
        it = iter(w)
        for f in got[num]:
            for x, c, k in it:
                if x == f: break
                miss[c, k] = miss.get((c, k), 0) + 1
            else: return "number %d: %r is wrong or out of order" % (num, f)
        for x, c, k in it: miss[c, k] = miss.get((c, k), 0) + 1
    rep = {}
    for x in g.E["W"] + g.E["G"]:
        for k in range(4):
            if x >> 4 >> k & 1: rep[x & 15, k] = rep.get((x & 15, k), 0) + 1
    for c in g.E["F"]:
        for k in range(4):
            if m.r[4 * c + k] >> 12 & 1: rep[c, k] = rep.get((c, k), 0) + 1
    if miss != rep: return "not sent %s, but reported %s" % (miss, rep)
    if any(not m.newest >> (x & 15) & 1 for x in g.E["W"]): return "a reading replaced on a channel where every one counts"
    b = lambda q: sum(bin(x >> 4).count("1") for x in g.E[q]); c = g.counters(); w = [y for i in range(3) for y in (m.ok[i], len(m.X[i]))] + [len(m.J), sum(map(len, m.U)), len(g.lines()), b("W"), b("G"), len(g.E["F"]), len(m.none)]
    if c[:13] != w: return "counters %s, wanted %s" % (dict(zip(NAMES, c)), w)
    return "%d lost inside" % c[14] if c[14] else ""
