"""picker_model_v2.py (bridges, picker): picker_model_v1.py, also for protocol parts from the library: what a generated bridge must do, put together from a part for each protocol, as the hardware is put together from blocks. Written from the frame rules and sensorpack, not from the Verilog.
What the lines in must give is foretold exactly. Merging and dropping depend on time, so an account is kept for each place (line out, address): every reading was sent there, right and in order, or reported as not sent."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "../builds/brg4/model"), os.path.join(HERE, "../../sensorpack")]
import bridge_model_v4 as B
from sp_protocols_v1 import nmea_sum
import gen_bridge_v2 as G
EDGE = [0, 1, -1, 9, 10, -10, 999999, 1000000, 32767, 32768, -32768, -32769, (1 << 23) - 1, -1 << 23]
nm = lambda b: ("$%s*%02X\r\n" % (b, nmea_sum(b))).encode()
class Modbus:
    @staticmethod
    def parse(b, m, i): return [e if e[0] == "bad" else e for e in B.parse_modbus(b, m.t[i])]
    @staticmethod
    def good(m, i, n, v): e = m.t[i][n]; return B.frame(n, e, (v + 32768) % 65536 - 32768 if e & 4 else v)
    @staticmethod
    def odd(m, i, n): e = m.t[i][n]; return [B.frame(n, e ^ 2, 7), B.frame(n, e ^ 4, 7), b"\x11\x03\x04", b"\x00", B.frame(n, e, 5)[:-1], B.frame(n, e, 5) + b"\x63"] + ([] if e & 4 else [B.frame(n, e, 1 << 23), B.frame(n, e, -(1 << 23) - 1)])
    @staticmethod
    def render(ident, v, seq): return None if ident & 32 and not -(1 << 15) <= v < 1 << 15 else B.frame(ident & 15, 1 | (ident >> 4 & 1) << 1 | (ident >> 5 & 1) << 2, v)
    @staticmethod
    def key(ident): return ident & 15
    @staticmethod
    def split(b): n = 5 + b[2] if len(b) > 2 else 99; return (b[:n], b[0] - 1, b[n:]) if len(b) >= n else None
class Nmea:
    @staticmethod
    def parse(b, m, i): return B.parse_nmea(b)
    @staticmethod
    def good(m, i, n, v): return B.sentence(n, v)
    @staticmethod
    def odd(m, i, n):
        x = bytearray(B.sentence(n, 123)); x[7] ^= 1
        return [bytes(x), B.sentence(n, 5).replace(b"*", b"5*"), B.sentence(n, 5)[:8] + B.sentence(n, 6), b"hello", B.sentence(n, 5)[:-1]] + [nm(b) for b in ("PSNS,16,5", "PSNS,%d,8388608" % n, "PSNS,%d,-8388609" % n, "PSNS,%d,00000005" % n, "PSNS,%d,0000005" % n, "PSNS,%d,-0" % n, "PSNS,%d," % n, "PSNS,,5", "PSNS,%d,--5" % n, "PSNS,123,4", "GPGLL,1,5")]
    @staticmethod
    def render(ident, v, seq): return B.sentence(ident, v)
    @staticmethod
    def key(ident): return ident
    @staticmethod
    def split(b):
        k = b.find(b"\n")
        if k < 0: return None
        try: return b[:k + 1], int(b[:k].split(b",")[1]), b[k + 1:]
        except (ValueError, IndexError): return b[:k + 1], -1, b[k + 1:]
class Can:
    @staticmethod
    def parse(b, m, i): h = m.can[i]; h.t[B.CAN] = m.t[i]; h.J = []; r = h.parse_can(b); m.J[i] += [i << 4 | x & 15 for x in h.J]; return r
    @staticmethod
    def good(m, i, n, v): q = m.sent[i, n] = m.sent.get((i, n), 77 * n) + 1 & 0xFFFF; return B.can_frame(m.t[i][n] & 2047, v, q)
    @staticmethod
    def odd(m, i, n):
        d = m.t[i][n] & 2047; o = next(x for x in (d ^ 0x400, d ^ 0x200, d ^ 0x100, d ^ 0x300, d ^ 0x500) if 1 << 11 | x not in m.t[i]); f = B.can_frame(d, 5, 9); m.sent.pop((i, n), None)
        return [B.can_frame(o, 1, 1), B.can_frame(d, 1 << 23, 5), B.can_frame(d, -(1 << 23) - 1, 6), B.can_frame(d, 3, 900), f[:10], b"\x08" + f[1:], f[:2] + b"\x05" + f[3:], f[:-1] + bytes([f[-1] ^ 1])]
    @staticmethod
    def render(ident, v, seq): return B.can_frame(ident, v, seq & 0xFFFF)
    @staticmethod
    def key(ident): return ident
    @staticmethod
    def split(b): return (b[:11], b[0] << 8 | b[1], b[11:]) if len(b) >= 11 else None
class Described:
    """a part from the library: its own description (library_v1.Frame) is the model"""
    def __init__(s, f): s.f = f
    def parse(s, b, m, i):
        r = []
        for x in s.f.read(b):
            if x[0] == "bad": r.append(("bad", x[1])); continue
            _, a, v, c, _ = x; e = 1 << 11 | a
            if a > 2047 or e not in m.t[i]: r.append(("bad", 3)); continue
            n = m.t[i].index(e); last = m.ctr[i]
            if s.f.c:
                if n in last and c != (last[n] + 1) & (1 << 8 * s.f.cb) - 1: m.J[i].append(i << 4 | n)
                last[n] = c
            r.append(("bad", 5) if v is None else ("ok", n, v))
        return r
    def value(s, v): f = s.f; return v if f.fits(v) else (v + (1 << 8 * f.vb - 1)) % (1 << 8 * f.vb) - (1 << 8 * f.vb - 1) if f.signed else v % (1 << min(8 * f.vb, 23))
    def good(s, m, i, n, v): q = m.sent[i, n] = m.sent.get((i, n), 77 * n) + 1 & 0xFFFF; return s.f.build(m.t[i][n] & 2047, s.value(v), q)
    def odd(s, m, i, n):
        f = s.f; a = m.t[i][n] & 2047; g = f.build(a, 5, 9); r = [f.build(a, 1 << 23, 3, True), f.build(a, -(1 << 23) - 1, 4, True), g[:-1], g + g[:len(g) // 2], b"\x00", g[:1] + g, bytes([g[0] ^ 1]) + g[1:], g[:len(g) // 2] + g[len(g) // 2 + 1:]]
        if f.a: r.append(f.build(next(x for x in range(256) if 1 << 11 | x not in m.t[i]), 5, 9))
        m.sent.pop((i, n), None); return [x[:64] for x in r]
    def render(s, ident, v, seq): return s.f.build(ident, v, seq)
    def key(s, ident): return ident
    def split(s, b):
        f = s.f
        if f.text:
            t = f.fix(f.f[-1]); k = b.find(t, 1)
            while k >= 0:                                                        # the end mark may occur inside, so take the first end that makes a message
                r = f.read(b[:k + len(t)])
                if len(r) == 1 and r[0][0] == "msg": return b[:k + len(t)], r[0][1], b[k + len(t):]
                k = b.find(t, k + 1)
            return None
        n = len(f.st)
        if len(b) < n: return None
        r = f.read(b[:n]); return b[:n], r[0][1] if r and r[0][0] == "msg" else -1, b[n:]
PROT = {"modbus_rtu": Modbus, "nmea_psns": Nmea, "sensorpack_can": Can}
def prot(l): return Described(l.f) if l.f else PROT[l.p]
class Model:
    """starts with the settings of the spec, as the chip does"""
    def __init__(s, design):
        s.d = design; s.t = [list(x) for x in design.table]; s.map = list(design.map); s.r = list(design.list); s.newest = design.newest; s.seq = [0] * 16; s.sent = {}; s.can = [B.Bridge() for _ in range(4)]; s.ctr = [{} for _ in range(4)]; s.zero()
    def zero(s): s.R = []; s.X = [[] for _ in range(4)]; s.J = [[] for _ in range(4)]; s.U = [[] for _ in range(4)]; s.none = []
    def good(s, i, n, v): return prot(s.d.ins[i]).good(s, i, n, v)
    def burst(s, i, b):
        for e in prot(s.d.ins[i]).parse(bytes(b), s, i):
            if e[0] == "bad": s.X[i].append(i << 4 | e[1]); continue
            _, n, v = e; m = s.map[i << 4 | n]
            if not m & 16: s.U[i].append(i << 4 | n); continue
            ch = m & 15; outs = [(k, x >> 11 & 3, x & 2047) for k, x in enumerate(s.r[4 * ch:4 * ch + 4]) if x >> 13]; s.R.append((ch, v, s.seq[ch], outs)); s.seq[ch] += 1
            if not outs: s.none.append(ch)
    def due(s): return sum(len(o) for *_, o in s.R)
    def refusals(s): return sum(map(len, s.X + s.J + s.U)) + len(s.none)
class Reader:
    """the pairs from the player, put back together"""
    def __init__(s, design): s.d = design; s.dots = b""; s.v = b""; s.rest = None; s.clear()
    def clear(s): s.b = [b""] * 4; s.F = [[] for _ in range(4)]; s.E = {k: [] for k in "XJUNWGFQ"}; s.c = b""; s.odd = b""
    def pair(s, k, x):
        q = chr(k)
        if "a" <= q < "abcde"[len(s.d.outs)]:
            j = k - 97; s.b[j] += bytes([x])
            while True:
                r = prot(s.d.outs[j]).split(s.b[j])
                if not r: break
                s.F[j].append((r[1], r[0])); s.b[j] = r[2]
        elif q in s.E: s.E[q].append(x)
        elif q == ".": s.dots += bytes([x])
        elif q == "v": s.v += bytes([x])
        elif q == "i": s.rest = x
        elif q == "s": s.c += bytes([x])
        else: s.odd += bytes([k, x])
    def frames(s): return sum(map(len, s.F))
    def refusals(s): return sum(len(s.E[q]) for q in "XJUQ")
    def accounted(s, m): w = [sum(x >> 13 for x in m.r[4 * c:4 * c + 4]) for c in range(16)]; return s.frames() + len(s.E["N"]) + sum(bin(x >> 4).count("1") for q in "WG" for x in s.E[q]) + sum(w[x] for x in s.E["F"])
    def lost(s): return s.c[0] | s.c[1] << 8
    def used(s): return s.c[2]
def places(m):
    """{(line out, key): [(frame or None, channel, entry)]}: what is due at each place"""
    w = {}
    for ch, v, q, outs in m.R:
        for k, j, ident in outs: P = prot(m.d.outs[j]); w.setdefault((j, P.key(ident)), []).append((P.render(ident, v, q), ch, k))
    return w
def check(g, m):
    """'' or what is wrong"""
    if g.odd or any(g.b): return "odd bytes %r %r" % (g.odd[:20], g.b)
    for i, l in enumerate(m.d.ins):
        for q, want, what in (("X", m.X, "refused frames"), ("J", m.J, "sequence jumps"), ("U", m.U, "readings without a channel")):
            a = [x for x in g.E[q] if x >> 4 == i]
            if a != want[i]: return "%s on line in '%s': %s, wanted %s" % (what, l.name, [x & 15 for x in a][:20], [x & 15 for x in want[i]][:20])
    if sorted(g.E["Q"]) != sorted(m.none): return "readings of a channel that goes nowhere"
    want = places(m); got = {}; miss = {}; rep = {}; owner = {p: w[0][1:] for p, w in want.items()}
    for j in range(4):
        for key, f in g.F[j]: got.setdefault((j, key), []).append(f)
    if set(got) - set(want): return "frames for a place where nothing is due: %s" % sorted(set(got) - set(want))[:5]
    for p, w in want.items():
        it = iter(w)
        for f in got.get(p, []):
            for x, c, k in it:
                if x == f: break
                miss[c, k] = miss.get((c, k), 0) + 1
            else: return "line out '%s', address %d: %s is wrong or out of order" % (m.d.outs[p[0]].name, p[1], f)
        for x, c, k in it: miss[c, k] = miss.get((c, k), 0) + 1
    add = lambda c, k: rep.__setitem__((c, k), rep.get((c, k), 0) + 1)
    for x in g.E["W"] + g.E["G"]: [add(x & 15, k) for k in range(4) if x >> 4 >> k & 1]
    for c in g.E["F"]: [add(c, k) for k in range(4) if m.r[4 * c + k] >> 13]
    # a refusal by an OUT block names the line and the lowest four bits of the address: more than one place can be meant, so these are counted together
    short = {}
    for q in set(miss) | set(rep):
        k = miss.get(q, 0) - rep.get(q, 0); p = next((p for p, o in owner.items() if o == q), None)
        if k < 0 or (k and p is None): return "channel %d, entry %d: %d not sent, but %d reported" % (q[0], q[1], miss.get(q, 0), rep.get(q, 0))
        if k: 
            if k > sum(f is None for f, _, _ in want[p]): return "line out '%s', address %d: %d readings missing without a report" % (m.d.outs[p[0]].name, p[1], k)
            short[p[0] << 4 | p[1] & 15] = short.get(p[0] << 4 | p[1] & 15, 0) + k
    n = {}; [n.__setitem__(x, n.get(x, 0) + 1) for x in g.E["N"]]
    if n != short: return "refused for their size: %s, reported %s" % (short, n)
    if any(not m.newest >> (x & 15) & 1 for x in g.E["W"]): return "a reading replaced on a channel where every one counts"
    return "%d lost inside" % g.lost() if len(g.c) == 3 and g.lost() else ""
def newest_arrived(g, m):
    for (j, key), w in places(m).items():
        if w[-1][0] is not None and [f for k, f in g.F[j] if k == key][-1:] != [w[-1][0]]: return "the newest reading did not arrive at line out '%s', address %d" % (m.d.outs[j].name, key)
    return ""
