#!/usr/bin/env python3
"""watch_v2.py: watches a design made by gen_lines_v2.py, over the board's USB serial line. Linux, no extra packages. It reads design.json beside it: names, units, decimal places can be changed there without a new build.
    python3 watch_v2.py                live view until Ctrl-C: every reading by its name, once a second
    python3 watch_v2.py test [SECONDS] watches (30 s if not given), says PASS or FAIL and writes result.txt
    python3 watch_v2.py ports          which serial port is what
    python3 watch_v2.py servo [SECONDS] the servo's pulse side by side: what came in, what it should be, what the ESP32 measures (10 s); writes servo.txt
  --show                shows WHERE YOU ARE (GPS). Without it only the distance from the first fix. result.txt never has the position
  --port /dev/ttyUSBx   the board's port      --esp /dev/ttyUSBy   the port of the ESP32 that plays the devices (not needed)
What the board says is compared with the bytes on the lines, worked out here again on its own."""
import json, os, re, select, sys, time
from fractions import Fraction
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import rw3_monitor_v1 as GP; from rw3_monitor_v1 import ports
class Port(GP.Port):
    SETTLE = 0.8
    def __init__(s, dev, baud=None):
        super().__init__(dev)
        if baud: import termios; a = termios.tcgetattr(s.fd); a[4] = a[5] = getattr(termios, "B%d" % baud); termios.tcsetattr(s.fd, termios.TCSANOW, a); termios.tcflush(s.fd, termios.TCIOFLUSH)
        t = time.monotonic() + s.SETTLE                                                     # the USB chip of the card hands out first what it kept from before the port was opened; what follows does not join on to it
        while (left := t - time.monotonic()) > 0:
            if select.select([s.fd], [], [], left)[0]:
                try:
                    if not os.read(s.fd, 65536): break
                except BlockingIOError: pass
        s.buf = b""
WHY = {1: "check sum wrong", 2: "wrong format", 3: "unknown unit", 4: "cut short", 5: "value over 24 bits", 6: "not what was asked for"}
REFUSAL = {1: "it does not know this function", 2: "it has no such register", 3: "it does not take this number of registers", 4: "it has a fault", 6: "it is busy"}
def crc(b):
    c = 0xFFFF
    for x in b:
        c ^= x
        for _ in range(8): c = c >> 1 ^ 0xA001 if c & 1 else c >> 1
    return c
