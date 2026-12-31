#!/usr/bin/env python3
"""rw3_monitor_v1.py: watches build rw3: a GPS receiver on a wire of the Tang Nano 20K. Linux, no extra packages.
    python3 rw3_monitor_v1.py                live view until Ctrl-C
    python3 rw3_monitor_v1.py test [SECONDS] watches (30 s if not given), says PASS or FAIL and writes rw3_result.txt
    python3 rw3_monitor_v1.py bytes --show   shows every sentence as it comes
    python3 rw3_monitor_v1.py ports          which serial port is what
  --show                   shows WHERE YOU ARE. Without it only the distance from the first fix is shown, so that the output can be passed on. The result file never has the position.
  --port /dev/ttyUSBx      the Tang's port, if it is not found by itself
  --esp /dev/ttyUSBy       the port of an ESP32 that plays the GPS (not needed)
What the Tang says is compared with the text on the wire, worked out here on its own (gps_nmea_v1.py)."""
import glob, math, os, re, select, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gps_nmea_v1 import judge, word
WHY = {1: "check sum wrong", 2: "wrong format", 4: "cut short", 5: "value over 24 bits"}
def espline(t, c=[0]):
    m = re.search(r"plays GPS: second (\d+), (\d+) sentences, (\d+) damaged", t); return tuple(map(int, m.groups())) if m else None
class Watch:
    """takes the lines of the Tang; .n counts, .bad lists what is not right"""
    def __init__(s, say=lambda t: None, raw=False, show=False): s.say, s.raw, s.show = say, raw, show; s.n = dict(good=0, refused=0, words=0, fixes=0); s.bad = []; s.t = None; s.exp = []; s.d = []; s.c = None; s.lost0 = s.drop0 = None; s.at = None; s.base = None; s.v = {}; s.whys = {}; s.far = 0; s.fixat = None; s.t0 = time.monotonic(); s.nbytes = s.before = s.silent = 0; s.kinds = {}
    def wrong(s, t): s.bad.append(t); s.say("   NOT RIGHT: " + t)
    def sentence(s, x):
        y, w = judge(x); s.kinds[x[3:6]] = s.kinds.get(x[3:6], 0) + (y == 0)
        if s.exp: s.wrong("%d things the Tang should have said did not come" % len(s.exp)); s.exp = []
        s.exp = [("X", y)] if y else [("W", word(c, v)) for c, v in w]; s.n["good"] += not y
        if s.raw and s.show: s.say("   " + x)
    def metres(s, la, lo):
        if s.base is None: s.base = (la, lo)
        return (la - s.base[0]) * 1.11319, (lo - s.base[1]) * 1.11319 * math.cos(math.radians(la / 1e5))
    def value(s, c, v):
        s.v[c] = v; s.n["words"] += 1
        if c == 4:
            if v < 100: s.say("no fix yet, %d satellites used" % (v % 100))
            elif s.fixat is None: s.fixat = time.monotonic() - s.t0
        elif c == 1 and 0 in s.v:
            s.n["fixes"] += 1; n, e = s.metres(s.v[0], v); s.far = max(s.far, math.hypot(n, e)); q = s.v.get(4, 0)
            s.say("fix with %d satellites: %s%.0f m north, %.0f m east of the first" % (q % 100, "%.5f, %.5f; " % (s.v[0] / 1e5, v / 1e5) if s.show else "", n, e))
        elif c == 2: s.say("                                                      speed %.1f km/h" % (v * 1.852 / 1000))
        elif c == 3: s.say("                                                      height %.1f m" % (v / 10))
    def line(s, t):
        t = t.strip()
        if not re.fullmatch(r"B[0-9A-F]{2}|X[0-9A-F]|W[0-9A-F]{8}|D[0-9A-F]{4}|C[0-9A-F]{16}", t): return
        k, v = t[0], int(t[1:], 16); s.at = time.monotonic()
        if k == "B":
            s.nbytes += 1; ch = chr(v)
            if ch == "$": s.t = "$"
            elif s.t is not None:
                s.t += ch
                if len(s.t) > 3 and s.t[-3] == "*": x, s.t = s.t, None; s.sentence(x)
                elif not 32 <= v < 127: s.t = None
        elif k in "XW":
            if not s.exp:
                if k == "X" and v in (2, 4): pass                                 # cut short, or something that is no text: only the Tang can see that
                elif s.n["good"] or s.n["refused"]: s.wrong("the Tang says %s, the text on the wire does not" % ("refused, " + WHY.get(v, str(v)) if k == "X" else "word %d" % (v >> 28)))
            elif s.exp[0] != (k, v): s.wrong("the Tang says %s, wanted something else" % ("refused, " + WHY.get(v, str(v)) if k == "X" else "a wrong word on channel %d" % (v >> 28))); s.exp = []
            else: s.exp.pop(0)
            if k == "X": s.n["refused"] += 1; s.whys[v] = s.whys.get(v, 0) + 1; s.say("refused: " + WHY.get(v, str(v)))
            else: s.value(v >> 28, (v & 0xFFFFFF) - ((v >> 23 & 1) << 24))
        elif k == "D": s.d.append(v)
        else:
            if s.lost0 is None: s.lost0, s.drop0 = v & 0xFFFF, v >> 16 & 0xFFFF
            if v & 0xFFFF != s.lost0: s.wrong("%d reports of the Tang lost" % ((v & 0xFFFF) - s.lost0)); s.lost0 = v & 0xFFFF
            if v >> 16 & 0xFFFF != s.drop0: s.wrong("the words of %d sentences were not taken in time" % ((v >> 16 & 0xFFFF) - s.drop0)); s.drop0 = v >> 16 & 0xFFFF
            if s.c is not None and s.before and s.nbytes == s.before: s.silent += 1; s.say("   nothing came from the GPS for a second")
            s.c = v; s.before = s.nbytes
    def verdict(s, esp=None):
        r = list(s.bad); n = s.n
        if s.c is None: return ["nothing was heard from the Tang. Is it loaded, and is this its port?"]
        if not s.nbytes: r.append("nothing came in on the wire. GPS TX to Tang pin 72, GND to GND, 3.3 V to VCC?")
        elif not n["good"]: r.append("something came in, but no good sentence. Another speed than 9600 baud?")
        else:
            for k in ("GGA", "RMC"):
                if not s.kinds.get(k): r.append("no good %s sentence" % k)
        if s.silent: r.append("%d seconds without anything on the wire; a GPS talks every second" % s.silent)
        if esp is not None and None not in esp and esp[1][0] > esp[0][0]:
            a, b = esp; m = b[1] - a[1]; h = b[2] - a[2]
            if abs(n["good"] + n["refused"] - m) > 17: r.append("the ESP32 sent %d sentences, here %d" % (m, n["good"] + n["refused"]))
            if abs(n["refused"] - h) > 1: r.append("the ESP32 damaged %d, %d were refused" % (h, n["refused"]))
            if b[0] - a[0] > 11 and not n["refused"]: r.append("none of the damaged sentences was refused")
        elif n["refused"] > 2 + n["good"] // 50: r.append("%d sentences refused: a bad joint, or a long wire?" % n["refused"])
        return r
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
        r.append((d, t, "esp" if t.lower().startswith(("10c4", "1a86")) else "tang" if t.lower().startswith("0403 6010") or "sipeed" in t.lower() else "kintex" if t.lower().startswith("0403 6014") else ""))
    return r
