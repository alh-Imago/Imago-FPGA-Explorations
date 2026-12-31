#!/usr/bin/env python3
"""rw4_monitor_v1.py: watches build rw4: Modbus units and a GPS receiver on two lines of the Tang Nano 20K at once. Linux, no extra packages.
    python3 rw4_monitor_v1.py                live view until Ctrl-C: one line a second, all readings together
    python3 rw4_monitor_v1.py test [SECONDS] watches (30 s if not given), says PASS or FAIL and writes rw4_result.txt
    python3 rw4_monitor_v1.py ports          which serial port is what
  --show                   shows WHERE YOU ARE. Without it only the distance from the first fix. The result file never has the position.
  --port /dev/ttyUSBx      the Tang's port      --esp /dev/ttyUSBy   the port of the ESP32 that plays one or both (not needed)
  --only modbus | gps      only one of the two is wired up
What the Tang says is compared with the bytes on both lines, by the two judges of builds rw2 and rw3 (rw2_monitor_v1.py, rw3_monitor_v1.py)."""
import os, re, select, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rw2_monitor_v1 as MB, rw3_monitor_v1 as GP; from rw3_monitor_v1 import Port, ports
class Watch:
    def __init__(s, only=None): s.m, s.g = MB.Watch(), GP.Watch(); s.only = only; s.units = {}; s.odd = []; s.at = None; s.lost0 = None
    def line(s, t):
        t = t.strip()
        if not re.fullmatch(r"[BGT][0-9A-F]{2}|[XYN][0-9A-F]|W[0-9A-F]{8}|D[0-9A-F]{4}|[CE][0-9A-F]{16}", t): return
        s.at = time.monotonic(); k = t[0]
        if k in "BTXNDC": s.m.line(t)
        elif k == "G": s.g.line("B" + t[1:])
        elif k == "Y": s.g.line("X" + t[1:])
        elif k == "E":
            v = int(t[1:], 16); lost = v >> 16 & 0xFFFF
            if s.lost0 is not None and lost != s.lost0: s.odd.append("%d readings found no room where the two streams join" % (lost - s.lost0))
            s.lost0 = lost; s.g.line("C%04X%04X%04X0000" % (v >> 48, v >> 32 & 0xFFFF, v & 0xFFFF))
        else:
            v = int(t[1:], 16); c = v >> 25 & 7
            if c == 2: s.m.line(t); x = v & 0xFFFFFF; s.units[v >> 28] = x - (x >> 23 << 24)
            elif c == 3: s.g.line(t)
            else: s.odd.append("a reading of neither line: %08X" % v)
    def now(s, show=False):
        g = s.g; u = " ".join("%6s" % s.units.get(i, "-") for i in range(4)); v = g.v
        if v.get(4, 0) < 100: p = "GPS: no fix yet"
        else:
            n, e = g.metres(v.get(0, 0), v.get(1, 0)); p = "GPS: %d satellites, %s%.0f m north %.0f m east of the first, %.1f km/h" % (v[4] % 100, "%.5f %.5f, " % (v.get(0, 0) / 1e5, v.get(1, 0) / 1e5) if show else "", n, e, v.get(2, 0) * 1.852 / 1000)
        return "units 1 to 4: %s | %s | refused %d and %d, silent %d" % (u, p, s.m.n["refused"], g.n["refused"], s.m.n["none"])
    def verdict(s, em=None, eg=None):
        if s.m.c is None: return ["nothing was heard from the Tang. Is it loaded, and is this its port?"]
        r = list(s.odd)
        if s.only != "gps": r += ["Modbus: " + x for x in s.m.verdict(em)]
        if s.only != "modbus": r += ["GPS: " + x.replace("Tang pin 72", "Tang pin 71") for x in s.g.verdict(eg)]
        return r
