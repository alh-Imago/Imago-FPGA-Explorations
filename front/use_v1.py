#!/usr/bin/env python3
"""use_v1.py [DESIGN] [--play] [--open] [--port 8138] [--serial /dev/ttyUSBx] [--no-browser]: the front end, page 2 and page 3: what the values mean, and the pages made for them.

    python3 front/use_v1.py                        every design in front/made; the card says itself which of them it holds
    python3 front/use_v1.py boiler_room            only this one
    python3 front/use_v1.py --play                 without the card: made-up values, and marked so everywhere
    python3 use_v1.py                              in the folder of a design: that design

    http://127.0.0.1:8138/                  page 3: every page, whether the card holds its design, whether its names are there
    http://127.0.0.1:8138/d/NAME            page 2 of the design NAME: range, unit, decimal places of every reading; the log
    http://127.0.0.1:8138/d/NAME/simple     a plain page of labelled boxes
    http://127.0.0.1:8138/pages/NAME/X.html a page of your own: it stands in the folder pages/ of the design
    GET /d/NAME/values    {"pressure": {"value": 49.3, "text": "49.3", "unit": "atm", "ok": true, "at": "12:34:05", ...}, ...}
    GET /d/NAME/names     every name with its label, unit, decimal places, range and where it comes from
    GET /values, /names   the same for the design that is on the card now

"value" is null when there is no fresh one; "why" says the reason and "last" what was last known. So an old value is never taken for a new one.
A page gets values only while the card holds the design that the page belongs to, also if another design has a value of the same name.
Only this PC can open it. --open lets others in the network read values, names and your pages, never change anything.
What you set stands in meaning.json beside design.json. The card sends raw numbers and the log keeps raw numbers, so a wrong range can be put right afterwards, also for what was logged.
"""
import fcntl, glob, json, math, os, re, secrets, select, signal, socket, subprocess, sys, threading, time, webbrowser
from datetime import datetime, timedelta
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + "/../bridges/builds/rw4/card"]
import pagecheck_v1 as C, pair_v1 as PAIR, units_v1 as U, watch_v2 as W
MADE = os.environ.get("IMAGO_MADE", H + "/made")
TOKEN = secrets.token_urlsafe(24); TIOCEXCL = 0x540C
# what the GPS block sends: name, channel, raw -> number, fixed meaning or None for a text
GPS = [("latitude", 0, dict(times=0.00001, unit="°")), ("longitude", 1, dict(times=0.00001, unit="°")), ("speed", 2, dict(times=0.001, unit="kn", show="km/h", places=1)), ("height", 3, dict(times=0.1, unit="m")), ("satellites", 4, dict()), ("time", 5, None), ("date", 6, None), ("hdop", 7, dict(times=0.01))]
def variables(D):
    """every value that comes out of the design: [dict(name, line, key (channel), from, signed, base, lo, hi, fixed, late)]"""
    o = []; used = {r["name"] for l in D["lines"] for r in l.get("readings", [])}
    for l in D["lines"]:
        if l["protocol"] == "modbus":
            late = max(2, 3.5 * l["every_ms"] * len(l["readings"]) / 1000)
            for q, r in enumerate(l["readings"]):
                one = r["registers"] == 1; lo, hi = ((-32768, 32767) if r["signed"] else (0, 65535)) if one else (-8388608, 8388607)
                src = "unit %d, %s register %d%s" % (r["address"], {3: "holding", 4: "input"}[r["function"]], r["register"], "" if one else " and %d" % (r["register"] + 1))
                o.append(dict(name=r["name"], line=l["name"], kind=2, key=r["channel"], src=src, signed=r["signed"] or not one, lo=lo, hi=hi, fixed=False, late=late, q=q, base=dict(times=float("1e-%d" % r["places"]) if r["places"] else 1, unit=U.unit(r["unit"]))))
        else:
            for n, c, b in GPS:
                name = "%s_%s" % (l["name"], n)
                while name in used: name += "_gps"
                used.add(name); o.append(dict(name=name, line=l["name"], kind=3, key=c, src="GPS, " + n, signed=True, lo=None, hi=None, fixed=True, late=5, q=None, base=b, what=n))
    for i, x in enumerate(x for x in D.get("watch", []) if x.get("words")):                # the block route: what passes further on in the card
        for q in x["words"]:
            b = q["base"]; txt = b is None
            o.append(dict(name=q["name"], line=x["name"], kind=("V", i), key=(q["group"], q["channel"]), src=q["comes_from"], signed=q["signed"], lo=None if q["fixed"] else q["lo"], hi=None if q["fixed"] else q["hi"], fixed=q["fixed"], late=q["late"], q=None, base=dict(b, **({"places": q["places"]} if q.get("places") is not None else {})) if b else None, what=q["what"]))
    return o