def signed(v): v &= 0xFFFFFF; return v - (v >> 23 << 24)
class Modbus:
    """one Modbus line: takes what the board says of it. .n counts, .bad lists what is not right"""
    def __init__(s, spec): s.L = spec["readings"]; s.rate = 1000 / spec["every_ms"]; s.n = dict(asked=0, good=0, refused=0, none=0, stray=0); s.bad = []; s.o = s.b = b""; s.q = None; s.last = None; s.d = []; s.first = True; s.val = {}; s.told = {}; s.per = [0] * len(s.L); s.c = None; s.drop0 = None; s.ask = [bytes([r["address"], r["function"]]) + r["register"].to_bytes(2, "big") + bytes([0, r["registers"]]) for r in s.L]
    def wrong(s, t): s.bad.append(t)
    def name(s, i): return "%s (unit %d)" % (s.L[i]["name"], s.L[i]["address"])
    def answer(s):
        """the good answer to the last request in the bytes since then, or None"""
        r = s.L[s.q]; n = 5 + 2 * r["registers"]
        for i in range(len(s.b) - n + 1):
            f = s.b[i:i + n]
            if f[0] == r["address"] and f[1] == r["function"] and f[2] == n - 5 and crc(f) == 0: s.clean = i == 0; return f
    def end(s, kind, v):
        if s.q is None:
            if not s.first: s.wrong("the board says %s without having asked" % kind)
            return
        f = s.answer(); q = s.q; s.q = None; r = s.L[q]
        if kind == "W":
            s.n["good"] += 1; s.per[q] += 1; s.n["stray"] += len(s.b) - 5 - 2 * r["registers"]
            if f is None or r["channel"] << 28 | 2 << 25 | int.from_bytes(f[3:-2], "big", signed=True) & 0xFFFFFF != v: s.wrong("%s: the board says %08X, the bytes on the line do not" % (s.name(q), v))
            s.val[q] = (signed(v), time.monotonic())
        elif kind == "X":
            s.n["refused"] += 1
            if f is not None and v != 5: s.wrong("a good answer of %s was refused" % s.name(q))
            if v != 1: s.told[q] = "refused: " + WHY.get(v, str(v))
        else:
            s.n["none"] += 1; s.n["stray"] += len(s.b)
            if f is not None and s.clean: s.wrong("a good answer of %s was not taken" % s.name(q))       # with a disturbance right before it, it can not be told from a damaged one
            if v != q: s.wrong("no answer to reading %d, but %d was asked" % (v, q))
            for i in range(len(s.b) - 4):
                e = s.b[i:i + 5]
                if e[0] == r["address"] and e[1] == r["function"] | 128 and crc(e) == 0: s.told[q] = "the unit answers, but says no: " + REFUSAL.get(e[2], "code %d" % e[2])
    def line(s, k, v):
        if k == "B": s.b += bytes([v])
        elif k == "T":
            s.o += bytes([v])
            if s.first:                                                            # started in the middle of a request: look for the first whole one
                s.o = s.o[-8:]
                if len(s.o) < 8 or crc(s.o) or s.o[:6] not in s.ask: return
            if len(s.o) == 8:
                o, s.o = s.o, b""
                if not s.first and s.q is not None: s.wrong("%s was asked, and nothing more was said of it" % s.name(s.q))
                if o[:6] not in s.ask or crc(o): s.wrong("request %s" % o.hex(" ")); s.q = s.last = None; s.first = True; s.o = o[1:]; return      # said once; then look for the next whole request, in case some bytes never got here
                q = s.ask.index(o[:6])
                if s.last is not None and q != (s.last + 1) % len(s.L): s.wrong("%s asked after %s" % (s.name(q), s.name(s.last)))
                s.q = s.last = q; s.b = b""; s.first = False; s.n["asked"] += 1
        elif k == "X":
            if v in (1, 5, 6): s.end("X", v)                                       # 2, 3, 4: noise before an answer; counted as stray bytes
        elif k in "WN": s.end(k, v)
        elif k == "D": s.d.append(v)
        elif k == "C":
            if s.drop0 is not None and v & 0xFFFF != s.drop0: s.wrong("%d readings were not taken in time" % ((v & 0xFFFF) - s.drop0))
            s.c = v; s.drop0 = v & 0xFFFF
    def verdict(s, esp):
        r = list(s.bad); n = s.n
        if not n["asked"]: r.append("the board asked nobody")
        if not n["good"]: r.append("no good answer came." + ("" if esp is None else " The ESP32 hears the board, so look at the way back" if esp[1][0] > esp[0][0] else " The ESP32 does not hear the board"))
        for i, k in enumerate(s.per):
            if not k and (n["good"] or i in s.told): r.append("no good answer to %s%s" % (s.name(i), ": " + s.told[i] if i in s.told else ""))
        if esp:
            a, b = esp
            for i, k, t in ((0, "asked", "requests heard"), (1, "good", "good answers"), (2, "refused", "damaged answers"), (3, "none", "silences")):
                if abs((b[i] - a[i]) - n[k]) > max((22, 2.2 * s.rate) if i < 2 else (4, 2 + 0.2 * s.rate)): r.append("%s: the ESP32 counted %d, here %d" % (t, b[i] - a[i], n[k]))
            if n["good"] > 20 and not n["refused"]: r.append("none of the damaged answers was refused")
        elif n["good"] and n["refused"] + n["none"] > 2 + n["asked"] // 50: r.append("%d refused and %d without an answer, of %d" % (n["refused"], n["none"], n["asked"]))
        return r
