#!/usr/bin/env python3
"""use_v1.py [DESIGN] [--play] [--open] [--port 8138] [--serial /dev/ttyUSBx] [--no-browser]: the front end, page 2: what the values mean, and the way to them for pages of your own.

    python3 front/use_v1.py boiler_room            the design in front/made/boiler_room, from the card
    python3 front/use_v1.py boiler_room --play     without the card: made-up values, and marked so everywhere
    python3 use_v1.py                              in the folder of a design: that design

    http://127.0.0.1:8138/            page 2: range, unit, decimal places of every reading; the log
    http://127.0.0.1:8138/simple      a plain page of labelled boxes
    http://127.0.0.1:8138/pages/      your own pages: the folder pages/ of the design
    GET /values    {"pressure": {"value": 49.3, "text": "49.3", "unit": "atm", "ok": true, "at": "12:34:05", ...}, ...}
    GET /names     every name with its label, unit, decimal places, range and where it comes from

"value" is null when there is no fresh one; "why" says the reason and "last" what was last known. So an old value is never taken for a new one.
Only this PC can open it. --open lets others in the network read values, names and your pages, never change anything.
What you set stands in meaning.json beside design.json. The card sends raw numbers and the log keeps raw numbers, so a wrong range can be put right afterwards, also for what was logged.
"""
import fcntl, glob, json, math, os, re, secrets, select, signal, socket, sys, threading, time, webbrowser
from datetime import datetime, timedelta
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + "/../bridges/builds/rw4/card"]
import units_v1 as U, watch_v2 as W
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
    return o
class Design:
    def __init__(s, path, play=False, serial=None):
        s.path = path; s.play = play; s.serial = serial; s.lock = threading.RLock(); s.D = json.load(open(path + "/design.json"))
        if "id" not in s.D: raise U.No("%s: this description was not made yet: python3 front/gen_lines_v2.py %s/design.json" % (path, path))
        s.V = variables(s.D); s.by = {v["name"]: v for v in s.V}; s.at = {(v["kind"], v["key"]): v for v in s.V}; s.val = {}; s.w = None; s.state = "looking for the card"; s.good = False; s.dev = None; s.trouble = 0; s.notes = []; s.logged = {}; s.logbad = ""; s.read()
    # ---- what the user says of the values
    def read(s):
        s.M = dict(log=dict(on=True, every_s=10), position=False, readings={})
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
    def write(s):
        m = dict(s.M, readings=dict(s.M.get("lost", {}), **{n: {"from": s.by[n]["src"], "meaning": x} for n, x in s.M["readings"].items()})); m.pop("lost", 0); t = s.path + "/meaning.json.new"
        with open(t, "w", encoding="utf-8") as f: json.dump(m, f, indent=1, ensure_ascii=False); f.write("\n")
        os.replace(t, s.path + "/meaning.json")
    def logset(s, x):
        if not isinstance(x, dict) or not isinstance(x.get("on"), bool) or isinstance(x.get("every_s"), bool) or not isinstance(x.get("every_s"), int) or not 1 <= x["every_s"] <= 3600: raise U.No("log: every 1 to 3600 seconds")
        return dict(on=x["on"], every_s=x["every_s"])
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
        return U.shown(s.meaning(v), raw)
    # ---- what is asked for
    def values(s):
        o = {}; now = time.monotonic()
        with s.lock:
            for v in s.V:
                x = s.val.get(v["name"]); m = s.meaning(v); e = dict(value=None, text="--", unit=m.get("show", ""), ok=False, why="", at=None, age=None, raw=None, outside=False, played=s.play); o[v["name"]] = e
                if s.hidden(v): e["why"] = "the position is hidden; it can be shown on page 2"; continue
                if x is None: e["why"] = s.why(v) or ("nothing came yet" if s.good else s.state); continue
                raw, t, wall = x; val, txt, out = s.show(v, raw); e.update(at=time.strftime("%H:%M:%S", time.localtime(wall)), age=round(now - t, 1), raw=raw)
                if now - t > v["late"] or not s.good: e["last"] = dict(value=val, text=txt); e["raw"] = None; e["why"] = "%s; the last was %s %s at %s" % (s.why(v) or ("nothing new for %d s" % (now - t) if s.good else s.state), txt, e["unit"], e["at"]); continue
                e.update(value=val, text=txt, ok=True, outside=out, why="outside the range given for the sensor" if out else "")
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
            return dict(state=s.state, good=s.good, play=s.play, dev=s.dev, lines=L, trouble=s.trouble, notes=s.notes, log=s.M["log"], logbad=s.logbad, position=s.M["position"], pages=s.pages())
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
    def pages(s): return sorted(f for f in (os.listdir(s.path + "/pages") if os.path.isdir(s.path + "/pages") else ()) if f.endswith((".html", ".htm")))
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
    def word(s, x):
        v = s.at.get((x >> 25 & 7, x >> 28))
        if v: r = W.signed(x); s.val[v["name"]] = (r + 65536 if r < 0 and not v["signed"] else r, time.monotonic(), time.time())
    def made_up(s):
        t = time.monotonic()
        for i, v in enumerate(s.V):
            m = s.meaning(v); a, b = m["raw"] if "raw" in m else {"latitude": (5295000, 5295400), "longitude": (-115000, -114600), "speed": (0, 30000), "height": (600, 900), "satellites": (108, 112), "hdop": (80, 120)}.get(v.get("what"), (0, 1000)); x = time.gmtime()
            r = (x.tm_hour * 3600 + x.tm_min * 60 + x.tm_sec) * 10 if v.get("what") == "time" else (x.tm_mday * 100 + x.tm_mon) * 100 + x.tm_year % 100 if v.get("what") == "date" else round(a + (b - a) * (0.5 + 0.45 * math.sin(t / (7 + 3 * i) + i)))
            s.val[v["name"]] = (r, t, time.time())
    def set(s, t, good=False): s.state, s.good = t, good
    def run(s):
        P = None; w0 = 0; seen = {}
        while True:
            try:
                if s.play:
                    with s.lock: s.made_up(); s.set("made-up values, no card", True)
                    time.sleep(0.5); continue
                if P is None:
                    L = W.mine(s.D, W.ports()); d = s.serial or next((d for d, t, k in reversed(L) if k == "card"), None)
                    if not d:
                        with s.lock: s.dev = None; s.set("the card was not found. Is it plugged in?")
                        s.keep(); time.sleep(1.5); continue
                    P = W.Port(d, s.D["report_baud"]); w0 = time.monotonic()
                    try: fcntl.ioctl(P.fd, TIOCEXCL)                                           # two programs on one port would each get half
                    except OSError: pass
                    with s.lock: s.dev = d; s.w = W.Watch(s.D); s.set("listening on %s" % d)
                select.select([P.fd], [], [], 0.3); L = P.lines()
                if not os.path.exists(s.dev): raise OSError("unplugged")
                with s.lock:
                    for x in L:
                        s.w.line(x); x = x.strip()
                        if re.fullmatch(r"W[0-9A-F]{8}", x) and s.w.heard == s.D["id"]: s.word(int(x[1:], 16))
                    for j in s.w.J: s.trouble += len(j.bad); j.bad.clear(); del j.d[:-100]
                    s.trouble += len(s.w.odd); s.w.odd.clear(); at = s.w.at or w0; quiet = time.monotonic() - at
                    if s.w.other(): s.set("the card holds another design: build and load this one")
                    elif quiet > 4: s.set("nothing is heard from the card on %s. Is the design loaded?" % s.dev)
                    elif s.w.heard: s.set("hears the card on %s" % s.dev, True)
                s.keep()
            except OSError as e:
                with s.lock: s.set("another program has the card's port %s open, or it may not be used (%s)" % (s.dev or "", e.strerror) if e.errno in (16, 13) else "the card was unplugged")
                if P:
                    try: os.close(P.fd)
                    except OSError: pass
                P = None; s.keep(); time.sleep(1.5)
