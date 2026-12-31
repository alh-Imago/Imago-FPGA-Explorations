#!/usr/bin/env python3
"""rw2_monitor_v1.py: watches build rw2: the Tang Nano 20K asks four Modbus units on an RS-485 line, an ESP32 plays them. Linux, no extra packages.
    python3 rw2_monitor_v1.py                live view until Ctrl-C
    python3 rw2_monitor_v1.py test [SECONDS] watches (30 s if not given), then says PASS or FAIL and writes rw2_result.txt
    python3 rw2_monitor_v1.py bytes          shows every byte on the line
    python3 rw2_monitor_v1.py ports          which serial port is what
  --port /dev/ttyUSBx      the Tang's port, if it is not found by itself
  --esp /dev/ttyUSBy       the ESP32's port (not needed; if there, what the ESP32 counted is compared too). Close the Arduino Serial Monitor first.
Requests and answers are worked out again here from the bytes on the line: what the Tang says must agree with them."""
import glob, os, re, select, sys, time
WHY = {1: "check sum wrong", 2: "wrong format", 3: "unknown unit", 4: "cut short", 5: "value over 24 bits", 6: "not what was asked for"}
def crc(b):
    c = 0xFFFF
    for x in b:
        c ^= x
        for _ in range(8): c = c >> 1 ^ 0xA001 if c & 1 else c >> 1
    return c
class Watch:
    """takes the lines of the Tang; .n counts, .bad lists what is not right"""
    def __init__(s, say=lambda t: None, raw=False): s.say, s.raw = say, raw; s.n = dict(asked=0, good=0, refused=0, none=0, stray=0); s.bad = []; s.o = b""; s.b = b""; s.q = None; s.last = None; s.d = []; s.seen = {}; s.c = None; s.lost0 = None; s.at = None; s.first = True
    def wrong(s, t): s.bad.append(t); s.say("   NOT RIGHT: " + t)
    def size(s): return 7 if s.q == 4 else 9
    def good(s):
        """the good answer to the last request in the bytes since then, or None"""
        n = s.size()
        for i in range(len(s.b) - n + 1):
            f = s.b[i:i + n]
            if f[0] == s.q and f[1] == (4 if s.q == 4 else 3) and f[2] == n - 5 and crc(f) == 0: return f
    def end(s, kind, v):
        if s.q is None:
            if not s.first: s.wrong("the Tang says %s without having asked" % kind)
            return
        f = s.good(); s.n["stray"] += len(s.b) - (s.size() if kind != "N" else 0) if len(s.b) >= s.size() or kind == "N" else 0
        if kind == "W":
            s.n["good"] += 1; s.seen[s.q] = s.seen.get(s.q, 0) + 1
            if f is None or (s.q - 1) << 28 | 2 << 25 | int.from_bytes(f[3:-2], "big", signed=True) & 0xFFFFFF != v: s.wrong("the Tang says %08X, the bytes on the line do not" % v)
            x = v & 0xFFFFFF; s.say("asked unit %d: channel %d, value %d" % (s.q, v >> 28, x - (x >> 23 << 24)))
        elif kind == "X":
            s.n["refused"] += 1; s.say("asked unit %d: refused, %s" % (s.q, WHY.get(v, v)))
            if f is not None: s.wrong("a good answer of unit %d was refused" % s.q)
            if v != 1: s.wrong("refused as '%s'" % WHY.get(v, v))
        else:
            s.n["none"] += 1; s.say("asked unit %d: no answer" % s.q)
            if f is not None: s.wrong("a good answer of unit %d was not taken" % s.q)
            if v != s.q: s.wrong("no answer from unit %d, but unit %d was asked" % (v, s.q))
        s.q = None
    def line(s, t):
        t = t.strip()
        if not re.fullmatch(r"(B|T)[0-9A-F]{2}|[XN][0-9A-F]|W[0-9A-F]{8}|D[0-9A-F]{4}|C[0-9A-F]{16}", t): return
        k, v = t[0], int(t[1:], 16); s.at = time.monotonic()
        if k == "B":
            if s.raw: s.say("   in  %02X" % v)
            s.b += bytes([v])
        elif k == "T":
            if s.raw: s.say("   out %02X" % v)
            s.o += bytes([v])
            if s.first:                                                            # started in the middle of a request: look for the first whole one
                s.o = s.o[-8:]
                if len(s.o) < 8 or crc(s.o) or not 1 <= s.o[0] <= 4: return
            if len(s.o) == 8:
                o, s.o = s.o, b""
                if not s.first and s.q is not None: s.wrong("unit %d was asked, and nothing more was said of it" % s.q)
                u = o[0]; w = bytes([u, 4 if u == 4 else 3, 0, 0, 0, 1 if u == 4 else 2])
                if o[:6] != w or crc(o): s.wrong("request %s" % o.hex(" "))
                if s.last and u != s.last % 4 + 1: s.wrong("unit %d asked after unit %d" % (u, s.last))
                s.q = s.last = u; s.b = b""; s.first = False; s.n["asked"] += 1
        elif k == "W": s.end("W", v)
        elif k == "X":
            if v in (1, 5, 6): s.end("X", v)                                       # 2, 3, 4: noise before an answer; counted as stray bytes
        elif k == "N": s.end("N", v)
        elif k == "D": s.d.append(v)
        else:
            if s.lost0 is None: s.lost0 = v & 0xFFFF
            if v & 0xFFFF != s.lost0: s.wrong("%d reports of the Tang lost" % ((v & 0xFFFF) - s.lost0)); s.lost0 = v & 0xFFFF
            s.c = v
    def verdict(s, esp=None):
        r = list(s.bad); n = s.n
        if s.c is None: return ["nothing was heard from the Tang. Is it loaded, and is this its port?"]
        if not n["asked"]: r.append("the Tang asked nobody")
        if not n["good"]:
            heard = None if esp is None or esp[0] is None or esp[1] is None else esp[1][0] - esp[0][0]
            r.append("no good answer came. " + ("The ESP32 hears the Tang, so look at the way back: ESP32 IO17 and IO21, the Tang's TX-O to pin 72, and that the Tang's RTS goes low" if heard else "The ESP32 does not hear the Tang: pin 86 to RX-I, pin 53 to RTS, A to A and B to B, the ESP32's TX-O to IO16" if heard == 0 else "Is the ESP32 running? See the README, 'No answer'"))
        for u in range(1, 5):
            if n["good"] and u not in s.seen: r.append("no good answer from unit %d" % u)
        if n["good"] and not n["refused"]: r.append("none of the damaged answers was refused")
        if n["good"] and n["none"] > n["asked"] * 0.13 + 2: r.append("%d of %d requests without an answer; one in ten is meant to be" % (n["none"], n["asked"]))
        if n["good"] and n["refused"] > n["asked"] * 0.13 + 2: r.append("%d of %d answers damaged; one in ten is meant to be" % (n["refused"], n["asked"]))
        if esp is not None:
            a, b = esp
            if a is None or b is None or b[4] <= a[4]: r.append("the ESP32 said nothing on its port")
            else:
                for i, k, t in ((0, "asked", "requests heard"), (1, "good", "good answers"), (2, "refused", "damaged answers"), (3, "none", "silences")):
                    if abs((b[i] - a[i]) - n[k]) > (22 if i < 2 else 4): r.append("%s: the ESP32 counted %d, here %d" % (t, b[i] - a[i], n[k]))
        return r
