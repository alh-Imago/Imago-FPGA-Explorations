"""session_v1.py (bridges, picker, live): talks to a generated design that is running, on the card or simulated, and keeps an account of every message sent into it.
For each message picker_model_v2.py says what must happen; the design's own bytes and reports are set against that. So the live view is a check as well: whatever differs is an error, not a guess at a cause.
Times are taken by the PC when bytes come over the cable (steps of about a millisecond on the card), not by the chip.
Known limit: if several readings of one channel wait for the same place and some are dropped, the reports name the channel, not the reading; they are given to the unsent ones in order of arrival. Numbers are always right."""
import os, re, sys, time
from decimal import Decimal, InvalidOperation
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
import gen_bridge_v1 as G1, gen_bridge_v2 as G, picker_model_v2 as M, library_v1 as LIB
class Refused(Exception): pass                                                   # what the user asked for can not be done; nothing was sent
class Trouble(Exception): pass                                                   # the link or the design does not answer as it should
STATE = {"W": "replaced by a newer reading before it could go", "G": "given up: it waited too long", "F": "not kept: all slots were in use", "N": "not sent: the value does not fit this protocol"}
def shown(v, places=0):
    if v is None: return ""
    t = "%0*d" % (places + 1, abs(v)); return ("-" if v < 0 else "") + (t[:-places] + "." + t[-places:] if places else t)
def printable(b): return "".join(chr(c) if 32 <= c < 127 else {13: "\\r", 10: "\\n"}.get(c, "·") for c in b)
def fields(l, b):
    """[(name, hex, text)]: the parts of one message of line l; [] if it does not have the parts"""
    f = l.f; cut = None
    if f and f.text:
        W = {"address": "[0-9]{1,4}", "value": "-?[0-9.]+", "check": "[0-9A-F]{%d}" % (2 * f.kb)}
        m = re.fullmatch("".join("(%s)" % (re.escape(f.fix(x).decode("latin1")) if x["is"] == "fixed" else W[x["is"]]) for x in f.f), b.decode("latin1"), re.S); cut = m and [(x["is"], g.encode("latin1")) for x, g in zip(f.f, m.groups())]
    elif f:
        n = {"address": f.ab, "value": f.vb, "counter": f.cb, "check": f.kb}; cut = []; p = 0
        for x in f.f: k = len(f.fix(x)) if x["is"] == "fixed" else LIB.num(x.get("bytes", 1)) if x["is"] == "any" else n[x["is"]]; cut.append((x["is"], b[p:p + k])); p += k
        cut = cut if p == len(b) else None
    elif l.p == "modbus_rtu" and len(b) in (7, 9): cut = [("address", b[:1]), ("function", b[1:2]), ("byte count", b[2:3]), ("value", b[3:-2]), ("check", b[-2:])]
    elif l.p == "nmea_psns":
        m = re.fullmatch(rb"(\$PSNS,)([0-9]+)(,)(-?[0-9]+)(\*)([0-9A-F]{2})(\r\n)", b); cut = m and list(zip(("fixed", "address", "fixed", "value", "fixed", "check", "fixed"), m.groups()))
    elif l.p == "sensorpack_can" and len(b) == 11: cut = [("identifier", b[:2]), ("length", b[2:3]), ("value", b[3:7]), ("counter", b[7:9]), ("check", b[9:])]
    return [(n, x.hex(" "), printable(x)) for n, x in cut or []]
class Place:
    """one address on one line out: what is due there, in order, and what became of it"""
    def __init__(s): s.due = []; s.rep = []; s.big = 0; s.sent = -1; s.last = None
