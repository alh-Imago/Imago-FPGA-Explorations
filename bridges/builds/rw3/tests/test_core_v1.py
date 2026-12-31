#!/usr/bin/env python3
"""test_core_v1.py [FOLDER | fault]: wf_gps_rx_v1 alone against gps_nmea_v1.py: made-up sentences, damaged ones, and (FOLDER = the unpacked recordings of github ChrisvdHoorn/NMEA_message_GPS_data, MIT) real ones. With "fault": the padding of missing decimals is taken out of a copy, which must be noticed."""
import glob, os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, ".."); sys.path.insert(0, B + "/card"); from gps_nmea_v1 import *
D = tempfile.mkdtemp(prefix="rw3c_"); R = random.Random(3); bad = 0
V = open(B + "/rtl/wf_gps_rx_v1.v").read()
if sys.argv[1:] == ["fault"]: a = "D - nd[2:0] : 3'd0"; assert V.count(a) == 1; V = V.replace(a, "3'd0 : 3'd0")
open(D + "/wf_gps_rx_v1.v", "w").write(V)
r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "wf_gps_rx_v1", "-Mdir", D + "/o", D + "/wf_gps_rx_v1.v", H + "/core_main_v1.cpp"], capture_output=True, text=True)
if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
def s(body): return "$%s*%02X" % (body, total(body))
def ck(name, L):
    global bad; open(D + "/in", "wb").write("".join(x + "\r\n" for x in L).encode("latin1")); out = subprocess.run([D + "/o/Vwf_gps_rx_v1", D + "/in"], capture_output=True, text=True).stdout.split("\n"); got = {}
    ends = []; n = 0
    for x in L: n += len(x) + 2; ends.append(n)
    i = 0
    for o in out:
        if not o: continue
        p = o.split(); k = int(p[0])
        while k > ends[i]: i += 1
        got.setdefault(i, []).append(p[1:])
    wrong = 0; words = 0; whys = {}
    for i, x in enumerate(L):
        y, w = judge(x); want = [["X", str(y)]] if y else [["G"]] + [["W", "%08X" % word(c, v)] for c, v in w]; g = got.get(i, []); g = sorted(g, key=lambda q: q[0] == "W"); words += len(w); whys[y] = whys.get(y, 0) + 1
        if g != want:
            wrong += 1
            if wrong < 4: print("   ", x, "\n      wanted", want, "\n      got   ", g)
    bad += wrong; print("%-52s %6d sentences, %6d words, %s: %s" % (name, len(L), words, ", ".join("%s %d" % ("good" if k == 0 else "refused %d" % k, n) for k, n in sorted(whys.items())), "right" if not wrong else "%d WRONG" % wrong), flush=True)