def espline(t, c=[0]):
    m = re.search(r"heard (\d+) requests; answered (\d+), damaged (\d+), kept silent (\d+)", t); c[0] += 1; return tuple(map(int, m.groups())) + (c[0],) if m else None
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
            if what == "test" and time.monotonic() - t0 > told + 5: told += 5; print("  %2d s: %d asked, %d good, %d refused, %d no answer, %d not right" % (told, w.n["asked"], w.n["good"], w.n["refused"], w.n["none"], len(w.bad)), flush=True)
    except KeyboardInterrupt: print()
    R = w.verdict((first, last) if E else None); D = sorted(w.d); L = ["rw2, %s, %.0f s" % (time.strftime("%Y-%m-%d %H:%M"), time.monotonic() - t0), "asked %d times: %d good answers, %d refused, %d without an answer; %d stray bytes" % (w.n["asked"], w.n["good"], w.n["refused"], w.n["none"], w.n["stray"])]
    if D: L.append("from the end of a request to its good answer: %.1f to %.1f ms" % (D[0] / 1000, D[-1] / 1000))
    if first and last: L.append("the ESP32 counted: %d requests heard, %d answered, %d damaged, %d kept silent" % tuple(last[i] - first[i] for i in range(4)))
    L += ["  - " + x for x in R[:8]] + ["RS-485 LINE rw2 %s" % ("FAIL" if R else "PASS")]; print("\n".join(L))
    if what == "test": open("rw2_result.txt", "w").write("\n".join(L) + "\n")
    return bool(R)
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
