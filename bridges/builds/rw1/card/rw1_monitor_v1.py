#!/usr/bin/env python3
"""rw1_monitor_v1.py: watches build rw1: an ESP32 sends Modbus on a real wire, the Tang Nano 20K sends the readings back as text on another. Linux, no extra packages.
    python3 rw1_monitor_v1.py                live view until Ctrl-C
    python3 rw1_monitor_v1.py test [SECONDS] watches (30 s if not given), then says PASS or FAIL and writes rw1_result.txt
    python3 rw1_monitor_v1.py bytes          shows every byte on both wires
    python3 rw1_monitor_v1.py ports          which serial port is what
  --port /dev/ttyUSBx      the Tang's port, if it is not found by itself
  --esp /dev/ttyUSBy       the ESP32's port (not needed; if there, what the ESP32 counted is shown and used too). Close the Arduino Serial Monitor first.
All readings are worked out again here from the bytes on the wire: the Tang's word and sentence must agree with them."""
import glob, os, re, select, sys, time
WHY = {1: "check sum wrong", 2: "wrong format", 3: "unknown unit", 4: "cut short", 5: "value over 24 bits", 6: "not as the table says"}
def crc(b):
    c = 0xFFFF
    for x in b:
        c ^= x
        for _ in range(8): c = c >> 1 ^ 0xA001 if c & 1 else c >> 1
    return c
def sentence(ch, v):
    s = "PSNS,%d,%d" % (ch, v); x = 0
    for q in s.encode(): x ^= q
    return ("$%s*%02X\r\n" % (s, x)).encode()