def dm(w, top): return "%0*d%02d.%0*d" % (w, R.randrange(top), R.randrange(60), k := R.choice((3, 4, 5, 5, 5, 7)), R.randrange(10 ** k))
def gga(top=83): q = R.choice((0, 1, 1, 1, 2, 6)); e = q == 0 and R.random() < .7; return "%sGGA,%s,%s,%s,%s,%s,%d,%02d,%s,%s,M,%s,M,," % (R.choice(("GP", "GN", "GL")), "" if e and R.random() < .5 else "%02d%02d%02d.%s" % (R.randrange(24), R.randrange(60), R.randrange(60), R.choice(("00", "20", "5", "999"))), *(("",) * 4 if e else (dm(2, 90 if top > 83 else 84), R.choice("NS"), dm(3, top), R.choice("EW"))), q, R.randrange(25), "99.99" if e else "%.*f" % (R.choice((1, 2)), R.random() * 20), "" if e else "%.1f" % (R.random() * 3000 - 400), "" if e else "47.6")
def rmc(): a = R.random() < .8; return "GPRMC,%s,%s,%s,%s,%s,%s,%s,%s,%s,,,%s" % ("101010.00", "A" if a else "V", *((dm(2, 90), "N", dm(3, 180), "W", "%.3f" % (R.random() * 700), "%.2f" % (R.random() * 360)) if a else ("",) * 6), "%02d%02d%02d" % (R.randrange(1, 32), R.randrange(1, 13), R.randrange(100)) if a or R.random() < .5 else "", "A" if a else "N")
OT = ["GPGSA,A,3,24,07,17,11,28,08,20,04,,,,,2.0,1.1,1.7", "GPGSV,3,2,12,17,41,328,45,07,32,315,45,04,31,250,40,11,25,046,41", "GPVTG,,T,,M,0.012,N,0.022,K,A", "GPTXT,01,01,02,u-blox ag - www.u-blox.com", "PUBX,00,081350.00,4717.113210,N,00833.915187,E", "GPGLL,5257.00000,N,00109.00000,W,101010.00,A,A"]
ck("made up", [s(R.choice((gga, gga, rmc, lambda: R.choice(OT)))()) for _ in range(20000)])
ck("made up, all longitudes", [s(gga(180)) for _ in range(4000)])
E = ["GPGGA,000000.00,0000.00000,N,00000.00000,E,1,00,0.0,0.0,M,,M,,", "GPGGA,235959.99,8959.99999,S,00000.00000,W,1,12,1.0,-0.1,M,,M,,", "GPGGA,120000.00,8353.16399,N,08353.16499,E,1,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,5160.00000,N,00000.00000,E,1,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,5159.99970,N,00000.00030,W,1,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,5159.99969,N,00000.00029,W,1,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,5100.0,X,00000.0,E,1,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,,,,,1,12,1.0,1.0,M,,M,,",
     "GPGGA,120000.00,5100.0,N,00000.0,E,,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,510.0,N,00000.0,E,1,12,1.0,1.0,M,,M,,", "GPGGA,120000.00,5100.0,N,00000.0,E,1", "GPGGA", "GPRMC,1,A,,,,,12-3,,010100", "GPRMC,120000,A,,,,,8388.607,,311226", "GPRMC,120000,A,,,,,8388.608,,311226", "GPGGA,120000.00,5100.0,N,00000.0,E,1,12,1.0,1.2.3,M,,M,,", "GPGGA,120000,5100,N,00000,E,1,12,1,1,M,,M,,", "GPGGA,120000.00,5100.0,N,00000.0,E,1,12,1.0,838860.8,M,,M,,", "", ",", "GPGGA,120000.00,5100.0,N,00000.0,E,1,12,99999999999,1.0,M,,M,,", "GPGGA,120000.00,9000.00000,N,00000.0,E,1,12,1.0,1.0,M,,M,,"]
ck("edge cases", [s(x) for x in E])
def hurt(x): i = R.randrange(1, len(x)); c = chr(ord(x[i]) ^ (1 << R.randrange(7))); return x[:i] + c + x[i + 1:]
L = [hurt(s(gga() if R.random() < .5 else rmc())) for _ in range(12000)]; ck("one bit turned over (kept: no $ * or control sign)", [x for x in L if x.count("$") == 1 and x.count("*") == 1 and x[-3] == "*" and all(" " <= c <= "~" for c in x)])
if len(sys.argv) > 1 and sys.argv[1] != "fault":
    for f in sorted(glob.glob(sys.argv[1] + "/**/*GP*.txt", recursive=True) + glob.glob(sys.argv[1] + "/**/*GN*.txt", recursive=True)):
        L = [x.strip() for x in open(f, encoding="latin1")]; L = [x if x.startswith("$") else "$" + x for x in L if "*" in x]; L = [x[:x.index("*") + 3] for x in L]
        if L: ck("recorded: " + "/".join(f.split("/")[-2:])[-41:], L)
print("GPS READER %s" % ("FAIL" if bad else "PASS")); sys.exit(bad != 0)