def main(a):
    opt = {}; show = "--show" in a; a = [x for x in a if x != "--show"]
    for k in ("--port", "--esp", "--only"):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    P = ports(); what = a[0] if a else "live"
    if what not in ("live", "test", "ports") or opt.get("--only") not in (None, "modbus", "gps"): print(__doc__); return 2
    if what == "ports": return GP.main(["ports"])
    tang = opt.get("--port") or next((d for d, t, k in reversed(P) if k == "tang"), None); esp = opt.get("--esp") or next((d for d, t, k in P if k == "esp"), None)
    if not tang: print("the Tang's port was not found. Is it plugged in? These are there:"); GP.main(["ports"]); return 2
    secs = float(a[1]) if what == "test" and len(a) > 1 else 30; print("Tang on %s, ESP32 on %s%s" % (tang, esp or "no port of this PC (not needed)", "; watching for %d s" % secs if what == "test" else "; Ctrl-C ends"), flush=True)
    try: T = Port(tang)
    except OSError as e: print("%s can not be opened: %s" % (tang, e.strerror)); return 2
    E = None
    if esp:
        try: E = Port(esp)
        except OSError as e: print("%s can not be opened (%s); going on without it" % (esp, e.strerror))
        else:
            t = time.monotonic() + 2.5
            while time.monotonic() < t: E.lines(); T.lines(); time.sleep(0.05)
    w = Watch(opt.get("--only")); t0 = time.monotonic(); fm = lm = fg = lg = None; told = 0; step = 5 if what == "test" else 1
    try:
        while what != "test" or time.monotonic() - t0 < secs:
            select.select([T.fd] + ([E.fd] if E else []), [], [], 0.2); [w.line(x) for x in T.lines()]
            for x in E.lines() if E else ():
                q = MB.espline(x)
                if q: fm = fm or q; lm = q
                q = GP.espline(x)
                if q: fg = fg or q; lg = q
            if time.monotonic() - t0 > told + step:
                told += step
                if w.at is None: print("   nothing from the Tang yet. Loaded? (python3 rw4_monitor_v1.py ports)", flush=True)
                elif what == "test": print("  %2d s: Modbus %d asked, %d good; GPS %d sentences good, %s; %d not right" % (told, w.m.n["asked"], w.m.n["good"], w.g.n["good"], "%d satellites" % (w.g.v[4] % 100) if w.g.v.get(4, 0) >= 100 else "no fix yet", len(w.m.bad) + len(w.g.bad) + len(w.odd)), flush=True)
                else: print(w.now(show), flush=True)
    except KeyboardInterrupt: print()
    m, g = w.m.n, w.g.n; R = w.verdict((fm, lm) if fm else None, (fg, lg) if fg else None)
    L = ["rw4, %s, %.0f s%s" % (time.strftime("%Y-%m-%d %H:%M"), time.monotonic() - t0, ", played by the ESP32: " + " and ".join(n for n, x in (("Modbus", fm), ("GPS", fg)) if x) if fm or fg else ""),
         "Modbus: asked %d times: %d good answers, %d refused, %d without an answer" % (m["asked"], m["good"], m["refused"], m["none"]), "GPS:    %d good sentences, %d refused; %d fixes, the farthest %.0f m from the first" % (g["good"], g["refused"], g["fixes"], w.g.far), "together: %d readings in one stream" % (m["good"] + g["words"])]
    if lm: L.append("the ESP32 counted: %d requests heard, %d answered, %d damaged, %d kept silent" % tuple(lm[i] - fm[i] for i in range(4)))
    if lg: L.append("                   %d sentences, %d damaged" % (lg[1] - fg[1], lg[2] - fg[2]))
    fix = g["fixes"] or w.only == "modbus"; L += ["  - " + x for x in R[:8]] + ["TWO LINES rw4 %s" % ("FAIL" if R else "PASS" if fix else "PASS, BUT THE GPS HAS NO FIX YET")]; print("\n".join(L))
    if what == "test": open("rw4_result.txt", "w").write("\n".join(L) + "\n")
    return bool(R)
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