class Watch:
    """takes the lines of the Tang; .n counts, .bad lists what is not right"""
    def __init__(s, say=lambda t: None, raw=False): s.say, s.raw = say, raw; s.n = dict(frames=0, good=0, refused=0, out=0, lost=0); s.bad = []; s.b = b""; s.o = b""; s.exp = []; s.due = []; s.c = None; s.d = []; s.sync = s.osync = False; s.seen = {}; s.whys = {}; s.secs = 0; s.quiet = 0; s.at = None; s.lost0 = None
    def wrong(s, t): s.bad.append(t); s.say("   NOT RIGHT: " + t)
    def frame(s):
        """a whole frame in the bytes so far? what the Tang must say to it"""
        b = s.b
        if len(b) < 3: return
        if not s.sync:                                                            # started in the middle of a frame: look for the first whole one
            while len(b) >= 7:
                n = 5 + b[2]
                if 1 <= b[0] <= 4 and b[1] in (3, 4) and b[2] in (2, 4):
                    if len(b) < n: s.b = b; return
                    if crc(b[:n]) == 0: break
                b = b[1:]
            s.b = b
            if len(b) < 7: return
        n = 5 + b[2]
        if len(b) < n: return
        f, s.b = b[:n], b[n:]; s.sync = True; s.n["frames"] += 1
        if crc(f): s.exp.append(("X", 1)); return
        v = int.from_bytes(f[3:-2], "big", signed=True); s.exp.append(("W", (f[0] - 1) << 28 | 2 << 25 | v & 0xFFFFFF))
    def line(s, t):
        t = t.strip()
        if not re.fullmatch(r"(B|T)[0-9A-F]{2}|X[0-9A-F]|W[0-9A-F]{8}|D[0-9A-F]{4}|C[0-9A-F]{16}", t): return
        k, v = t[0], int(t[1:], 16); s.at = time.monotonic()
        if k == "B":
            if s.raw: s.say("   in  %02X" % v)
            s.b += bytes([v]); s.frame()
        elif k == "T":
            if s.raw: s.say("   out %02X %s" % (v, chr(v) if 32 <= v < 127 else ""))
            if not s.osync:
                if v == 36 and s.due: s.osync = True
                else: return
            s.o += bytes([v])
            if v == 10:
                w = s.due.pop(0) if s.due else None; got = s.o; s.o = b""; s.n["out"] += 1
                if w != got: s.wrong("sentence %r, wanted %r" % (got, w))
                else: s.say("                                                 out: %s" % got.decode().strip())
        elif k in "WX":
            if not s.sync: return
            e = s.exp.pop(0) if s.exp else None
            if e != (k, v): s.wrong("the Tang says %s, the bytes on the wire say %s" % (t, "%s%X" % e if e else "nothing"))
            if k == "W":
                ch, x = v >> 28, (v & 0xFFFFFF) - ((v >> 23 & 1) << 24); s.n["good"] += 1; s.seen[ch] = s.seen.get(ch, 0) + 1; s.due.append(sentence(ch, x)); s.say("in: unit %d, channel %d, value %d" % (ch + 1, ch, x))
            else: s.n["refused"] += 1; s.whys[v] = s.whys.get(v, 0) + 1; s.say("in: refused, %s" % WHY.get(v, v))
        elif k == "D": s.d.append(v)
        else:
            c = [v >> 48, v >> 32 & 0xFFFF, v >> 16 & 0xFFFF, v & 0xFFFF]; s.secs += 1
            if s.lost0 is None: s.lost0 = c[3]
            if s.c is not None and c[:2] == s.c[:2]: s.quiet += 1; s.say("   nothing came on the wire from the ESP32 for a second. IO17 to Tang pin 72, GND to GND?")
            if c[3] != s.lost0: s.wrong("%d reports of the Tang lost" % (c[3] - s.lost0)); s.lost0 = c[3]
            s.c = c
    def verdict(s, esp=None):
        r = list(s.bad)
        if s.c is None: return ["nothing was heard from the Tang. Is it loaded, and is this its port?"]
        if not s.n["good"]: r.append("no good frame came in. IO17 to Tang pin 72, GND to GND?")
        for ch in range(4):
            if s.n["good"] and ch not in s.seen: r.append("nothing from unit %d" % (ch + 1))
        if s.n["good"] and not s.whys.get(1): r.append("none of the damaged frames was refused")
        if set(s.whys) - {1}: r.append("refused for other reasons than the check sum: " + ", ".join("%s %d times" % (WHY.get(k, k), n) for k, n in sorted(s.whys.items()) if k != 1))
        if s.quiet: r.append("%d seconds without anything on the wire" % s.quiet)
        if len(s.due) > 1: r.append("%d sentences did not go out" % len(s.due))
        if esp is not None:
            a, b = esp
            if a is None or b is None or b[0] <= a[0]: r.append("the ESP32 said nothing on its port")
            else:
                n, w, m = b[2] - a[2], b[3] - a[3], b[4] - a[4]
                if w or m or n < 1: r.append("the ESP32 got %d back right, %d wrong, %d missing. Tang pin 86 to IO16?" % (n, w, m))
        return r
def espline(t):
    m = re.search(r"sent (\d+) good and (\d+) damaged; back (\d+) right, (\d+) wrong, (\d+) missing", t); return tuple(map(int, m.groups())) if m else None
class Port:
    def __init__(s, dev):
        import termios
        s.fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK); a = termios.tcgetattr(s.fd); a[0] = a[1] = a[3] = 0; a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL; a[4] = a[5] = termios.B115200; a[6][termios.VMIN] = a[6][termios.VTIME] = 0
        termios.tcsetattr(s.fd, termios.TCSANOW, a); termios.tcflush(s.fd, termios.TCIOFLUSH); s.buf = b""
    def lines(s):
        try: s.buf += os.read(s.fd, 4096)
        except BlockingIOError: pass
        *L, s.buf = s.buf.split(b"\n"); return [x.decode("ascii", "replace") for x in L]
def ports():
    r = []
    for d in sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"), key=lambda p: (len(p), p)):
        p = os.path.realpath("/sys/class/tty/%s/device" % os.path.basename(d)); t = ""
        while p != "/" and not t:
            if os.path.exists(p + "/idVendor"): t = " ".join(open(p + "/" + q).read().strip() for q in ("idVendor", "idProduct", "manufacturer", "product") if os.path.exists(p + "/" + q))
            p = os.path.dirname(p)
        r.append((d, t, "esp" if t.lower().startswith(("10c4", "1a86")) else "tang" if t.lower().startswith("0403") or "sipeed" in t.lower() else ""))
    return r
