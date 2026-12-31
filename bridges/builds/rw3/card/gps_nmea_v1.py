"""gps_nmea_v1.py: what wf_gps_rx_v1.v must say to a sentence, worked out on its own from the text (whole numbers only)."""
import re
CH = {0: "latitude", 1: "longitude", 2: "speed", 3: "height", 4: "status", 5: "time", 6: "date", 7: "hdop"}
def total(t):
    x = 0
    for c in t: x ^= ord(c)
    return x
def num(t, d, neg=False):
    m = re.fullmatch(r"(-?)(\d+)(?:\.(\d*))?", t)
    if not m or (m[1] and not neg): raise ValueError(t)
    v = int(m[2] + ((m[3] or "") + "0" * d)[:d]); return -v if m[1] else v
def pos(t, w):
    if not re.fullmatch(r"\d{%d}(\.\d*)?" % (w + 2), t): raise ValueError(t)
    d = int(t[:w]); m = num(t[w:], 5)
    if m >= 6000000 or d > (90 if w == 2 else 180) or (d == (90 if w == 2 else 180) and m): raise ValueError(t)
    return d * 100000 + (m + 30) // 60
def judge(s):
    """s: the text from $ to the two check digits. Returns (why, words): why 0 = good; words = [(channel, value), ...]"""
    m = re.fullmatch(r"\$([ -~]*?)\*([0-9A-F]{2})", s)
    if not m: return 2, []
    if total(m[1]) != int(m[2], 16): return 1, []
    f = m[1].split(","); k = f[0][2:] if len(f[0]) == 5 else ""
    if k not in ("GGA", "RMC"): return 0, []
    try:
        if len(f) < 9: raise ValueError
        f += [""] * 10; w = []; big = False
        if k == "GGA":
            q = num(f[6], 0); n = num(f[7], 0) if f[7] else 0
            if q > 9 or n > 99: raise ValueError
            w.append((4, q * 100 + n))
            if f[1]:
                if not re.fullmatch(r"\d{6}(\.\d*)?", f[1]): raise ValueError
                h = f[1]; w.append((5, ((int(h[:2]) * 60 + int(h[2:4])) * 60 + int(h[4:6])) * 10 + (int(h[7]) if len(h) > 7 else 0)))
            la = pos(f[2], 2) if f[2] else None; lo = pos(f[4], 3) if f[4] else None; hd = num(f[8], 2) if f[8] else None; ht = num(f[9], 1, True) if f[9] else None
            if f[3] not in ("", "N", "S") or f[5] not in ("", "E", "W"): raise ValueError
            big = any(x is not None and abs(x) > 8388607 for x in (hd, ht))
            if q:
                if la is None or lo is None or not f[3] or not f[5]: raise ValueError
                big |= la > 8388607 and la != 8388608 or lo > 8388607
                w += [(0, -la if f[3] == "S" else la), (1, -lo if f[5] == "W" else lo)]
                if ht is not None: w.append((3, ht))
                if hd is not None: w.append((7, hd))
        else:
            if f[2] not in ("", "A", "V"): raise ValueError
            sp = num(f[7], 3) if f[7] else None; da = num(f[9], 0) if f[9] else None; big = any(x is not None and x > 8388607 for x in (sp, da))
            if f[2] == "A": w += [(c, x) for c, x in ((2, sp), (6, da)) if x is not None]
        return (5, []) if big else (0, w)
    except ValueError: return 2, []
def word(c, v): return c << 28 | 6 << 24 | v & 0xFFFFFF