class Session:
    def __init__(s, design, link, keep=400):
        """link: write(bytes), read() -> bytes that came, now() -> seconds, name"""
        s.d = design; s.k = link; s.keep = keep; s.rev = 1; s.log = []; s.errors = []; s.n = 0; s.held = 0; s.part = b""; s.status = "connecting"; s.count = dict.fromkeys(("messages", "readings", "sent", "refused", "dropped", "too big"), 0)
        s.pair_no = 0; s.lost = 0; s.peak = 0; s.v = b""; s.c = b""; s.ask = None; s.good = 0; s.rest = True; s.rest_at = 0; s.asked = 0; s.fresh()
        s.still = 13 * max(l.byte for l in design.ins + design.outs) / design.clock; s.places_in = [l.f.places if l.f else 0 for l in design.ins]; s.marks = [design.mark]
        try: s.marks.append(G1.Design(design.spec).mark)                          # a bitstream made by the first generator from the same spec
        except (G1.Wrong, KeyError): pass
    def fresh(s): s.m = M.Model(s.d); s.b = [b""] * 4; s.P = {}; s.X = [[] for _ in range(4)]; s.J = [[] for _ in range(4)]; s.U = [[] for _ in range(4)]; s.Q = []; s.queue = [[] for _ in s.d.ins]; s.chan = {}
    def touch(s, r=None):
        s.rev += 1
        if r: r["rev"] = s.rev
    def wrong(s, text): s.errors.append({"at": s.k.now(), "text": text}); s.touch()
    # connecting
    def wait(s, f, t=8.0):
        t0 = time.monotonic()
        while not f():
            if time.monotonic() - t0 > t: return False
            s.pairs()
        return True
    def connect(s):
        s.deaf = True
        for _ in range(8): s.k.read()
        s.part = b""; s.v = b""; s.k.write(b"V"); s.wait(lambda: len(s.v) >= 8)
        if s.v not in s.marks: raise Trouble("this is not the design '%s' as the spec describes it (mark %s, wanted %s). Load its bitstream, or build it again if the spec was changed" % (s.d.name, s.v.hex() or "none", " or ".join(m.hex() for m in s.marks)))
        s.k.write(bytes([72, 0])); s.quiet()
        for k, a, v in s.d.settings + [(G.ANEW, 0, 0)]: s.k.write(bytes([75, k, a, v & 255, v >> 8]))
        s.k.write(b"Z"); s.quiet(); s.deaf = False; s.b = [b""] * 4; s.errors = []; s.status = "connected"; s.touch()
    def quiet(s):
        good = 0; t0 = time.monotonic()
        while good < 2:
            if time.monotonic() - t0 > 60: raise Trouble("the design does not come to rest")
            n = s.pair_no; s.ask = None; s.k.write(b"I")
            if not s.wait(lambda: s.ask is not None): raise Trouble("the design does not answer")
            good = good + 1 if s.ask and s.pair_no == n else 0; t = s.k.now(); s.wait(lambda: s.k.now() - t >= s.still)
        s.ask = None
    # sending
    def value(s, i, text):
        p = s.places_in[i]
        try: x = Decimal(str(text).strip()).scaleb(p)
        except InvalidOperation: raise Refused("'%s' is not a number" % text)
        if not x.is_finite() or x != x.to_integral_value(): raise Refused("this protocol has %s" % ("%d digits after the point" % p if p else "whole numbers only"))
        return int(x)
    def unit(s, i, n):
        if not 0 <= i < len(s.d.ins): raise Refused("there is no such line in")
        if not any(l.i == i and u == n for l, u, c in s.d.units): raise Refused("there is no such unit on this line")
    def send_value(s, i, n, text, how=""):
        """a right message of a unit; how: '' as it is, 'damaged' one bit changed, 'short' the last byte left out"""
        s.unit(i, n); v = s.value(i, text); l = s.d.ins[i]; f = l.f; e = s.m.t[i][n]
        if not -(1 << 23) <= v < 1 << 23 or (f and not f.fits(v)) or (l.p == "modbus_rtu" and e & 4 and not -(1 << 15) <= v < 1 << 15): raise Refused("the value does not fit into this unit's message")
        s.room(i, 64); b = bytearray(s.m.good(i, n, v))
        if how == "damaged": b[len(b) // 2] ^= 1
        elif how == "short": b = b[:-1]
        return s.send(i, bytes(b), {"unit": n, "value": shown(v, s.places_in[i]), "how": how or "message"})
    def send_raw(s, i, b):
        if not 0 <= i < len(s.d.ins): raise Refused("there is no such line in")
        if not 1 <= len(b) <= 64: raise Refused("1 to 64 bytes at a time")
        s.room(i, len(b)); return s.send(i, b, {"unit": None, "value": "", "how": "bytes"})
    def room(s, i, n):
        now = s.k.now(); q = s.queue[i] = [x for x in s.queue[i] if x[0] > now]
        if sum(x[1] for x in q) + n > 200: raise Refused("line in '%s' is still busy with what was sent before" % s.d.ins[i].name)
    def send(s, i, b, info):
        l = s.d.ins[i]; now = s.k.now(); start = max([now] + [x[0] for x in s.queue[i]]); s.queue[i].append((start + (len(b) * l.byte + 2 * l.gap + 4000) / s.d.clock, len(b)))
        s.n += 1; s.count["messages"] += 1; r = dict(info, id=s.n, line=i, at=now, hex=b.hex(" "), text=printable(b), fields=fields(l, b), readings=[], refused=[], jumps=0, done=False, left=0); m = s.m; m.zero(); m.burst(i, b)
        for x in m.X[i]: y = {"why": LIB.WHY[x & 15], "code": x & 15, "seen": False}; r["refused"].append(y); s.X[i].append((r, y)); r["left"] += 1
        for x in m.J[i]: r["jumps"] += 1; s.J[i].append((r, x)); r["left"] += 1
        for x in m.U[i]: y = {"why": "this unit has no channel", "code": 0, "seen": False}; r["refused"].append(y); s.U[i].append((r, y, x)); r["left"] += 1
        for ch, v, seq, outs in m.R:
            s.count["readings"] += 1; q = {"channel": ch, "value": shown(v, s.places_in[i]), "raw": v, "seq": seq, "outs": []}; r["readings"].append(q); s.chan[ch] = {"value": q["value"], "raw": v, "seq": seq}
            if not outs: q["nowhere"] = False; s.Q.append((r, q)); r["left"] += 1
            for k, j, ident in outs:
                P = M.prot(s.d.outs[j]); key = P.key(ident); o = {"line": j, "address": key + (s.d.outs[j].p == "modbus_rtu"), "entry": k, "state": "waiting", "at": None, "hex": "", "text": "", "fields": []}
                q["outs"].append(o); p = s.P.setdefault((j, key), Place()); p.owner = ch, k; p.due.append((P.render(ident, v, seq), r, o, v)); r["left"] += 1
        m.zero(); s.log.append(r); del s.log[:-s.keep]; s.rest = False; s.good = 0; s.stale = True; s.finish(r); s.k.write(bytes([68, i, len(b)]) + b); s.touch(r); return r["id"]
    def hold(s, j, on):
        if not 0 <= j < len(s.d.outs): raise Refused("there is no such line out")
        s.held = s.held | 1 << j if on else s.held & ~(1 << j); s.k.write(bytes([72, s.held])); s.good = 0; s.stale = True; s.touch()
    # what comes back
    def pairs(s):
        b = s.part + s.k.read(); s.part = b[len(b) & ~1:]
        for k, x in zip(b[0::2], b[1::2]): s.pair(chr(k), x)
    def pair(s, q, x):
        if q == "i": s.ask = x; return
        if q == ".": return
        if q == "v": s.v += bytes([x]); return
        if q == "s":
            s.c += bytes([x])
            if len(s.c) == 3:
                lost, s.peak = s.c[0] | s.c[1] << 8, s.c[2]; s.c = b""
                if lost != s.lost and not s.deaf: s.wrong("the design says that it lost something inside (%d)" % lost)
                s.lost = lost; s.touch()
            return
        s.pair_no += 1
        if s.deaf: return
        if "a" <= q < "abcde"[len(s.d.outs)]:
            j = ord(q) - 97; s.b[j] += bytes([x])
            while True:
                r = M.prot(s.d.outs[j]).split(s.b[j])
                if not r: break
                s.b[j] = r[2]; s.frame(j, r[1], r[0])
        elif q in "XJU":
            i, low = x >> 4, x & 15; W = {"X": s.X, "J": s.J, "U": s.U}[q][i]; name = s.d.ins[i].name if i < len(s.d.ins) else "?"
            if not W: s.wrong("line in '%s': an unexpected report %s %d" % (name, q, low)); return
            w = W.pop(0); r = w[0]
            if q == "J": ok = w[1] == x
            elif q == "U": ok = w[2] == x; w[1]["seen"] = True
            else: ok = w[1]["code"] == low; w[1]["seen"] = True
            if q == "X": s.count["refused"] += 1
            if not ok: s.wrong("line in '%s': the design reports %s %d, which is not what was expected for message %d" % (name, q, low, r["id"]))
            r["left"] -= 1; s.finish(r); s.touch(r)
        elif q == "Q":
            w = next((w for w in s.Q if w[1]["channel"] == x), None)
            if not w: s.wrong("an unexpected report: channel %d goes nowhere" % x); return
            s.Q.remove(w); w[1]["nowhere"] = True; w[0]["left"] -= 1; s.finish(w[0]); s.touch(w[0])
        elif q in "WGF":
            for p in s.P.values():
                ch, k = p.owner
                if ch == x & 15 and (q == "F" or x >> 4 >> k & 1): p.rep.append(q); s.label(p)
        elif q == "N":
            c = [p for (j, key), p in s.P.items() if j == x >> 4 and key & 15 == x & 15 and sum(f is None for f, *_ in p.due) > p.big]
            if not c: s.wrong("line out '%s' refused a value that fits" % s.d.outs[x >> 4 & 3].name); return
            c[0].big += 1; s.label(c[0])
        else: s.wrong("the design sent something unknown: %r %d" % (q, x))
    def frame(s, j, key, f):
        p = s.P.get((j, key)); at = s.k.now(); n = next((n for n in range(p.sent + 1, len(p.due)) if p.due[n][0] == f), None) if p else None
        if n is None: s.wrong("line out '%s' sent a message that nobody asked for: %s  %s" % (s.d.outs[j].name, f.hex(" "), printable(f))); return
        p.sent = n; _, r, o, v = p.due[n]; o.update(state="sent", at=at, ms=round(1000 * (at - r["at"]), 1), hex=f.hex(" "), text=printable(f), fields=fields(s.d.outs[j], f)); s.count["sent"] += 1; p.last = {"text": printable(f), "hex": f.hex(" "), "at": at, "id": r["id"], "raw": v}; s.touch(r); s.label(p)
    def label(s, p, final=False):
        """readings that were not sent get the design's reports, in order; done anew each time, because a later message can show that an earlier guess was one too far"""
        rep = list(p.rep); big = p.big; new = []
        for f, r, o, v in p.due:
            if o["state"] == "sent": new.append(None); continue
            t = "N" if f is None and big else rep.pop(0) if rep else None
            if t == "N": big -= 1
            new.append(t); w = STATE[t] if t else "waiting"
            if o["state"] != w: o["state"] = w; s.touch(r)
        cut = 0
        while cut < len(p.due) and (final or cut <= p.sent) and (p.due[cut][2]["state"] == "sent" or new[cut]):       # nothing can change these any more
            t = new[cut]; r = p.due[cut][1]; r["left"] -= 1; cut += 1
            if t == "N": p.big -= 1; s.count["too big"] += 1
            elif t: p.rep.remove(t); s.count["dropped"] += 1
            s.finish(r); s.touch(r)
        if cut: del p.due[:cut]; p.sent = max(p.sent - cut, -1)
        return rep if final else None
    def finish(s, r): r["done"] = r["left"] <= 0
    def settle(s):
        """the design says that nothing is left: whatever is still open now is wrong"""
        for (j, key), p in s.P.items():
            over = s.label(p, True)
            for f, r, o, v in p.due: o["state"] = "MISSING, and no report"; s.wrong("message %d: nothing arrived at line out '%s', and nothing was reported" % (r["id"], s.d.outs[j].name)); r["left"] -= 1; s.finish(r); s.touch(r)
            if over: s.wrong("line out '%s': %d readings reported as dropped, more than are missing" % (s.d.outs[j].name, len(over)))
            p.due = []; p.rep = []; p.big = 0; p.sent = -1
        for W in s.X + s.J + s.U + [s.Q]:
            for w in W: s.wrong("message %d: an expected report did not come" % w[0]["id"]); w[0]["left"] -= 1; s.finish(w[0]); s.touch(w[0])
            W.clear()
        for j, b in enumerate(s.b):
            if b: s.wrong("line out '%s' ended in the middle of a message: %s" % (s.d.outs[j].name, b.hex(" "))); s.b[j] = b""
        s.rest = True; s.k.write(b"S"); s.touch()
    stale = False
    def tick(s):
        """one look at the link. True while something is going on"""
        s.pairs()
        if s.rest: return False
        if s.ask is not None:
            a, s.ask = s.ask, None; s.asked = 0; s.next = s.k.now() + s.still
            s.good = 0 if s.stale or not a else s.good + 1 if s.good and s.seen == s.pair_no else 1; s.seen = s.pair_no; s.stale = False
            if s.good >= 2: s.good = 0; s.settle(); return False
        elif not s.asked and s.k.now() >= getattr(s, "next", 0): s.asked = time.monotonic(); s.stale = False; s.k.write(b"I")
        elif s.asked and time.monotonic() - s.asked > 20: raise Trouble("the design does not answer any more")
        return True
    # for the page
    def info(s):
        un = lambda l, n: s.m.t[l.i][n] & 2047 if l.f or l.p == "sensorpack_can" else n + (l.p == "modbus_rtu")
        line = lambda l: {"name": l.name, "protocol": l.p, "title": l.P.get("title", l.p), "link": "UART, %d baud" % l.baud if l.uart else "CAN fields as bytes (stand-in)", "electrical": l.P.get("electrical", "")}
        ins = [dict(line(l), places=s.places_in[l.i], units=[{"n": n, "address": un(l, n), "channel": c, "newest": bool(s.d.newest >> c & 1)} for x, n, c in s.d.units if x is l]) for l in s.d.ins]
        outs = [dict(line(l), places=l.f.places if l.f else 0, takes=[]) for l in s.d.outs]
        for a, x in enumerate(s.d.list):
            if x: j = x >> 11 & 3; key = M.prot(s.d.outs[j]).key(x & 2047); outs[j]["takes"].append({"key": key, "address": key + (s.d.outs[j].p == "modbus_rtu"), "channel": a >> 2})
        return {"name": s.d.name, "link": s.k.name, "slots": s.d.slots, "wait_ms": round(s.d.wait * 256000 / s.d.clock), "in": ins, "out": outs}
    def view(s, rev=0):
        L = [r for r in s.log if r.get("rev", 0) > rev]
        return {"rev": s.rev, "now": s.k.now(), "status": s.status, "rest": s.rest, "held": s.held, "count": dict(s.count), "lost": s.lost, "peak": s.peak, "errors": s.errors[-20:], "wrong": len(s.errors), "log": [{k: v for k, v in r.items() if k != "left"} for r in L],
                "channels": {str(c): v for c, v in s.chan.items()}, "places": {"%d:%d" % q: p.last for q, p in s.P.items() if p.last}, "waiting": sum(len(p.due) for p in s.P.values())}