def main(a):
    opt = {}; show = "--show" in a; a = [x for x in a if x != "--show"]
    for k in ("--port", "--esp"):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    P = ports(); what = a[0] if a else "live"
    if what not in ("live", "test", "bytes", "ports"): print(__doc__); return 2
    if what == "bytes" and not show: print("the sentences say where you are; to see them all the same: bytes --show"); return 2
    if what == "ports": print("\n".join("%-14s %-24s %s" % (d, {"esp": "ESP32", "tang": "Tang", "kintex": "cable of the Kintex card"}.get(k, "?") + (" <- this one" if d == next((x for x, _, q in reversed(P) if q == "tang"), 0) else ""), t) for d, t, k in P) or "no serial ports"); return 0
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
    w = Watch(print if what != "test" else lambda t: None, what == "bytes", show); t0 = time.monotonic(); first = last = None; told = 0
    try:
        while what != "test" or time.monotonic() - t0 < secs:
            select.select([T.fd] + ([E.fd] if E else []), [], [], 0.2); [w.line(x) for x in T.lines()]
            for x in E.lines() if E else ():
                q = espline(x)
                if q: first = first or q; last = q; what != "test" and print("   " + x.strip())
            if w.at is None and time.monotonic() - t0 > 3 and not told: told = 1; print("   nothing from the Tang yet. Loaded? Try the other port with --port (see: ports)")
            if what == "test" and time.monotonic() - t0 > told + 5: told += 5; print("  %2d s: %d sentences good, %d refused, %d words, %s, %d not right" % (told, w.n["good"], w.n["refused"], w.n["words"], "%d satellites" % (w.v[4] % 100) if w.v.get(4, 0) >= 100 else "no fix yet", len(w.bad)), flush=True)
    except KeyboardInterrupt: print()
    R = w.verdict((first, last) if E else None); D = sorted(w.d); L = ["rw3, %s, %.0f s%s" % (time.strftime("%Y-%m-%d %H:%M"), time.monotonic() - t0, ", the GPS played by the ESP32" if first else ""), "%d good sentences (%s), %d refused (%s); %d words" % (w.n["good"], ", ".join("%s %d" % (k, n) for k, n in sorted(w.kinds.items()) if n), w.n["refused"], ", ".join("%s %d" % (WHY.get(k, k), n) for k, n in sorted(w.whys.items())) or "-", w.n["words"])]
    if D: L.append("from the last byte of a sentence to its first word: %.2f to %.2f microseconds" % (D[0] / 27, D[-1] / 27))
    L.append("%d fixes, the farthest %.0f m from the first; %d satellites at the end" % (w.n["fixes"], w.far, w.v.get(4, 0) % 100) if w.n["fixes"] else "NO FIX YET: the wire is right, the GPS does not know where it is. Antenna to the sky, outside or at a window; the first time can take many minutes")
    if first and last: L.append("the ESP32 counted: %d sentences, %d damaged" % (last[1] - first[1], last[2] - first[2]))
    L += ["  - " + x for x in R[:8]] + ["GPS rw3 %s" % ("FAIL" if R else "PASS" if w.n["fixes"] else "WIRE PASS, NO FIX YET")]; print("\n".join(L))
    if what == "test": open("rw3_result.txt", "w").write("\n".join(L) + "\n")
    return bool(R)
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
