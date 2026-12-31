#!/usr/bin/env python3
"""ports_v1.py: what is plugged in, and on which port. Linux, no extra packages; only looks, opens nothing.
    python3 ports_v1.py          the list
    python3 ports_v1.py watch    says what comes and goes while you plug things in and out; Ctrl-C ends
A new board: add a line to KNOWN with the two numbers lsusb shows."""
import glob, os, sys, time
KNOWN = {"0403:6010": "Tang Nano 20K", "0403:6014": "programming cable of the Kintex card", "10c4:ea60": "ESP32 (CP210x)", "1a86:7523": "a board with a CH340 (often an ESP32 or Arduino)", "1a86:55d4": "a board with a CH9102 (often an ESP32)", "303a:1001": "ESP32 with USB of its own", "0403:6001": "USB serial adapter (FT232R)", "067b:2303": "USB serial adapter (PL2303)", "2341:0043": "Arduino Uno"}
def look(dev="/dev", sys_="/sys/class/tty"):
    L = []
    for d in sorted(glob.glob(dev + "/ttyUSB*") + glob.glob(dev + "/ttyACM*"), key=lambda p: (len(p), p)):
        p = os.path.realpath("%s/%s/device" % (sys_, os.path.basename(d))); n = {}; part = ""
        while len(p) > 1:
            def rd(q): return open(p + "/" + q).read().strip() if os.path.exists(p + "/" + q) else ""
            part = part or rd("bInterfaceNumber")
            if rd("idVendor"): n = {q: rd(q) for q in ("idVendor", "idProduct", "manufacturer", "product", "serial")}; break
            p = os.path.dirname(p)
        i = "%s:%s" % (n.get("idVendor", "?"), n.get("idProduct", "?")); what = "iCEBreaker" if "icebreaker" in n.get("product", "").lower() else KNOWN.get(i, "not known to this tool")
        if i == "0403:6010": what += ", serial port (use this one)" if part == "01" else ", loading port"
        L.append((d, what, i, " ".join(x for x in (n.get("manufacturer"), n.get("product")) if x)))
    return L
def show(L): print("\n".join("%-14s %-44s %s  %s" % x for x in L) or "no serial ports. Plugged in? Some USB cables only carry power.")
def main(a):
    if a and a[0] not in ("watch",): print(__doc__); return 2
    L = look(); show(L)
    if a:
        print("watching; plug something in or out", flush=True)
        try:
            while True:
                time.sleep(0.5); N = look()
                if {x[0] for x in N} != {x[0] for x in L}: time.sleep(0.5); N = look()
                for x in L:
                    if x not in N: print("gone:  %s %s" % x[:2], flush=True)
                for x in N:
                    if x not in L: print("new:   %s %s  (%s %s)" % x, flush=True)
                L = N
        except KeyboardInterrupt: print()
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