class Out:
    """a line out, heard by the ESP32: every sentence against the exact sum from what came in on the lines. The two come over different USB lines, so a sentence may belong to the last three numbers before it or the next two after it"""
    def __init__(s, spec): s.spec = spec; s.S = {q["number"]: q for q in spec["sends"]}; s.raw = {tuple(q["of"]): [0, []] for q in spec["sends"]}; s.todo = []; s.n = dict(right=0, wrong=0, sums=0, early=0); s.per = {k: 0 for k in s.S}; s.since = {k: None for k in s.S}; s.bad = []; s.live = s.any = False; s.chars = None; s.old = {}
    def want(s, q, r):
        r += 65536 if r < 0 and not q["signed"] else 0; return max(-8388608, min(8388607, r * Fraction(q["k"]) + Fraction(q["o"])))
    def word(s, v):
        k = (v >> 24 & 15, v >> 28)
        if k in s.raw: h = s.raw[k]; h[0] += 1; h[1] = (h[1] + [signed(v)])[-8:]; s.settle()
    def settle(s, end=False):
        rest = []
        for x in s.todo:
            k, v, n0, t = x; q = s.S[k]; n, L = s.raw[tuple(q["of"])]
            near = [r for i, r in enumerate(L, n - len(L)) if n0 - 3 <= i < n0 + 2]; ok = any(abs(s.want(q, r) - v) <= Fraction(51, 100) for r in near)     # 0.01 more than rounding: the card's factor has 32 bits
            if ok:
                s.n["right"] += 1; s.per[k] += 1; s.old[k] = v
            elif n < n0 + 2 and not end: rest.append(x)
            elif n0 < 3 or end: s.n["early"] += 1                                       # what it belongs to was before we began to look, or comes after
            else: s.n["wrong"] += 1; s.bad.append("$%s: %s should be near %s" % (t, q["name"], ", ".join("%.1f" % float(s.want(q, r)) for r in near[-3:])))
        s.todo = rest
    def text(s, t):
        m = re.search(r"ESP32 listens on IO\d+: (\d+) characters", t)
        if m: s.live = True; s.chars = int(m[1]); return
        m = re.search(r"ESP32 hears: (.*)", t.strip())
        if not m: return
        t = m[1]; m = re.fullmatch(r"\$(PSNS,(\d{1,2}),(-?\d+))\*([0-9A-F]{2})", t); x = 0; s.live = True
        for c in (m[1] if m else ""): x ^= ord(c)
        if not m or x != int(m[4], 16): s.n["sums"] += s.any; s.any = True; return        # the first may have begun before we listened
        s.any = True; k = int(m[2])
        if k not in s.S: s.bad.append("$%s: there is no value %d on this line" % (m[1], k)); return
        if s.since[k] is None: s.since[k] = s.raw[tuple(s.S[k]["of"])][0]
        s.todo.append((k, int(m[3]), s.raw[tuple(s.S[k]["of"])][0], m[1])); s.settle()
    def verdict(s, esp):
        """esp: whether anything at all was heard of the ESP32"""
        r = []; n = s.n; s.settle(True); pin = s.spec["pins"]["out"]
        if not s.spec["heard"] or not esp: return r
        if not s.live: return ["the ESP32 says nothing of the line out. Does it hold the sketch of this design? Each design has its own"]
        if n["sums"] and not n["right"] and not n["wrong"]: return ["%d sentences came to the ESP32, all of them damaged or with a wrong check sum" % n["sums"]]
        if not any(s.per.values()) and not n["wrong"]: return ["the ESP32 hears nothing it can read on the line out%s. The wire goes from board pin %s to its IO23" % (" (%d characters came)" % s.chars if s.chars else "", pin)]
        r += s.bad[:3] + (["%d more sentences with a wrong value" % (len(s.bad) - 3)] if len(s.bad) > 3 else [])
        if n["sums"] > 1: r.append("%d sentences were damaged on the way to the ESP32" % n["sums"])
        for k, q in s.S.items():
            had = s.raw[tuple(q["of"])][0]; due = had - (s.since[k] or 0)
            if not s.per[k] and had > 3 and not (s.spec["every_ms"] > 5000): r.append("%s never came out" % q["name"])
            elif s.spec["room"] and not s.spec["every_ms"] and s.per[k] < due - max(3, due // 20): r.append("%s: %d came in, and only %d went out" % (q["name"], due, s.per[k]))
        return r
    def say(s, esp):
        if not s.spec["heard"]: return "not listened to: the ESP32 has no port left for it in this design"
        if not esp: return "not listened to: nothing was heard of an ESP32"
        return "%d sentences heard by the ESP32 with the right value, %d wrong, %d damaged" % (s.n["right"], s.n["wrong"], s.n["sums"])
class Servo:
    """a servo's pulse, measured by the ESP32 ten times a second, against what came in on the line. NEAR: edges are seen a few us late; 11 us are one degree"""
    NEAR = 12; stray = None
    def __init__(s, spec, i, D):
        s.spec = spec; s.m = spec["moves"]; s.pin = "IO%d" % (27, 26)[i]; s.of = tuple(s.m["of"]); s.count = 0; s.L = []; s.todo = []; s.n = dict(right=0, wrong=0, safe=0, loose=0, early=0); s.bad = []; s.live = False; s.lo = s.hi = None; s.age = None
        s.line = next((i for i, l in enumerate(D["lines"]) if s.of[0] == 4 and any(r["channel"] == s.of[1] for r in l.get("readings", []))), None); s.step = D["lines"][s.line]["every_ms"] if s.line is not None else 0
    def want(s, r): r += 65536 if r < 0 and not s.m["signed"] else 0; return max(s.m["lo"], min(s.m["hi"], float(r * Fraction(s.m["k"]) + Fraction(s.m["o"]))))
    def asked(s, v=None):
        """a question of its line has ended, v: with this word. So its age is known without a clock"""
        if v is not None and (v >> 24 & 15, v >> 28) == s.of: s.word(v)
        elif s.age is not None: s.age += s.step
    def word(s, v):
        if (v >> 24 & 15, v >> 28) != s.of: return
        s.count += 1; s.L = (s.L + [signed(v)])[-10:]; s.age = 0; s.settle()
    def settle(s, end=False):
        rest = []; q = s.spec["quiet_ms"]
        for p, n0, age in s.todo:
            near = [s.want(r) for i, r in enumerate(s.L, s.count - len(s.L)) if n0 - 5 <= i < n0 + 2]; fits = p is not None and any(abs(x - p) <= s.NEAR for x in near)
            if age is not None and age > 1.5 * q + 400 and s.spec["quiet"] != "hold":
                if (p is None) == (s.m["safe"] is None) and (p is None or abs(p - s.m["safe"]) <= s.NEAR): s.n["safe"] += 1
                else: s.n["wrong"] += 1; s.bad.append("no value for %.1f s, and it still gets %s" % (age / 1000, "no pulse" if p is None else "a pulse of %d us" % p))
            elif fits: s.n["right"] += 1; s.lo = p if s.lo is None else min(s.lo, p); s.hi = p if s.hi is None else max(s.hi, p)
            elif age is not None and age > 0.6 * q and ((p is None) == (s.m["safe"] is None)) and (p is None or abs(p - s.m["safe"]) <= s.NEAR): s.n["safe"] += 1
            elif s.count < n0 + 2 and not end: rest.append((p, n0, age))
            elif n0 < 6 or end or p is None and not near: s.n["early"] += 1
            else: s.n["wrong"] += 1; s.bad.append("%s, where %s us belong to what came in" % ("no pulse" if p is None else "a pulse of %d us" % p, " or ".join(sorted({"%d" % x for x in near[-3:]}))))
        s.todo = rest
    def text(s, t):
        m = re.search(r"ESP32 measures %s: (?:(\d+) us wide, (\d+) us apart|no pulse)" % s.pin, t)
        if not m: return
        z = re.search(r"(\d+) stray edges", t); s.stray = (s.stray[0] if s.stray else int(z[1]), int(z[1])) if z else s.stray
        s.live = True; p = int(m[1]) if m[1] else None; s.todo.append((p, s.count, s.age)); s.n["loose"] += p is None
        if p and s.n["right"] > 5 and s.age is not None and not 19900 < int(m[2]) < 20100: s.bad.append("pulses %s us apart, not 20000" % m[2])
        s.settle(); del s.todo[:-50]
    def verdict(s, esp):
        s.settle(True); pin = s.spec["pins"]["out"]
        if not esp: return []
        if not s.live: return ["the ESP32 says nothing of the servo's pulse. Does it hold the sketch of this design? Each design has its own"]
        if not s.count: return []                                                      # the line says what is wrong
        if not s.n["right"] and not s.n["safe"] and not s.n["wrong"] and s.n["loose"]: return ["the ESP32 measures no pulse. The wire goes from board pin %s to its %s" % (pin, s.pin)]
        return s.bad[:3] + (["%d more like that" % (len(s.bad) - 3)] if len(s.bad) > 3 else [])
    def say(s, esp):
        if not esp: return "its pulse was not compared: nothing was heard of an ESP32"
        return "pulse measured %d times as it should be%s, %d wrong%s" % (s.n["right"], ", %d to %d us" % (s.lo, s.hi) if s.lo else "", s.n["wrong"], "; %d times at its safe place, because no value came" % s.n["safe"] if s.n["safe"] else "") + ("; noise on its wire: %d stray edges, left out" % (s.stray[1] - s.stray[0]) if s.stray and s.stray[1] - s.stray[0] > 20 else "")
def holders(dev):
    """names of other programs of this user that have a port open: two readers take the text away from each other"""
    import glob; o = set(); dev = os.path.realpath(dev)
    for f in glob.glob("/proc/[0-9]*/fd/*"):
        try:
            if os.readlink(f) == dev and f.split("/")[2] != str(os.getpid()): o.add(open("/proc/%s/comm" % f.split("/")[2]).read().strip())
        except OSError: pass
    return sorted(o)
class Joint(Servo):
    """a servo whose real place comes back. Worked out again here from what came in on the line: does it start where the arm is, glide no faster than it may, go towards what is wanted, stay within its stops, and is the alarm there when, and only when, the arm is not where the pulse says? The reports of the ESP32, ten a second, are the clock"""
    def __init__(s, spec, i, D):
        super().__init__(spec, i, D); s.p2 = spec["place"]; s.of2 = tuple(s.p2["of"]); s.A = []; s.age2 = None; s.state = None; s.last = None; s.run = 0; s.far = 0; s.near = 0; s.mis = 0; s.alarms = {1: 0, 2: 0}; s.most = 0; s.w = s.p2["within"]; s.step = s.step or 100; s.old = 0; s.a0 = None; s.gone = 0
    def at(s, r): r += 65536 if r < 0 and not s.p2["signed"] else 0; return float(r * Fraction(s.p2["k"]) + Fraction(s.p2["o"]))
    def asked(s, v=None):
        k = None if v is None else (v >> 24 & 15, v >> 28)
        if k == s.of: s.L = (s.L + [s.want(signed(v))])[-10:]; s.age = 0; s.count += 1
        elif s.age is not None: s.age += s.step
        if k == s.of2: s.A = (s.A + [s.at(signed(v))])[-10:]; s.age2 = 0
        elif s.age2 is not None: s.age2 += s.step
    word = asked
    def alarm(s, v):
        n = v & 3
        if n == 1 and s.state == 0 and s.near * 100 >= s.spec["after_ms"]: s.wrong("an alarm, though the arm was where it should be")
        if n != s.state and n in s.alarms and s.state is not None: s.alarms[n] += 1
        s.state = n
    def wrong(s, t): s.n["wrong"] += 1; s.bad.append(t)
    def text(s, t):
        m = re.search(r"ESP32 measures %s: (?:(\d+) us wide, (\d+) us apart|no pulse)" % s.pin, t)
        if not m: return
        z = re.search(r"(\d+) stray edges", t); s.stray = (s.stray[0] if s.stray else int(z[1]), int(z[1])) if z else s.stray; s.live = True; p = float(m[1]) if m[1] else None; q = s.spec["quiet_ms"]; loose = s.spec["then"] == "loose"; was, s.last = s.last, p
        s.old = s.old + 1 if s.state not in (None, 2) and s.age2 is not None and s.age2 > 1.2 * q + 300 else 0
        if s.old == 6: s.wrong("no place has come for %.1f s, and no alarm that says so" % (s.age2 / 1000))
        if p is None:
            s.a0 = s.A[-1] if s.A and s.age2 < 300 else None; s.run = 0; s.gone = 1; s.n["loose"] += 1; s.far = s.near = 0; s.mis = s.mis + 1 if s.state == 0 and s.age is not None and s.age < 0.5 * q and s.age2 is not None and s.age2 < 0.5 * q and not s.spec["quiet"] == "loose" else 0
            if s.mis == 6: s.wrong("no pulse, and no alarm that explains it")
            return
        s.run += 1
        if s.run < 4 or not s.L or not s.A or s.age is None: return                              # the middle of five pulses: after a pause the first reports still hold old ones
        NEAR, st = s.NEAR, s.p2["step"]; full = 7 * st + NEAR; T = list(s.L[-6:]) if s.age < 1.5 * q + 400 or s.m["safe"] is None else []; T += [s.m["safe"]] if s.m["safe"] is not None and s.age > 0.6 * q else []; ok = True
        if not s.m["lo"] - NEAR <= p <= s.m["hi"] + NEAR: ok = False; s.wrong("a pulse of %d us, beyond its stops" % p)
        elif was is not None and abs(p - was) > full: ok = False; s.wrong("it went %d us in a tenth of a second; %d is the most it may" % (abs(p - was), 5 * st))
        elif s.run == 4 and s.gone and s.a0 is not None and abs(p - min(s.m["hi"], max(s.m["lo"], s.a0))) > 25 * st + 4 * NEAR: ok = False; s.wrong("it began near %d us, and the arm was at %d" % (p, s.a0))
        elif not any(abs(p - x) <= NEAR for x in T) and was is not None and s.run > 5 and not any((p - was) * (x - was) > 0 and abs(p - was) >= min(2 * st, abs(x - was)) - NEAR for x in T): ok = False; s.wrong("a pulse of %d us, not at %s us and not on its way there" % (p, " or ".join(sorted({"%d" % x for x in T[-3:]}))))
        s.gone = 0 if s.run == 4 else s.gone
        if ok: s.n["right"] += 1; s.lo = p if s.lo is None else min(s.lo, p); s.hi = p if s.hi is None else max(s.hi, p)
        off = abs(p - s.A[-1]); s.most = max(s.most, off); room = full + 2 * NEAR; after = s.spec["after_ms"]
        s.far = s.far + 1 if off > s.w + room else 0; s.near = 0 if off > s.w - room else s.near + 1
        if s.state is None: return                                                       # nobody watches the alarm
        if loose and s.state: s.mis += 1
        else: s.mis = 0
        if s.mis == 8: s.wrong("the alarm is on, and it still gets pulses")
        if s.far * 100 == after // 100 * 100 + 800 and not s.state: s.wrong("the arm is %d us away from where it should be for %.1f s, and no alarm" % (off, s.far / 10))
    def verdict(s, esp):
        r = []; pin = s.spec["pins"]["out"]
        if not esp: return r
        if not s.live: return ["the ESP32 says nothing of the servo's pulse. Does it hold the sketch of this design? Each design has its own"]
        if not s.count: return r
        if not s.n["right"] and not s.n["wrong"] and s.n["loose"] and not s.state: r.append("the ESP32 measures no pulse. The wire goes from board pin %s to its %s" % (pin, s.pin))
        return r + s.bad[:3] + (["%d more like that" % (len(s.bad) - 3)] if len(s.bad) > 3 else [])
    def say(s, esp):
        if not esp: return "its pulse was not compared: nothing was heard of an ESP32"
        k = abs(float(Fraction(s.spec["pulse_us"][1]) - Fraction(s.spec["pulse_us"][0])) / (s.spec["range"][1] - s.spec["range"][0]))
        return "pulse measured %d times as it should be%s, %d wrong; the arm was at most %.0f away from it; alarm: %s" % (s.n["right"], ", %d to %d us" % (s.lo, s.hi) if s.lo else "", s.n["wrong"], s.most / k, "nobody watches it" if s.state is None else "%d times not where it should be, %d times its place not known%s" % (s.alarms[1], s.alarms[2], "; it lets go then" if s.spec["then"] == "loose" else "")) + ("; noise on its wire: %d stray edges, left out" % (s.stray[1] - s.stray[0]) if s.stray and s.stray[1] - s.stray[0] > 20 else "")
class Watch:
    boots = 0; brown = False                                                               # how often the ESP32 said that it starts, and whether it named low voltage as the reason
    mute = None                                                                           # (port, characters that came, who else has it open) when the ESP32's port was opened and nothing of the sketch was heard
    def __init__(s, D):
        s.D = D; s.J = []; s.odd = []; s.at = None; s.heard = None; s.lost0 = None; s.esp = {}
        for l in D["lines"]: s.J.append(Modbus(l) if l["protocol"] == "modbus" else GP.Watch())
        s.own = {r["channel"]: i for i, l in enumerate(D["lines"]) if l["protocol"] == "modbus" for r in l["readings"]}; s.gps = next((i for i, l in enumerate(D["lines"]) if l["protocol"] == "gps"), None); s.outs = [(b["name"], Out(b)) for b in D.get("blocks", []) if b.get("sends")]; s.servos = [(b["name"], (Joint if b.get("place") else Servo)(b, i, D)) for i, b in enumerate(b for b in D.get("blocks", []) if b.get("moves"))]; s.heardesp = False
    def line(s, t):
        t = t.strip()
        if not re.fullmatch(r"[BT][01][0-9A-F]{2}|[XN][01][0-9A-F]|D[01][0-9A-F]{4}|C[01][0-9A-F]{16}|V[0-9A-F]{9}|W[0-9A-F]{8}|S[0-9A-F]{16}", t): return
        k = t[0]; s.at = time.monotonic()
        if k == "V":                                                                       # the block route: a word at a watch, [watch, word] counted here, looked at on page 2
            s.seen = getattr(s, "seen", 0) + 1; v = int(t[2:], 16); [o.alarm(v) for _, o in s.servos if o.spec.get("alarm") == [int(t[1], 16), v >> 24 & 15, v >> 28]]
        elif k == "W":
            v = int(t[1:], 16); kind = v >> 25 & 7; [o.word(v) for _, o in s.outs]; [o.asked(v) if isinstance(o, Joint) or o.line is not None and s.own.get(v >> 28) == o.line and kind == 2 else o.word(v) for _, o in s.servos]
            if kind == 2 and v >> 28 in s.own: s.J[s.own[v >> 28]].line("W", v)
            elif kind == 3 and s.gps is not None: s.J[s.gps].line(t)
            else: s.odd.append("a reading of no line: %08X" % v)
        elif k == "S":
            join, lost, s.heard = int(t[1:5], 16), int(t[5:9], 16), t[9:]
            if s.lost0:
                if join != s.lost0[0]: s.odd.append("%d readings found no room where the lines join" % (join - s.lost0[0]))
                if lost != s.lost0[1]: s.odd.append("%d reports of the board lost" % (lost - s.lost0[1]))
            s.lost0 = (join, lost)
        else:
            i = int(t[1])
            if i >= len(s.J): return
            if k == "N" or k == "X" and int(t[2:], 16) in (1, 5, 6): [o.asked() for _, o in s.servos if o.line == i]
            if i != s.gps: s.J[i].line(k, int(t[2:], 16))
            elif k in "BX": s.J[i].line(k + t[2:])
            elif k == "C": s.J[i].line("C" + t[2:10] + t[14:18] + "0000")
    def esp32(s, t):
        s.boots += len(re.findall(r"rst:0x[0-9a-fA-F]+", t)); s.brown = s.brown or "rownout" in t
        s.heardesp = s.heardesp or "ESP32 " in t; [o.text(t) for _, o in s.outs + s.servos]
        m = re.search(r"(?:line (\d): )?heard (\d+) requests; answered (\d+), damaged (\d+), kept silent (\d+)", t); q = None
        if m: i = int(m[1]) if m[1] else next((i for i in range(len(s.J)) if i != s.gps), None); q = tuple(map(int, m.groups()[1:]))
        else: q = GP.espline(t); i = s.gps
        if q and i is not None: a = s.esp.setdefault(i, [q, q]); a[1] = q
    def other(s): return s.heard is not None and s.heard != s.D["id"]
    def now(s, show=False):
        """every reading by name; one that has not come for a while says so, with its age"""
        o = []; t = time.monotonic()
        for i, (l, j) in enumerate(zip(s.D["lines"], s.J)):
            if i == s.gps:
                g = j.v
                if g.get(4, 0) < 100: o.append("GPS: no fix")
                else: n, e = j.metres(g.get(0, 0), g.get(1, 0)); o.append("GPS: %d satellites, %s%.0f m north %.0f m east of the first, %.1f km/h" % (g[4] % 100, "%.5f %.5f, " % (g.get(0, 0) / 1e5, g.get(1, 0) / 1e5) if show else "", n, e, g.get(2, 0) * 1.852 / 1000))
            else:
                for q, r in enumerate(l["readings"]):
                    if q not in j.val: o.append("%s: nothing yet" % r["name"]); continue
                    v, at = j.val[q]; v += 65536 if v < 0 and not r.get("signed", True) and r["registers"] == 1 else 0; age = t - at; k = r.get("places", 0)
                    o.append("%s %.*f%s%s" % (r["name"], k, v / 10 ** k, " " + r["unit"] if r.get("unit") else "", " (OLD: %.0f s)" % age if age > max(2, 3.5 * l["every_ms"] * len(l["readings"]) / 1000) else ""))
        return " | ".join(o)
    def verdict(s):
        if s.at is None: return ["nothing was heard from the board. Is it loaded, and is this its port?"]
        if s.other(): return ["the board holds another design (%s, this one is %s): build and load this one" % (s.heard, s.D["id"])]
        if s.heard is None: return ["the board did not say which design it holds"]
        r = list(s.odd)
        if s.boots: r.append("the ESP32 started anew %s%s. While it starts nobody answers: that explains missing answers" % ("once" if s.boots == 1 else "%d times" % s.boots, ", and says itself that its voltage fell too low (brownout). Does a servo or motor take its supply from it? Give that a 5 V supply of its own, grounds joined" if s.brown else ". If a servo or motor takes its supply from it, that is the likely reason: give it a 5 V supply of its own, grounds joined"))
        if s.mute and not s.heardesp:
            dev, n, who = s.mute; r.append("the ESP32's port %s is open, but %s. %s" % (dev, "nothing came from it" if not n else "what came is no text of our sketch (%d characters)" % n, "It is also open in: %s. Close that (the Serial Monitor of the Arduino IDE, for instance), because it takes the text away" % ", ".join(who) if who else "Close the Serial Monitor of the Arduino IDE if it is open, press the button EN or RST of the ESP32, and try again"))
            r.append("so its side was not compared. (The sketch leaves one answer in ten out and damages one in ten on purpose: that is no fault)")
            return r + [x for l, j in zip(s.D["lines"], s.J) for x in ["%s: %s" % (l["name"], y) for y in j.bad]]
        for i, (l, j) in enumerate(zip(s.D["lines"], s.J)): e = s.esp.get(i); still = e and e[1] == e[0] and i != s.gps and not j.n["good"]; e = e if e and e[1] != e[0] else None; r += ["%s: %s" % (l["name"], x.replace("Tang pin 72", "pin %s" % l["pins"]["in"])) for x in j.verdict(e)] + (["%s: the ESP32 is there, but hears nothing of what is asked. Does it hold the sketch of this design, %s_player? Each design has its own. If it does, look at the wires" % (l["name"], s.D["name"])] if still else [])
        for n, o in s.outs + s.servos: r += ["%s: %s" % (n, x) for x in o.verdict(s.heardesp)]
        return r
    def report(s, secs):
        R = s.verdict(); L = ["%s (%s), %s, %.0f s%s" % (s.D["name"], s.D["id"], time.strftime("%Y-%m-%d %H:%M"), secs, ", devices played by the ESP32" if s.esp else "")]; nofix = False
        for i, (l, j) in enumerate(zip(s.D["lines"], s.J)):
            n = j.n
            if i == s.gps: L.append("%s: %d good sentences, %d refused; %d fixes, the farthest %.0f m from the first" % (l["name"], n["good"], n["refused"], n["fixes"], j.far)); nofix = not n["fixes"]
            else:
                L.append("%s: asked %d times: %d good answers, %d refused, %d without an answer; %d stray bytes" % (l["name"], n["asked"], n["good"], n["refused"], n["none"], n["stray"]))
                if j.d: L.append("    from the end of a request to its good answer: %.1f to %.1f ms" % (min(j.d) / 1000, max(j.d) / 1000))
        L += ["%s: %s" % (n, o.say(s.heardesp)) for n, o in s.outs + s.servos]
        L += ["  - " + x for x in R[:10]] + ["%s %s" % (s.D["name"], "FAIL" if R else "PASS, BUT THE GPS HAS NO FIX YET" if nofix else "PASS")]; return L, bool(R)
def mine(D, P):
    """which port is the card's: by its USB number and the name it gives; if the design does not know that, the only one that is no ESP32"""
    u = (D.get("usb") or [{}])[0]; n = u.get("id", "").replace(":", " "); o = []
    for d, t, k in P:
        c = t.lower().startswith(n) and (u["says"].lower() in t.lower() if u.get("says") else "icebreaker" not in t.lower()) if n else k != "esp"
        o.append((d, t, "card" if c else "esp" if k == "esp" else ""))
    if not n and sum(k == "card" for *_, k in o) > 1: o = [(d, t, "" if k == "card" else k) for d, t, k in o]
    return o
def side(D, T, E, secs):
    """the servo's pulse as it is, without judging: for finding out where it goes wrong"""
    w = Watch(D); t0 = time.monotonic(); L = []; last = 0
    if not w.servos or not E: print("no servo in this design" if not w.servos else "the ESP32 is not there"); return 2
    n, s = w.servos[0]; L.append("%s, %s: came in | should be | measured, and how far apart" % (D["name"], n)); print(L[0])
    while time.monotonic() - t0 < secs:
        select.select([T.fd, E.fd], [], [], 0.2); [w.line(x) for x in T.lines()]
        for x in E.lines():
            m = re.search(r"measures %s: (.*)" % s.pin, x.strip())
            if not m: continue
            L.append("%5.1f s  %6s | %4s us | %s" % (time.monotonic() - t0, s.L[-1] if s.L else "-", "%d" % s.want(s.L[-1]) if s.L else "-", m[1]))
            if time.monotonic() - last > 0.5: last = time.monotonic(); print(L[-1], flush=True)
    if len(L) == 1: L.append("the ESP32 said nothing of a pulse"); print(L[-1])
    open(H + "/servo.txt", "w").write("\n".join(L) + "\n"); return 0
class Counted(Port):
    came = 0
    def lines(s):
        n = len(s.buf); L = super().lines(); s.came += sum(len(x) + 1 for x in L) + len(s.buf) - n; return L
def main(a):
    opt = {}; show = "--show" in a; a = [x for x in a if x != "--show"]
    for k in ("--port", "--esp"):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    what = a[0] if a else "live"
    if what not in ("live", "test", "ports", "servo"): print(__doc__); return 2
    if what == "ports": return GP.main(["ports"])
    D = json.load(open(H + "/design.json")); P = mine(D, ports())
    dev = opt.get("--port") or next((d for d, t, k in reversed(P) if k == "card"), None); esp = opt.get("--esp") or next((d for d, t, k in P if k == "esp"), None)
    if not dev: print("the card's port was not found. Is it plugged in? If it is one of these, say which with --port:"); GP.main(["ports"]); return 2
    secs = float(a[1]) if what == "test" and len(a) > 1 else 30; print("board on %s, ESP32 on %s%s" % (dev, esp or "no port of this PC (not needed)", "; watching for %d s" % secs if what == "test" else "; Ctrl-C ends"), flush=True)
    try: T = Port(dev, D["report_baud"])
    except OSError as e: print("%s can not be opened: %s" % (dev, e.strerror)); return 2
    E = None
    if esp:
        try: E = Counted(esp)
        except OSError as e: print("%s can not be opened (%s); going on without it" % (esp, e.strerror))
        else:                                                                       # on many boards opening the port starts the ESP32 again: time for that
            t = time.monotonic() + 2.5
            while time.monotonic() < t: E.lines(); T.lines(); time.sleep(0.05)
    if what == "servo": return side(D, T, E, float(a[1]) if len(a) > 1 else 10)
    w = Watch(D); t0 = time.monotonic(); told = 0; step = 5 if what == "test" else 1
    try:
        while what != "test" or time.monotonic() - t0 < secs:
            select.select([T.fd] + ([E.fd] if E else []), [], [], 0.2); [w.line(x) for x in T.lines()]; [w.esp32(x) for x in (E.lines() if E else ())]
            if time.monotonic() - t0 > told + step:
                told += step
                if w.at is None: print("   nothing from the board yet. Loaded? (python3 watch_v2.py ports)", flush=True)
                elif w.other(): print("   the board holds another design: load this one", flush=True)
                elif what == "test": print("  %2d s: %s" % (told, "; ".join("%s %d good, %d refused" % (l["name"], j.n["good"], j.n["refused"]) for l, j in zip(D["lines"], w.J)) + "".join("; %s %d sentences" % (n, o.n["right"]) for n, o in w.outs) + "".join("; %s %d pulses" % (n, o.n["right"] + o.n["safe"]) for n, o in w.servos) + "; %d not right" % (len(w.odd) + sum(len(j.bad) for j in w.J) + sum(len(o.bad) for _, o in w.outs + w.servos))), flush=True)
                else: print(w.now(show), flush=True)
    except KeyboardInterrupt: print()
    if E: w.mute = (esp, E.came, holders(esp))
    L, bad = w.report(time.monotonic() - t0); print("\n".join(L))
    if what == "test": open(H + "/result.txt", "w").write("\n".join(L) + "\n")
    return bad
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