def esc(t): return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
def simple(s, own=None):
    """the plain page; own: as a file of the user's, with a word on how to change it"""
    N = s.names(); how = "<!-- This page is yours: change it as you like. It stands in %s/pages/%s and is never overwritten.\n     A box with data-imago=\"NAME\" shows that value. NAME.unit and NAME.label give its unit and its label, as set on page 2.\n     All names are at /names. What else imago.js can do is said at its top: /imago.js -->\n" % (esc(s.D["name"]), own) if own else ""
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
    def file(s, p):
        """a file of the folder pages/, and nothing outside it"""
        root = os.path.realpath(D.path + "/pages"); f = os.path.realpath(root + "/" + p); k = KIND.get(os.path.splitext(f)[1].lower())
        if not f.startswith(root + os.sep) or not k or not os.path.isfile(f): return s.send(404, dict(error="not there: %s" % p))
        s.answer(lambda: open(f, "rb").read(), k)
    def do_GET(s):
        u = urlsplit(s.path); p = unquote(u.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; own = s.mine()
        if not own and not s.server.open: return s.send(403, dict(error="only this PC's own page may ask"))
        if p == "/values": return s.answer(D.values)
        if p == "/names": return s.answer(D.names)
        if p == "/imago.js": return s.answer(lambda: open(H + "/imago_v1.js", encoding="utf-8").read(), "text/javascript")
        if p == "/simple" or p == "/" and not own: return s.answer(lambda: simple(D), "text/html")
        if p in ("/pages", "/pages/"): return s.answer(lambda: "<!DOCTYPE html><meta charset=utf-8><title>Pages</title><body style='font:16px system-ui;margin:1.5rem'><h1 style='font-size:1.3rem'>Pages of %s</h1><ul>%s</ul>" % (esc(D.D["name"]), "".join("<li><a href='/pages/%s'>%s</a>" % (esc(f), esc(f)) for f in D.pages()) or "<li>none yet"), "text/html")
        if p.startswith("/pages/"): return s.file(p[7:])
        if not own: return s.send(403, dict(error="only the PC that runs this may do that"))
        if p == "/": return s.answer(lambda: open(H + "/use_v1.html", encoding="utf-8").read().replace("%TOKEN%", TOKEN), "text/html", Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'", X_Frame_Options="DENY")
        if p == "/log.csv": return s.answer(lambda: s.csv(q), "text/csv", Content_Disposition='attachment; filename="%s.csv"' % re.sub(r"\W", "", q.get("name", "log")))
        if s.headers.get("X-Imago") != TOKEN: return s.send(403, dict(error="this page is from an earlier start of the program: load it again"))
        if p == "/api/start": return s.answer(lambda: dict(name=D.D["name"], what=D.D.get("what", ""), card=D.D.get("card", ""), path=os.path.relpath(D.path, os.getcwd()) if D.path.startswith(os.getcwd()) else D.path, table=D.table(), names=D.names(), units=[x for k in U.KINDS.values() for x in k], status=D.status(), open=s.server.open))
        if p == "/api/live": return s.answer(lambda: dict(values=D.values(), status=D.status()))
        if p == "/api/log": return s.answer(lambda: s.rows(q))
        s.send(404, dict(error="not there"))
    def ask(s, q):
        def n(k, d):
            if not q.get(k): return d
            try: x = float(q[k]); assert x == x and abs(x) < 1e15; return x
            except (ValueError, AssertionError): raise U.No("%s: a number is wanted" % k)
        return D.found(q.get("name", ""), min(max(n("hours", 24), 0), 24 * 3660), n("least", None), n("most", None))
    def rows(s, q): r = s.ask(q); return dict(count=len(r), rows=[dict(at=t, raw=a, text=x) for t, a, v, x in r[-300:]][::-1])
    def csv(s, q): r = s.ask(q); m = D.names()[q["name"]]; return "time,%s%s,raw\n" % (q["name"], " (%s)" % m["unit"] if m["unit"] else "") + "".join("%s,%s,%s\n" % (t, "" if a is None else x, "" if a is None else a) for t, a, v, x in r)
    def do_POST(s):
        try: n = int(s.headers.get("Content-Length", ""))
        except ValueError: n = -1
        p = urlsplit(s.path).path
        if p == "/set" and s.mine() and 0 <= n <= 100000: s.rfile.read(n); return s.send(409, dict(error="nothing goes out of this design, so nothing can be set"))
        if not s.mine() or not 0 <= n <= 100000 or s.headers.get("X-Imago") != TOKEN: s.close_connection = True; return s.send(403, dict(error="this page is from an earlier start of the program: load it again"))
        try: q = json.loads(s.rfile.read(n)); assert isinstance(q, dict)
        except (ValueError, AssertionError): return s.send(400, dict(error="not understood"))
        def sets():
            with D.lock:
                if "log" in q: D.M["log"] = D.logset(q["log"])
                if "position" in q: D.M["position"] = q["position"] is True
                D.write(); return D.status()
        f = {"/api/check": lambda: D.check(q.get("name"), q.get("meaning"), q.get("try")), "/api/save": lambda: D.save(q.get("name"), q.get("meaning")), "/api/set": sets, "/api/page": lambda: dict(page=D.newpage(), pages=D.pages())}.get(p)
        s.answer(f) if f else s.send(404, dict(error="not there"))
def main(a):
    global D
    opt = {}; flag = {k: k in a for k in ("--play", "--open", "--no-browser")}; a = [x for x in a if x not in flag]
    for k in ("--port", "--serial"):
        if k in a and a.index(k) + 1 < len(a): i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) > 1 or any(x.startswith("-") for x in a): print(__doc__); return 2
    path = a[0] if a else H; path = next((os.path.abspath(p) for p in (path, H + "/made/" + path) if os.path.exists(p + "/design.json")), None)
    if not path: print("no design there. Made so far: %s" % (", ".join(sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(H + "/made/*/design.json"))) or "none; begin with python3 front/page_v1.py")); return 1
    try: D = Design(path, flag["--play"], opt.get("--serial"))
    except (U.No, ValueError, KeyError) as e: print("%s can not be used: %s" % (path, e)); return 1
    port = int(opt.get("--port", 8138))
    try: S = ThreadingHTTPServer(("0.0.0.0" if flag["--open"] else "127.0.0.1", port), Page)
    except OSError: print("port %d is taken: is this page open already? Look at http://127.0.0.1:%d, or take another: --port %d" % (port, port, port + 1)); return 1
    S.daemon_threads = True; S.open = flag["--open"]; u = "http://127.0.0.1:%d" % S.server_port; print("page 2 of %s is at  %s   (Ctrl-C ends it)" % (D.D["name"], u), flush=True)
    if S.open:
        try: k = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); k.connect(("192.0.2.1", 9)); me = k.getsockname()[0]; k.close()
        except OSError: me = "the address of this PC"
        print("open to your network, for reading only:  http://%s:%d" % (me, S.server_port), flush=True)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt())); threading.Thread(target=D.run, daemon=True).start()
    if not flag["--no-browser"]: threading.Timer(0.4, webbrowser.open, [u]).start()
    try: S.serve_forever()
    except KeyboardInterrupt: print()
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