def main(a):
    opt = {}
    for k in ("--port", "--esp"):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    P = ports(); what = a[0] if a else "live"
    if what not in ("live", "test", "bytes", "ports"): print(__doc__); return 2
    if what == "ports": print("\n".join("%-14s %-6s %s" % (d, k or "?", t) for d, t, k in P) or "no serial ports"); return 0
    tang = opt.get("--port") or next((d for d, t, k in reversed(P) if k == "tang"), None); esp = opt.get("--esp") or next((d for d, t, k in P if k == "esp"), None)       # the Tang shows two ports; the second is the FPGA's
    if not tang: print("the Tang's port was not found. Is it plugged in? These are there:"); main(["ports"]); return 2
    secs = float(a[1]) if what == "test" and len(a) > 1 else 30; print("Tang on %s, ESP32 on %s%s" % (tang, esp or "no port of this PC (not needed)", "; watching for %d s" % secs if what == "test" else "; Ctrl-C ends"), flush=True)
    try: T = Port(tang)
    except OSError as e: print("%s can not be opened: %s" % (tang, e.strerror)); return 2
    E = None
    if esp:
        try: E = Port(esp)                                                          # on many boards opening the port starts the ESP32 again: 2 s for that
        except OSError as e: print("%s can not be opened (%s); going on without it" % (esp, e.strerror))
    if E:
        t = time.monotonic() + 2.5
        while time.monotonic() < t: E.lines(); T.lines(); time.sleep(0.05)
    w = Watch(print if what != "test" else lambda t: None, what == "bytes"); t0 = time.monotonic(); first = last = None; told = 0
    try:
        while what != "test" or time.monotonic() - t0 < secs:
            select.select([T.fd] + ([E.fd] if E else []), [], [], 0.2); [w.line(x) for x in T.lines()]
            for x in E.lines() if E else ():
                q = espline(x)
                if q: first = first or q; last = q; what != "test" and print("   " + x.strip())
            if w.at is None and time.monotonic() - t0 > 3 and not told: told = 1; print("   nothing from the Tang yet. Loaded? Try the other port with --port (see: ports)")
            if what == "test" and time.monotonic() - t0 > told + 5: told += 5; print("  %2d s: %d good, %d refused, %d sentences, %d not right" % (told, w.n["good"], w.n["refused"], w.n["out"], len(w.bad)), flush=True)
    except KeyboardInterrupt: print()
    R = w.verdict((first, last) if E else None); D = sorted(w.d); L = ["rw1, %s, %.0f s" % (time.strftime("%Y-%m-%d %H:%M"), time.monotonic() - t0), "wire in:  %d frames, %d good, %d refused (%s)" % (w.n["frames"], w.n["good"], w.n["refused"], ", ".join("%s %d" % (WHY.get(k, k), n) for k, n in sorted(w.whys.items())) or "-"), "wire out: %d sentences, each as the bytes that came in say" % w.n["out"] if not w.bad else "wire out: %d sentences, %d things not right" % (w.n["out"], len(w.bad))]
    if D: L.append("translation, from the end of a frame to the first byte of its sentence: %.2f to %.2f microseconds" % (D[0] / 27, D[-1] / 27))
    if first and last: L.append("the ESP32 counted: %d sent good, %d back right, %d wrong, %d missing" % tuple(last[i] - first[i] for i in (0, 2, 3, 4)))
    L += ["  - " + x for x in R[:8]] + ["REAL WIRE rw1 %s" % ("FAIL" if R else "PASS")]; print("\n".join(L))
    if what == "test": open("rw1_result.txt", "w").write("\n".join(L) + "\n")
    return bool(R)
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