class Design:
    def __init__(s, path, play=False):
        s.path = path; s.key = os.path.basename(path); s.play = play; s.stamp = os.stat(path + "/design.json").st_mtime_ns; s.lock = threading.RLock(); s.D = json.load(open(path + "/design.json"))
        if "id" not in s.D: raise U.No("%s: this description was not made yet: python3 front/gen_lines_v2.py %s/design.json" % (path, path))
        s.V = variables(s.D); s.by = {v["name"]: v for v in s.V}; s.at = {(v["kind"], v["key"]): v for v in s.V}; s.val = {}; s.w = None; s.state = "looking for the card"; s.good = False; s.trouble = 0; s.notes = []; s.logged = {}; s.logbad = ""; s.wrong = []; s.seen = {}; s.seenat = 0; s.read(); s.readseen()
    # ---- what the user says of the values
    def read(s):
        s.M = dict(log=dict(on=True, every_s=10, always=False), position=False, readings={})
        try: m = json.load(open(s.path + "/meaning.json"))
        except FileNotFoundError: return
        except (OSError, ValueError) as e: s.notes.append("meaning.json could not be read (%s). It was left as it is, under the name meaning_unread.json." % e); os.replace(s.path + "/meaning.json", s.path + "/meaning_unread.json"); return
        old = m.get("readings", {}) if isinstance(m, dict) else {}
        try: s.M["log"] = s.logset(m.get("log", s.M["log"])); s.M["position"] = m.get("position") is True
        except (U.No, AttributeError): s.notes.append("meaning.json: what it says of the log is not understood; the log is kept every 10 s.")
        lost = {n: x for n, x in old.items() if n not in s.by}
        for v in s.V:
            x = old.get(v["name"])
            if x is None:                                                                  # the same register under another name: its meaning goes with it
                was = [n for n, y in lost.items() if y.get("from") == v["src"]]
                if len(was) != 1: continue
                x = lost.pop(was[0]); s.notes.append("%s is now called %s. Its meaning came along; pages of yours that ask for %s must be changed." % (was[0], v["name"], was[0]))
            elif x.get("from") != v["src"]: s.notes.append("%s now comes from %s (before: %s). Look whether its meaning still holds." % (v["name"], v["src"], x.get("from")))
            try: s.M["readings"][v["name"]] = s.clean(v, x.get("meaning"))[0]
            except U.No as e: s.notes.append("%s: its meaning does not hold any more (%s)." % (v["name"], e))
        if lost: s.notes.append("No longer in the design: %s. Pages of yours that ask for them show a question mark." % ", ".join(sorted(lost))); s.M["lost"] = lost
    # ---- the lowest and highest raw number of each reading, as a help to find its range
    def readseen(s):
        try: m = json.load(open(s.path + "/seen.json"))
        except (OSError, ValueError): return
        for v in s.V:
            x = m.get(v["name"]) if isinstance(m, dict) else None
            if isinstance(x, dict) and x.get("from") == v["src"] and all(type(x.get(k)) is int for k in ("lo", "hi", "n")) and v["lo"] is not None and v["lo"] <= x["lo"] <= x["hi"] <= v["hi"]: s.seen[v["name"]] = dict(x, since=str(x.get("since", ""))[:19])
    def see(s, v, raw):
        if v["fixed"] or s.play: return
        x = s.seen.get(v["name"])
        if x is None: x = s.seen[v["name"]] = {"from": v["src"], "lo": raw, "hi": raw, "n": 0, "since": datetime.now().strftime("%Y-%m-%d %H:%M")}
        x["n"] += 1; x["lo"] = min(x["lo"], raw); x["hi"] = max(x["hi"], raw); s.news = True
    def keepseen(s, now=False):
        if not getattr(s, "news", False) or not now and time.monotonic() - s.seenat < 20: return
        s.news = False; s.seenat = time.monotonic(); t = s.path + "/seen.json.new"
        try:
            with open(t, "w") as f: json.dump(s.seen, f, indent=1)
            os.replace(t, s.path + "/seen.json")
        except OSError as e: s.logbad = "what was seen can not be written: %s" % e
    def seenof(s, v):
        x = s.seen.get(v["name"]); return x and dict(lo=x["lo"], hi=x["hi"], n=x["n"], since=x["since"], maybe=U.guess(x["lo"], x["hi"], v["lo"], v["hi"]))
    def write(s):
        m = dict(s.M, readings=dict(s.M.get("lost", {}), **{n: {"from": s.by[n]["src"], "meaning": x} for n, x in s.M["readings"].items()})); m.pop("lost", 0); t = s.path + "/meaning.json.new"
        with open(t, "w", encoding="utf-8") as f: json.dump(m, f, indent=1, ensure_ascii=False); f.write("\n")
        os.replace(t, s.path + "/meaning.json")
    def logset(s, x):
        if not isinstance(x, dict) or not isinstance(x.get("on"), bool) or isinstance(x.get("every_s"), bool) or not isinstance(x.get("every_s"), int) or not 1 <= x["every_s"] <= 3600: raise U.No("log: every 1 to 3600 seconds")
        return dict(on=x["on"], every_s=x["every_s"], always=x.get("always") is True)
    def clean(s, v, m):
        if not isinstance(m, dict): raise U.No("a meaning is a list of named things")
        if v["fixed"]:                                                                     # a GPS says itself what its numbers are
            m = {k: x for k, x in m.items() if k in ("label", "show", "places")}
            if v["base"] is None: return dict(label=U.clean(dict(label=m.get("label", "")))[0]["label"]), []
            m = dict(v["base"], **m)
        return U.clean(m, v["lo"], v["hi"])
    def meaning(s, v): return s.M["readings"].get(v["name"]) or (v["base"] and U.clean(v["base"])[0]) or dict(label="")
    def hidden(s, v): return v.get("what") in ("latitude", "longitude") and not s.M["position"]
    def show(s, v, raw):
        """(value, text, outside)"""
        if v.get("what") == "time": t = "%02d:%02d:%02d" % (raw // 36000, raw // 600 % 60, raw // 10 % 60); return t, t, False
        if v.get("what") == "date": t = "20%02d-%02d-%02d" % (raw % 100, raw // 100 % 100, raw // 10000); return t, t, False
        if v.get("what") == "satellites": raw %= 100
        if v.get("what") == "joint": t = ("in place", "NOT WHERE IT SHOULD BE", "ITS PLACE IS NOT KNOWN")[raw] if 0 <= raw < 3 else str(raw); return t, t, raw > 0
        return U.shown(s.meaning(v), raw)
    # ---- what is asked for
    def values(s):
        o = {}; now = time.monotonic()
        with s.lock:
            for v in s.V:
                x = s.val.get(v["name"]); m = s.meaning(v); e = dict(value=None, text="--", unit=m.get("show", ""), ok=False, why="", at=None, age=None, raw=None, outside=False, played=s.play); o[v["name"]] = e
                if s.hidden(v): e["why"] = "the position is hidden until it is ticked on page 2"; continue
                if x is None: e["why"] = s.why(v) or ("nothing came yet" if s.good else s.state); continue
                raw, t, wall = x; val, txt, out = s.show(v, raw); e.update(at=time.strftime("%H:%M:%S", time.localtime(wall)), age=round(now - t, 1), raw=raw)
                if now - t > v["late"] or not s.good: e["last"] = dict(value=val, text=txt); e["raw"] = None; e["why"] = "%s; the last was %s %s at %s" % (s.why(v) or ("nothing new for %d s" % (now - t) if s.good else s.state), txt, e["unit"], e["at"]); continue
                e.update(value=val, text=txt, ok=True, outside=out, why="" if not out or v.get("what") == "joint" else "outside the range given for the sensor")
        return o
    def why(s, v):
        if s.w is None or v["q"] is None: return ""
        return s.w.J[next(i for i, l in enumerate(s.D["lines"]) if l["name"] == v["line"])].told.get(v["q"], "")
    def names(s):
        o = {}
        with s.lock:
            for v in s.V:
                m = s.meaning(v); e = o[v["name"]] = dict(label=m.get("label") or v["name"].replace("_", " "), unit=m.get("show", ""), places=None, least=None, most=None, way="in", line=v["line"], comes_from=v["src"])
                if v["base"] is not None: e["places"] = m["places"] if m.get("places") is not None else U.places_for(U.line_of(m)["shown"][0])
                if "raw" in m: a, b = (U.shown(m, r)[0] for r in m["raw"]); e.update(least=min(a, b), most=max(a, b))
        return o
    def status(s):
        with s.lock:
            L = []
            for l, j in zip(s.D["lines"], s.w.J) if s.w else (): n = j.n; L.append(dict(name=l["name"], good=n["good"], refused=n["refused"], none=n.get("none", 0)))
            return dict(state=s.state, good=s.good, play=s.play, lines=L, trouble=s.trouble, wrong=s.wrong[::-1], seen={v["name"]: s.seenof(v) for v in s.V if not v["fixed"]}, notes=s.notes, log=s.M["log"], logbad=s.logbad, position=s.M["position"], pages=s.pages())
    def table(s): return [dict(name=v["name"], line=v["line"], src=v["src"], fixed=v["fixed"], text=v["base"] is None, lo=v["lo"], hi=v["hi"], meaning=s.meaning(v), set=v["name"] in s.M["readings"]) for v in s.V]
    def check(s, name, m, tr=None):
        v = s.by.get(name)
        if not v: raise U.No("no reading is called %s" % name)
        try: c, say = s.clean(v, m)
        except U.No as e: return dict(ok=False, problem=str(e))
        if v["base"] is None: return dict(ok=True, meaning=c, say=[], units=[], examples=[])
        a = c["raw"] if "raw" in c else [0, 100 if not v["fixed"] else 1000]; tr = a[0] + (a[1] - a[0]) / 2 if tr is None else U.num(tr, "try"); k, o = U.line_of(c)["shown"]
        return dict(ok=True, meaning=c, say=say, units=U.like(c["unit"]), places=U.places_for(k), examples=[U.sentence(c, U.F(x) if not isinstance(x, float) else U.F(repr(x))) for x in a], tried=U.sentence(c, U.F(repr(tr)) if isinstance(tr, float) else tr), sum="shown = raw × %s" % U.nice(k) + (" %s %s" % ("-" if o < 0 else "+", U.nice(abs(o))) if o else ""))
    def save(s, name, m):
        with s.lock:
            r = s.check(name, m)
            if not r["ok"]: raise U.No(r["problem"])
            s.M["readings"][name] = r["meaning"]; s.write(); return dict(r, names=s.names())
    def unsee(s, name):
        with s.lock: s.seen.pop(name, None); s.news = True; s.keepseen(True); return s.status()
    def pages(s): return sorted(f for f in (os.listdir(s.path + "/pages") if os.path.isdir(s.path + "/pages") else ()) if f.endswith((".html", ".htm")))
    def made(s):
        """the file that is loaded, if it is built; make removes it when the inside changes"""
        try: t = open(s.path + "/load.sh").read(); m = re.search(r"^\[ -f (\S+) \]", t, re.M); return dict(file=m[1], there=os.path.exists(s.path + "/" + m[1]), stays="iceprog" in t)
        except (OSError, TypeError): return dict(file=None, there=False, stays=False) if not os.path.exists(s.path + "/use_v1.py") else None      # made before there was a load.sh: making it again puts that right
    def looks(s):
        """page 3: every page of this design, what it asks for, and how those values are now"""
        N = s.names(); V = s.values(); o = []
        for f in s.pages():
            try: r = C.look(s.path + "/pages", f, N)
            except OSError: continue
            r["silent"] = [dict(name=n, why=V[n]["why"]) for n in r["uses"] if not V[n]["ok"]] if s.good else []; r["outside"] = [n for n in r["uses"] if V[n]["outside"]]; o.append(r)
        b = s.made(); return dict(key=s.key, name=s.D["name"], what=s.D.get("what", ""), card=s.D.get("card", ""), id=s.D["id"], good=s.good, state=s.state, pages=o, built=bool(b and b["there"]), stays=bool(b and b["stays"]), loads=b is not None, values=len(s.V), notes=len(s.notes), folder=s.path + "/pages")
    def newpage(s):
        os.makedirs(s.path + "/pages", exist_ok=True); i = 1
        while True:
            n = "my_page%s.html" % ("_%d" % i if i > 1 else "")
            try:
                with open(s.path + "/pages/" + n, "x", encoding="utf-8") as f: f.write(simple(s, n)); return n
            except FileExistsError: i += 1
    # ---- the log: raw numbers, a file a day
    def keep(s):
        t = time.monotonic(); L = []
        with s.lock:
            if s.play or not s.M["log"]["on"]: return
            for n, e in s.values().items():
                v = s.by[n]
                if s.hidden(v) or v.get("what") in ("time", "date"): continue
                was = s.logged.get(n)
                if e["ok"] and (was is None or was[1] is None or t - was[0] >= s.M["log"]["every_s"]): L.append((n, e["raw"]))
                elif not e["ok"] and was and was[1] is not None: L.append((n, None))           # once, where the line went quiet: a gap in the log is then no riddle
                else: continue
                s.logged[n] = (t, L[-1][1])
            if not L: return
            now = datetime.now().astimezone(); p = "%s/log/%s.csv" % (s.path, now.strftime("%Y-%m-%d"))
            try:
                os.makedirs(s.path + "/log", exist_ok=True); new = not os.path.exists(p)
                with open(p, "a") as f: f.write(("time,name,raw\n" if new else "") + "".join("%s,%s,%s\n" % (now.isoformat(timespec="seconds"), n, "" if r is None else r) for n, r in L))
                s.logbad = ""
            except OSError as e: s.logbad = "the log can not be written: %s" % e
    def found(s, name, hours, least=None, most=None):
        """[(time, raw or None, value, text)], the oldest first"""
        v = s.by.get(name)
        if not v: raise U.No("no reading is called %s" % name)
        since = datetime.now().astimezone() - timedelta(hours=hours); o = []
        for p in sorted(glob.glob(s.path + "/log/????-??-??.csv")):
            if os.path.basename(p)[:10] < (since - timedelta(days=1)).strftime("%Y-%m-%d"): continue
            for l in open(p):
                q = l.rstrip("\n").split(",")
                if len(q) != 3 or q[1] != name: continue
                try: t = datetime.fromisoformat(q[0]); raw = int(q[2]) if q[2] else None
                except ValueError: continue                                                # a line cut short when the power went
                if t < since: continue
                x = (None, "no reading") if raw is None else s.show(v, raw)[:2]
                if (least is not None or most is not None) and (raw is None or not isinstance(x[0], float) or least is not None and x[0] < least or most is not None and x[0] > most): continue
                o.append((q[0], raw) + x)
        return o
    # ---- the card
    def word(s, x, watch=None):
        v = s.at.get((x >> 25 & 7, x >> 28) if watch is None else (("V", watch), (x >> 24 & 15, x >> 28)))
        if v: r = W.signed(x); r += 65536 if r < 0 and not v["signed"] else 0; s.val[v["name"]] = (r, time.monotonic(), time.time()); s.see(v, r)
    def made_up(s):
        t = time.monotonic()
        for i, v in enumerate(s.V):
            m = s.meaning(v); a, b = m["raw"] if "raw" in m else {"latitude": (5295000, 5295400), "longitude": (-115000, -114600), "speed": (0, 30000), "height": (600, 900), "satellites": (108, 112), "hdop": (80, 120), "joint": (0, 0)}.get(v.get("what"), (0, 1000)); x = time.gmtime()
            r = (x.tm_hour * 3600 + x.tm_min * 60 + x.tm_sec) * 10 if v.get("what") == "time" else (x.tm_mday * 100 + x.tm_mon) * 100 + x.tm_year % 100 if v.get("what") == "date" else round(a + (b - a) * (0.5 + 0.45 * math.sin(t / (7 + 3 * i) + i)))
            s.val[v["name"]] = (r, t, time.time())
    def set(s, t, good=False): s.state, s.good = t, good
    def line(s, x):
        s.w.line(x)
        if re.fullmatch(r"W[0-9A-F]{8}", x): s.word(int(x[1:], 16))
        elif re.fullmatch(r"V[0-9A-F]{9}", x): s.word(int(x[2:], 16), int(x[1], 16))
    def tidy(s):
        L = list(s.w.odd); s.w.odd.clear()
        for l, j in zip(s.D["lines"], s.w.J): L += ["%s: %s" % (l["name"], t) for t in j.bad]; j.bad.clear(); del j.d[:-100]
        s.trouble += len(L); s.wrong = (s.wrong + [dict(at=time.strftime("%H:%M:%S"), text=t) for t in L])[-20:]
    def begin(s): s.w = W.Watch(s.D); s.trouble = 0; s.wrong = []                            # counts and troubles are of the same time
class Port(W.Port):
    """the card's serial port, which notices when the card behind it has gone"""
    dead = 0
    def lines(s, ready):
        try: b = os.read(s.fd, 4096)
        except BlockingIOError: b = b""; ready = False
        s.dead = s.dead + 1 if ready and not b else 0                                   # said to have something, and has nothing: the line is cut, also if a new one has the same name by now
        if s.dead > 2: raise OSError("unplugged")
        s.buf += b; *L, s.buf = s.buf.split(b"\n"); return [x.decode("ascii", "replace") for x in L]
def one_each(L, usb=lambda d: os.path.realpath("/sys/class/tty/%s/device" % os.path.basename(d))):
    """the last port of each card: one card shows two, and its first is the one that loads it, where nothing is ever to be heard"""
    o = {}
    for d in L: o[re.sub(r":\d+\.\d+(/.*)?$", "", usb(d))] = d                        # .../1-2:1.1/ttyUSB2 and .../1-2:1.0/ttyUSB1 are both card 1-2
    return list(o.values())[::-1]
class Station:
    """all designs, and the one card: it says which design it holds, and only that one gets its words"""
    def __init__(s, paths=None, play=False, serial=None): s.paths = paths; s.play = play; s.serial = serial; s.lock = threading.RLock(); s.all = {}; s.unread = {}; s.heard = None; s.dev = None; s.state = "looking for the card"; s.job = dict(n=0, key=None, running=False, ok=False, out=[]); s.hold = threading.Event(); s.free = threading.Event(); s.turn = 0; s.outer = None; s.why = ""; s.asked = 0; s.scan()
    def scan(s):
        """what is in the folder now: designs come, go and change while this runs"""
        L = s.paths or sorted(os.path.dirname(p) for p in glob.glob(MADE + "/*/design.json"))
        with s.lock:
            s.unread = {}; now = {}
            for p in L:
                k = os.path.basename(p); d = s.all.get(k)
                try:
                    if d is None or d.stamp != os.stat(p + "/design.json").st_mtime_ns: d = Design(p, s.play); s.join(d)
                    now[k] = d
                except (U.No, OSError, ValueError, KeyError, TypeError, AttributeError) as e: s.unread[k] = str(e) or type(e).__name__
            s.all = now
    def join(s, d):
        d.w = None; d.val = {}
        if s.play: d.made_up(); d.set("made-up values, no card", True)
        elif s.heard == d.D["id"]: d.begin(); d.set("hears the card on %s" % s.dev, True)
        else: d.set(s.other() if s.heard else s.state)
    def on(s): return [d for d in s.all.values() if d.good]
    def other(s):
        n = [d.key for d in s.all.values() if d.D["id"] == s.heard]; return "the card holds another design: %s" % (", ".join(n) if n else "one that is not known here (%s)" % s.heard)
    def say(s, t, lost=True):
        """no design has the card now"""
        s.state = t
        if lost: s.heard = None
        for d in s.all.values(): d.set(t)
    def hear(s, h):
        if h == s.heard: return
        s.heard = h
        if not any(d.D["id"] == h for d in s.all.values()): s.scan()                     # made since this was started?
        for d in s.all.values():
            if d.D["id"] == h: d.begin(); d.set("hears the card on %s" % s.dev, True)
            else: d.set(s.other())
        s.state = "hears the card on %s" % s.dev if s.on() else s.other()
    def where(s):
        """ports and speeds to listen at"""
        P = W.ports(); o = []
        for d in s.all.values():
            for dev in [s.serial] if s.serial else one_each([x for x, t, k in W.mine(d.D, P) if k == "card"]): o.append((dev, d.D["report_baud"]))
        return list(dict.fromkeys(o))
    def keep(s):
        t = time.monotonic()
        if t - getattr(s, "kept", 0) > 0.25: s.kept = t; [(d.keep(), d.keepseen()) for d in list(s.all.values())]
    def watched(s):
        """somebody wants values now: a page is open and asks, or a log is to be kept also without one"""
        return time.monotonic() - s.asked < 5 or any(d.M["log"]["on"] and d.M["log"]["always"] for d in s.all.values())
    def held(s):
        """why the port must stay free now, or None"""
        if s.hold.is_set(): return s.why
        if s.outer and time.monotonic() < s.outer[0]: return s.outer[1]
        s.outer = None
    def pair(s, q):
        """page 1 asks: to let go of the port for a while, to have it back, to play or to listen, to know a design"""
        with s.lock:
            if "hold" in q:
                if s.job["running"]: raise U.No("%s is being loaded from page 3" % s.job["key"])
                if not q["hold"]: s.outer = None; s.heard = None; return {}
                s.free.clear(); s.outer = (time.monotonic() + 300, str(q["hold"]))
            if isinstance(q.get("design"), str) and s.paths and q["design"] not in s.all: s.paths = None
            if "serial" in q: s.serial = q["serial"] if isinstance(q["serial"], str) and re.fullmatch(r"/dev/[\w./-]+", q["serial"]) and ".." not in q["serial"] else None; s.turn = 0
            if "play" in q and (q["play"] is True) != s.play:
                s.play = q["play"] is True; s.heard = None; s.state = "looking for the card"
                for d in s.all.values(): d.play = s.play; d.logged = {}; s.join(d)
            s.scan()
        if q.get("hold") and not s.free.wait(8): raise U.No("page 3 did not let go of the card's port")
        return dict(play=s.play)
    def load(s, key, stays):
        with s.lock:
            d = s.all.get(key); b = d and d.made()
            if not d: raise U.No("no design is called %s" % key)
            if s.play: raise U.No("this runs on made-up values, without the card: start it without --play to load")
            if not b: raise U.No("how this card is loaded is not known here: use the maker's tool")
            if not b["there"]: raise U.No("%s is not built: build it on page 1 first" % key)
            if b["stays"] and stays is not True: raise U.No("this card keeps what is loaded, and what is in it now is lost: say yes to that first")
            if s.job["running"]: raise U.No("%s is still being loaded" % s.job["key"])
            if s.held(): raise U.No("not now: " + s.held())
            s.why = "%s is being loaded" % key; s.job = dict(n=s.job["n"] + 1, key=key, running=True, ok=False, out=[])
        threading.Thread(target=s.loading, args=(d, s.job), daemon=True).start()
    def loading(s, d, j):
        s.free.clear(); s.hold.set(); s.free.wait(8)                                        # the port is let go first
        try:
            p = subprocess.Popen(["bash", "load.sh"], cwd=d.path, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True); t = threading.Timer(180, lambda: os.killpg(p.pid, signal.SIGKILL)); t.start()
            for l in p.stdout: j["out"] = (j["out"] + [re.sub(r"\x1b\[[0-9;]*m", "", l.decode("utf-8", "replace")).rstrip().split("\r")[-1]])[-40:]
            j["ok"] = p.wait() == 0; t.cancel()
        except OSError as e: j["out"] = [str(e)]
        finally: j["running"] = False; j["end"] = time.monotonic(); s.hold.clear()
    def run(s):
        P = None; w0 = at = 0; quiet = False
        def close():
            nonlocal P
            if P:
                try: os.close(P.fd)
                except OSError: pass
            P = None
        while True:
            try:
                if s.play:
                    close(); s.free.set() if s.held() else None
                    with s.lock: s.play and ([d.made_up() for d in s.all.values()], setattr(s, "state", "made-up values, no card"))
                    time.sleep(0.5); continue
                why = s.held()
                if why:
                    close()
                    with s.lock: s.say(why)
                    s.keep(); s.free.set(); time.sleep(0.2); continue
                if not s.watched():
                    close()
                    with s.lock: s.say("not listening: no page is open"); s.turn = 0
                    s.keep(); time.sleep(0.2); quiet = False; continue
                if P is None:
                    with s.lock: L = s.where()
                    if not L:
                        with s.lock: s.dev = None; s.scan(); s.say("the card was not found. Is it plugged in?" if s.all else "no design is made yet")
                        s.keep(); time.sleep(1.5); continue
                    s.dev, baud = L[s.turn % len(L)]; P = Port(s.dev, baud); w0 = at = time.monotonic()
                    try: fcntl.ioctl(P.fd, TIOCEXCL)                                           # two programs on one port would each get half
                    except OSError: pass
                    if not quiet:
                        with s.lock: s.say("listening on %s" % s.dev)
                L = P.lines(bool(select.select([P.fd], [], [], 0.3)[0]))
                if not os.path.exists(s.dev): raise OSError("unplugged")
                with s.lock:
                    for x in L:
                        x = x.strip()
                        if re.fullmatch(r"S[0-9A-F]{16}", x): s.hear(x[9:]); at = time.monotonic(); quiet = False
                        for d in s.on(): d.line(x)
                    for d in s.on(): d.tidy()
                    if time.monotonic() - at > 5:
                        quiet = True; s.say("the card is there (%s), but it is empty or holds something else: load a design" % s.dev)
                        if time.monotonic() - w0 > 8: s.turn += 1; close()                       # open it again; another port or speed may be the right one
                s.keep()
            except OSError as e:
                with s.lock: s.say("another program has the card's port %s open, or it may not be used (%s)" % (s.dev or "", e.strerror) if e.errno in (16, 13) else "the card was unplugged")
                close(); s.keep(); time.sleep(1.5)
            except Exception as e:                                                          # also termios.error, which is no OSError: a port that goes while it is opened. This loop must never end
                print("use_v1.py: the card's port: %s: %s" % (type(e).__name__, e), file=sys.stderr, flush=True)
                with s.lock: s.say("the card's port %s could not be used (%s); trying again" % (s.dev or "", e))
                close(); time.sleep(1.5)
    def list(s):
        s.scan()
        with s.lock: return dict(state=s.state, good=bool(s.on()), play=s.play, heard=s.heard, page1=os.path.exists(H + "/page_v1.py"), designs=sorted([d.looks() for d in s.all.values()], key=lambda x: (not x["good"] or s.play, x["key"])), unread=s.unread, job=dict(s.job, old=not s.job["running"] and time.monotonic() - s.job.get("end", 0) > 60))
def esc(t): return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
def simple(s, own=None):
    """the plain page; own: as a file of the user's, with a word on how to change it"""
    N = s.names(); how = "<!-- This page is yours: change it as you like. It stands in %s/pages/%s and is never overwritten. Page 3 says whether all its names are there.\n     A box with data-imago=\"NAME\" shows that value. NAME.unit and NAME.label give its unit and its label, as set on page 2.\n     All names are at /d/%s/names. What else imago.js can do is said at its top: /imago.js -->\n" % (esc(s.key), own, esc(quote(s.key))) if own else ""
    b = "\n".join(' <div class="box"><div class="label" data-imago="%s.label">%s</div><span class="value" data-imago="%s">--</span> <span data-imago="%s.unit">%s</span></div>' % (n, esc(x["label"]), n, n, esc(x["unit"])) for n, x in N.items() if not s.hidden(s.by[n]))
    return """<!DOCTYPE html>
%s<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title>
<script src="/imago.js"></script>
<style>
 :root { color-scheme: light dark; --line: #b9c2bd; --old: #6b746f; --out: #a32a1c }
 @media (prefers-color-scheme: dark) { :root { --line: #46524c; --old: #97a29d; --out: #ff9c8c } }
 body { font: 16px/1.4 system-ui, sans-serif; margin: 1.5rem }
 h1 { font-size: 1.3rem }
 .boxes { display: grid; grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr)); gap: 1rem }
 .box { border: 1px solid var(--line); border-radius: 6px; padding: .8rem 1rem }
 .value { font-size: 1.6rem; font-variant-numeric: tabular-nums; white-space: nowrap }
 [data-state=old], [data-state=none], [data-state=gone] { color: var(--old) }     /* no fresh value */
 .value[data-state=outside] { color: var(--out) }                                    /* outside the sensor's range */
</style></head><body>
<h1>%s</h1>
<div class="boxes">
%s
</div>
</body></html>
""" % (how, esc(s.D["name"]), esc(s.D.get("what") or s.D["name"]), b)
KIND = {".html": "text/html", ".htm": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".txt": "text/plain", ".csv": "text/csv", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".ico": "image/x-icon", ".woff2": "font/woff2"}
class Server(ThreadingHTTPServer):
    def handle_error(s, *a):
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)): super().handle_error(*a)     # a page that was left before its answer came is no fault
class Page(BaseHTTPRequestHandler):
    server_version = "imago"; protocol_version = "HTTP/1.1"; timeout = 30
    def log_message(s, *a): pass
    def send(s, code, body, kind="application/json", **more):
        b = body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode(); s.send_response(code); h = {"Content-Type": kind + ("; charset=utf-8" if not kind.startswith(("image/", "font/")) or "svg" in kind else ""), "Content-Length": str(len(b)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}
        for k, v in dict(h, **{k.replace("_", "-"): v for k, v in more.items()}).items(): s.send_header(k, v)
        s.end_headers(); s.wfile.write(b)
    def mine(s):
        """this PC's own page"""
        me = ["%s:%d" % (h, s.server.server_port) for h in ("127.0.0.1", "localhost")]; o = s.headers.get("Origin"); return s.client_address[0] == "127.0.0.1" and s.headers.get("Host") in me and (o is None or o in ["http://" + m for m in me])
    def answer(s, f, kind="application/json", **more):
        try: r = f()
        except U.No as e: return s.send(409, dict(error=str(e)))
        except (BrokenPipeError, ConnectionResetError): raise
        except Exception as e:
            print("use_v1.py: %s: %s: %s" % (s.path, type(e).__name__, e), file=sys.stderr, flush=True); return s.send(500, dict(error="something went wrong in the program: %s: %s" % (type(e).__name__, e)))
        s.send(200, r, kind, **more)
    def file(s, d, p):
        """a file of the folder pages/ of a design, and nothing outside it"""
        root = os.path.realpath(d.path + "/pages"); f = os.path.realpath(root + "/" + p); k = KIND.get(os.path.splitext(f)[1].lower())
        if not f.startswith(root + os.sep) or not k or not os.path.isfile(f): return s.send(404, dict(error="not there: %s" % p))
        s.answer(lambda: open(f, "rb").read(), k)
    def html(s, f): s.answer(lambda: open(H + "/" + f, encoding="utf-8").read().replace("%TOKEN%", TOKEN), "text/html", Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'", X_Frame_Options="DENY")
    def part(s, p):
        """(design or None, the rest of the path) of /d/NAME/..."""
        m = re.fullmatch(r"/d/([^/]+)(/.*)?", p)
        if not m: return None, p
        with A.lock: d = A.all.get(m[1])
        return d, (m[2] or "/") if d else None
    def values(s, d): s.answer(d.values if d else dict, X_Imago_Good=str(int(bool(d and d.good))), X_Imago_State=quote(d.state if d else A.state))
    def do_GET(s):
        u = urlsplit(s.path); p = unquote(u.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; own = s.mine()
        if not own and not s.server.open: return s.send(403, dict(error="only this PC's own page may ask"))
        d, r = s.part(p)
        if r is None: return s.send(404, dict(error="no such design"))
        if r == "/values" or p == "/api/list" or r == "/api/live": A.asked = time.monotonic()
        if r in ("/values", "/names"):
            if not d:
                with A.lock: d = next(iter(A.on()), None) if not A.play or len(A.all) == 1 else None
            return s.values(d) if r == "/values" else s.answer(d.names if d else dict)
        if p == "/imago.js": return s.answer(lambda: open(H + "/imago_v1.js", encoding="utf-8").read(), "text/javascript")
        if d and (r == "/simple" or r == "/" and not own): return s.answer(lambda: simple(d), "text/html")
        if p in ("/pages", "/pages/") or p == "/" and not own: return s.answer(plain, "text/html")
        m = re.fullmatch(r"/pages/([^/]+)/(.+)", p)
        if m:
            with A.lock: x = A.all.get(m[1])
            return s.file(x, m[2]) if x else s.send(404, dict(error="no such design"))
        if not own: return s.send(403, dict(error="only the PC that runs this may do that"))
        if p == "/": return s.html("list_v1.html")
        if d and r == "/": return s.html("use_v1.html")
        if d and r == "/log.csv": return s.answer(lambda: s.csv(d, q), "text/csv", Content_Disposition='attachment; filename="%s.csv"' % re.sub(r"\W", "", q.get("name", "log")))
        if s.headers.get("X-Imago") != TOKEN: return s.send(403, dict(error="this page is from an earlier start of the program: load it again"))
        if p == "/api/list": return s.answer(A.list)
        f = {"/api/start": lambda: dict(key=d.key, name=d.D["name"], what=d.D.get("what", ""), card=d.D.get("card", ""), path=os.path.relpath(d.path) if d.path.startswith(os.getcwd() + os.sep) else d.path, table=d.table(), names=d.names(), units=[x for k in U.KINDS.values() for x in k], status=d.status(), open=s.server.open, reminder=U.reminder()),
             "/api/live": lambda: dict(values=d.values(), status=d.status()), "/api/log": lambda: s.rows(d, q)}.get(r) if d else None
        s.answer(f) if f else s.send(404, dict(error="not there"))
    def ask(s, D, q):
        def n(k, d):
            if not q.get(k): return d
            try: x = float(q[k]); assert x == x and abs(x) < 1e15; return x
            except (ValueError, AssertionError): raise U.No("%s: a number is wanted" % k)
        return D.found(q.get("name", ""), min(max(n("hours", 24), 0), 24 * 3660), n("least", None), n("most", None))
    def rows(s, d, q): r = s.ask(d, q); return dict(count=len(r), rows=[dict(at=t, raw=a, text=x) for t, a, v, x in r[-300:]][::-1])
    def csv(s, d, q): r = s.ask(d, q); m = d.names()[q["name"]]; return "time,%s%s,raw\n" % (q["name"], " (%s)" % m["unit"] if m["unit"] else "") + "".join("%s,%s,%s\n" % (t, "" if a is None else x, "" if a is None else a) for t, a, v, x in r)
    def do_POST(s):
        try: n = int(s.headers.get("Content-Length", ""))
        except ValueError: n = -1
        p = urlsplit(s.path).path
        if p == "/set" and s.mine() and 0 <= n <= 100000: s.rfile.read(n); return s.send(409, dict(error="nothing goes out of this design, so nothing can be set"))
        if p == "/api/pair" and s.client_address[0] == "127.0.0.1" and 0 <= n <= 10000 and secrets.compare_digest(s.headers.get("X-Pair", "").encode("utf-8", "replace"), SECRET.encode()):
            try: q = json.loads(s.rfile.read(n)); assert isinstance(q, dict)
            except (ValueError, AssertionError): return s.send(400, dict(error="not understood"))
            return s.answer(lambda: A.pair(q))
        if not s.mine() or not 0 <= n <= 100000 or s.headers.get("X-Imago") != TOKEN: s.close_connection = True; return s.send(403, dict(error="this page is from an earlier start of the program: load it again"))
        try: q = json.loads(s.rfile.read(n)); assert isinstance(q, dict)
        except (ValueError, AssertionError): return s.send(400, dict(error="not understood"))
        def page1():
            try: return dict(url=PAIR.need("page"))
            except PAIR.Busy as e: raise U.No("page 1 could not be opened: %s" % e)
        d, r = s.part(p)
        if p == "/api/page1": return s.answer(page1)
        if p == "/api/play": return s.answer(lambda: A.pair(dict(play=q.get("play") is True)))
        if p == "/api/load": return s.answer(lambda: A.load(q.get("design"), q.get("stays")) or dict(ok=True))
        if not d: return s.send(404, dict(error="not there"))
        D = d; p = r
        def sets():
            with D.lock:
                if "log" in q: D.M["log"] = D.logset(q["log"])
                if "position" in q: D.M["position"] = q["position"] is True
                D.write(); return D.status()
        f = {"/api/check": lambda: D.check(q.get("name"), q.get("meaning"), q.get("try")), "/api/save": lambda: D.save(q.get("name"), q.get("meaning")), "/api/set": sets, "/api/unsee": lambda: d.unsee(q.get("name")), "/api/page": lambda: dict(page=D.newpage(), pages=D.pages())}.get(p)
        s.answer(f) if f else s.send(404, dict(error="not there"))
def plain():
    """the list of pages for a phone or another PC: to open, nothing else"""
    A.scan()
    with A.lock: L = [(d, d.pages()) for d in sorted(A.all.values(), key=lambda d: not d.good)]; t = A.state
    b = "".join("<h2>%s</h2><p>%s</p><ul>%s<li><a href='/d/%s/simple'>plain page</a></ul>" % (esc(d.key), esc(d.state[0].upper() + d.state[1:]), "".join("<li><a href='/pages/%s/%s'>%s</a>" % (quote(d.key), quote(f), esc(f)) for f in P), quote(d.key)) for d, P in L)
    return "<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Pages</title><style>:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;margin:1.25rem}h1{font-size:1.3rem}h2{font-size:1.1rem;margin-bottom:0}p{margin:0}li{padding:.25rem 0}</style><h1>Pages</h1>%s" % (b or "<p>%s</p>" % esc(t))
def main(a):
    global A, SECRET
    opt = {}; flag = {k: k in a for k in ("--play", "--open", "--no-browser")}; a = [x for x in a if x not in flag]
    for k in ("--port", "--serial"):
        if k in a and a.index(k) + 1 < len(a): i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) > 1 or any(x.startswith("-") for x in a): print(__doc__); return 2
    path = a[0] if a else H if os.path.exists(H + "/design.json") else None; only = None
    if path:
        path = next((os.path.abspath(p) for p in (path, MADE + "/" + path) if os.path.exists(p + "/design.json")), None)
        if not path: print("no design there. Made so far: %s" % (", ".join(sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(MADE + "/*/design.json"))) or "none; begin with python3 front/page_v1.py")); return 1
        only = [path]
    A = Station(only, flag["--play"], opt.get("--serial"))
    if only and not A.all: print("%s can not be used: %s" % (path, *A.unread.values())); return 1
    port = int(opt.get("--port", 8138))
    try: S = Server(("0.0.0.0" if flag["--open"] else "127.0.0.1", port), Page)
    except OSError: print("port %d is taken: is this page open already? Look at http://127.0.0.1:%d, or take another: --port %d" % (port, port, port + 1)); return 1
    S.daemon_threads = True; S.open = flag["--open"]; u = "http://127.0.0.1:%d" % S.server_port; SECRET = PAIR.leave("use", S.server_port); print("your pages are at  %s   (Ctrl-C ends it)" % u, flush=True)
    if S.open:
        try: k = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); k.connect(("192.0.2.1", 9)); me = k.getsockname()[0]; k.close()
        except OSError: me = "the address of this PC"
        print("open to your network, for reading only:  http://%s:%d" % (me, S.server_port), flush=True)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt())); threading.Thread(target=A.run, daemon=True).start()
    if not flag["--no-browser"]: threading.Timer(0.4, webbrowser.open, [u]).start()
    try: S.serve_forever()
    except KeyboardInterrupt: print()
    for d in A.all.values(): d.keepseen(True)
    PAIR.gone("use", SECRET); PAIR.end(); return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
