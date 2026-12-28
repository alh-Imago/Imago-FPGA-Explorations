"""bridge_model_v3.py (bridges, build brg3): Modbus in, two CAN buses out, through the buffer that keeps a reading once with a mark for each out.
When a reading is replaced, given up or refused depends on time, so the model does not foretell it. It knows every frame that every reading should give and check() demands that each one was either sent
(right, and in order on its bus) or reported as not sent, never both and never neither. The sequence number in the frame tells which reading it is."""
from bridge_model_v1 import parse, frame, USE, FN4, TWO
from sp_protocols_v1 import crc15_can, _bits
def out(bus, ident): return 1 << 12 | bus << 11 | ident
def can_frame(ident, v, seq):
    data = (v & 0xFFFFFFFF).to_bytes(4, "big") + (seq & 0xFFFF).to_bytes(2, "big"); bits = [0] + _bits(ident, 11) + [0, 0, 0] + _bits(6, 4) + [b for x in data for b in _bits(x, 8)]
    return bytes([ident >> 8, ident & 255, 6]) + data + crc15_can(bits).to_bytes(2, "big")
class Bridge:
    def __init__(s): s.tin = [0] * 16; s.r = [0] * 64; s.newest = 0; s.zero()
    def zero(s): s.R = []; s.X = []; s.seq = [0] * 16; s.noroute = []
    def burst(s, b):
        for e in parse(bytes(b), s.tin):
            if e[0] == "bad": s.X.append(e[1]); continue
            _, ch, v = e; outs = [(k, x >> 11 & 1, x & 2047) for k, x in enumerate(s.r[4 * ch:4 * ch + 4]) if x >> 12 & 1]; s.R.append((ch, s.seq[ch], v, outs)); s.seq[ch] += 1
            if not outs: s.noroute.append(ch)
    def due(s): return sum(len(o) for *_, o in s.R)
class Reader:
    def __init__(s): s.clear()
    def clear(s): s.L = [[], []]; s.cur = [b"", b""]; s.X = []; s.E = {k: [] for k in "WGFQ"}; s.dots = b""; s.v = b""; s.c = b""; s.odd = b""
    def pair(s, k, x):
        q = chr(k)
        if q in "abAB":
            p = (k & 31) - 1; s.cur[p] += bytes([x])
            if k < 97: s.L[p].append(s.cur[p]); s.cur[p] = b""
        elif q == "X": s.X.append(x)
        elif q in s.E: s.E[q].append(x)
        elif q == ".": s.dots += bytes([x])
        elif q == "v": s.v += bytes([x])
        elif q == "s": s.c += bytes([x])
        else: s.odd += bytes([k, x])
    def counters(s): return [s.c[i] | s.c[i + 1] << 8 for i in range(0, len(s.c) - 1, 2)]
    def accounted(s, m):
        """copies sent or reported so far (a refused reading counts for all its outs)"""
        w = {c: bin(sum(1 << k for k in range(4) if m.r[4 * c + k] >> 12 & 1)).count("1") for c in range(16)}
        return sum(map(len, s.L)) + sum(bin(x >> 4).count("1") for q in "WG" for x in s.E[q]) + sum(w[x] for x in s.E["F"])
NAMES = "passed bad_CRC bad_format bad_address cut_short over_24_bits not_as_table sent0 sent1 replaced gave_up buffer_full no_out peak lost".split()
def check(g, m):
    """'' or what is wrong. The out list must not have changed since the counters were set to 0"""
    if g.odd or any(g.cur): return "odd bytes"
    if g.X != m.X: return "refused frames"
    if g.E["Q"] != m.noroute: return "channels without an out"
    miss = {}
    for bus in (0, 1):
        want = [(can_frame(i, v, q), c, k) for c, q, v, o in m.R for k, b, i in o if b == bus]; it = iter(want)
        for f in g.L[bus]:
            for w, c, k in it:
                if w == f: break
                miss[c, k] = miss.get((c, k), 0) + 1
            else: return "bus %d: frame %s is wrong or out of order" % (bus, f.hex())
        for w, c, k in it: miss[c, k] = miss.get((c, k), 0) + 1
    rep = {}
    for x in g.E["W"] + g.E["G"]:
        for k in range(4):
            if x >> 4 >> k & 1: rep[x & 15, k] = rep.get((x & 15, k), 0) + 1
    for c in g.E["F"]:
        for k in range(4):
            if m.r[4 * c + k] >> 12 & 1: rep[c, k] = rep.get((c, k), 0) + 1
    if miss != rep: return "not sent %s, but reported %s" % (miss, rep)
    if any(not m.newest >> (x & 15) & 1 for x in g.E["W"]): return "a reading replaced on a channel where every one counts"
    b = lambda q: sum(bin(x >> 4).count("1") for x in g.E[q]); c = g.counters(); w = [len(m.R)] + [m.X.count(k) for k in range(1, 7)] + [len(g.L[0]), len(g.L[1]), b("W"), b("G"), len(g.E["F"]), len(g.E["Q"])]
    if c[:13] != w: return "counters %s, wanted %s" % (dict(zip(NAMES, c)), w)
    return "%d lost inside" % c[14] if c[14] else ""
