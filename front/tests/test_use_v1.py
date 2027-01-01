#!/usr/bin/env python3
"""test_use_v1.py [--browser] [--pictures FOLDER]: page 2 (use_v1.py) and its sums (units_v1.py). The card is played on a serial line of this PC, with the words the real one sends."""
import http.client, json, os, pty, re, shutil, subprocess, sys, tempfile, threading, time, tty
from fractions import Fraction as F
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/.."); import gen_lines_v2 as G, units_v1 as U
T = tempfile.mkdtemp(prefix="use_"); bad = 0
def ck(n, ok, more=""):
    global bad; bad += not ok; print("%-112s %s%s" % (n, "right" if ok else "WRONG ", "" if ok else str(more)[:600]), flush=True)
# ---- the sums, against numbers known from elsewhere
for v, a, b, w in ((100, "bar", "atm", 98.6923), (1, "atm", "psi", 14.6959), (760, "mmHg", "atm", 1.0), (29.9213, "inHg", "mbar", 1013.25), (1, "bar", "mH2O", 10.1972), (100, "°C", "°F", 212), (-40, "°F", "°C", -40), (0, "K", "°C", -273.15), (1, "gal/min (UK)", "l/min", 4.54609), (1, "m³/h", "l/s", 0.277778), (1, "kWh", "MJ", 3.6), (1, "hp", "W", 745.7), (3000, "rpm", "Hz", 50), (1, "mi", "km", 1.609344), (100, "km/h", "mph", 62.1371), (1, "kn", "km/h", 1.852), (1, "lb", "g", 453.59237), (1, "d", "h", 24), (180, "°", "rad", 3.14159)):
    k, o = U.change(a, b); r = float(F(str(v)) * k + o); ck("%g %s = %g %s" % (v, a, w, b), abs(r - w) < 2e-5 * max(1, abs(w)), r)
ck("every unit has its name in the reminder", sorted(U.WORDS) == sorted(u for k in U.KINDS.values() for u in k) and len(U.reminder()) == len(U.KINDS)); odd = [(a, b) for k in U.KINDS.values() for a in k for b in k if (lambda p, q: (p[0] * q[0], p[1] * q[0] + q[1]))(U.change(a, b), U.change(b, a)) != (1, 0)]; ck("every unit there and back again is the same, exactly", not odd, odd)
m = dict(raw=[0, 256], real=[0, 100], unit="bar", show="atm"); c, say = U.clean(m, 0, 65535); ck("0 to 256 for 0 to 100 bar, in atmospheres: %s; %s" % (U.sentence(c, 128), U.sentence(c, 256)), U.sentence(c, 128) == "raw 128 = 50 bar = 49.3 atm" and U.shown(c, 256)[1] == "98.7"); ck("it asks whether the range does not end at 255, and speaks of gauge and absolute", "255" in say[0] and "gauge" in say[1])
ck("4 to 20 mA sent as 4000 to 20000, for -50 to 150 °C: 12000 is 50", U.shown(dict(raw=[4000, 20000], real=[-50, 150], unit="°C"), 12000)[0] == 50)
ck("upside down: more counts, less of it", U.shown(dict(raw=[0, 1000], real=[100, 0], unit="%"), 250)[0] == 75); ck("one count is 0.1, less 40", U.shown(dict(times=0.1, add=-40, unit="C"), 655)[1] == "25.5"); ck("outside the range is said, and still counted", U.shown(c, 300)[2] and U.shown(c, 300)[1] == "115.7")
for n, q in (("no range", dict(raw=[5, 5], real=[0, 1])), ("more than the register holds", dict(raw=[0, 70000], real=[0, 1])), ("bar into metres", dict(times=1, unit="bar", show="m")), ("no unit into bar", dict(times=1, show="bar")), ("a word for a number", dict(raw=["0", 5], real=[0, 1])), ("not a number", dict(times=float("nan"))), ("seven places", dict(places=7)), ("worth nothing", dict(times=0)), ("an unknown thing", dict(tims=1)), ("one end missing", dict(raw=[0, 5]))):
    try: U.clean(q, 0, 65535); ck("refused: " + n, False)
    except U.No as e: ck("refused: " + n, True)
sys.path.insert(0, H + "/../../bridges/builds/rw4/card"); import watch_v2 as W
w = W.Watch(dict(name="x", id="0", lines=[dict(name="boiler", protocol="modbus", every_ms=100, pins={"in": "72"}, readings=[dict(name="p", address=1, function=3, register=0, registers=1, channel=0)])])); w.heard = "0"; w.at = 1; [w.esp32("line 0: heard 5 requests; answered 4, damaged 1, kept silent 0") for _ in range(2)]; w.J[0].n["asked"] = 300; ck("an ESP32 with the sketch of another design is named as the likely cause", "x_player" in " ".join(w.verdict()), w.verdict())
a, b = pty.openpty(); tty.setraw(a); tty.setraw(b); got = []; threading.Thread(target=lambda: got.append(W.Port(os.ttyname(b), 115200)), daemon=True).start(); time.sleep(0.25); os.write(a, b"S0000000011111111\nW00000001\n"); time.sleep(1); os.write(a, b"W00000002\n"); time.sleep(0.1); x = got[0].lines(); ck("what the card's USB chip kept from before is thrown away", x == ["W00000002"], x); os.close(got[0].fd)
# ---- a design, and its card played on a serial line
R = [dict(name="pressure", address=1, register=0, signed=False), dict(name="outside_temp", address=1, register=1, places=1, unit="C"), dict(name="hours", address=2, register=7, signed=False, unit="h")]
desc = dict(name="plant", board="tang-nano-20k", lines=[dict(name="meters", protocol="modbus", every_ms=100, readings=R), dict(name="gps", protocol="gps")]); o = T + "/plant"; D = G.make(desc, o)[0]; L = D["lines"][0]["readings"]
class Card:
    def __init__(s): s.a, b = pty.openpty(); tty.setraw(s.a); tty.setraw(b); s.b = b; s.dev = os.ttyname(b); s.id = D["id"]; s.v = [128, -55, 60000]; s.quiet = set(); s.stop = False; s.hush = False; s.t = threading.Thread(target=s.play, daemon=True); s.t.start()
    def play(s):
        while not s.stop:
            if not s.hush:
                t = ["S00000000" + s.id] + ["W%08X" % (r["channel"] << 28 | 2 << 25 | v & 0xFFFFFF) for i, (r, v) in enumerate(zip(L, s.v)) if i not in s.quiet]
                t += ["W%08X" % (c << 28 | 3 << 25 | v & 0xFFFFFF) for c, v in ((4, 109), (0, 5295000), (1, -115000), (2, 10000), (3, 655), (5, 432000), (6, 10127), (7, 90))]
                try: os.write(s.a, ("\n".join(t) + "\n").encode())
                except OSError: return
            time.sleep(0.15)
    def unplug(s): s.stop = True; s.t.join(); os.close(s.a); os.close(s.b)
class Prog:
    n = 8460
    def __init__(s, *a): Prog.n += 1; s.port = Prog.n; s.p = subprocess.Popen([sys.executable, H + "/../use_v1.py", o, "--no-browser", "--port", str(s.port), *a], stdout=subprocess.PIPE, text=True); s.first = s.p.stdout.readline(); s.K = re.search(r'TOKEN="([^"]+)"', s.ask("/")[1])[1]
    def ask(s, path, body=None, tok=None, host=None, at="127.0.0.1", **h):
        path = re.sub(r"^/(?=(values|names|simple|log\.csv|api/(start|check|save|set|live|log|page|unsee))\b)", "/d/plant/", path); path = re.sub(r"^/pages/(?=.)", "/pages/plant/", path)
        c = http.client.HTTPConnection(at, s.port, timeout=20); h["Host"] = host or "127.0.0.1:%d" % s.port
        if tok: h["X-Imago"] = tok
        c.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), h); r = c.getresponse(); t = r.read(); return r.status, json.loads(t) if "json" in r.getheader("Content-Type") else t.decode("utf-8", "replace")
    def v(s): return s.ask("/values")[1]
    def until(s, f, secs=12):
        t = time.time() + secs
        while time.time() < t:
            v = s.v()
            if f(v): return v
            time.sleep(0.2)
        return v
    def end(s): s.p.terminate(); return s.p.wait(10)
C = Card(); P = Prog("--serial", C.dev); K = P.K
try:
    v = P.until(lambda v: v["pressure"]["ok"] and v["gps_speed"]["ok"]); ck("numbers come from the card, bare: %s, %s, %s" % tuple(v[n]["text"] for n in ("pressure", "outside_temp", "hours")), (v["pressure"]["value"], v["outside_temp"]["text"], v["hours"]["value"], v["outside_temp"]["unit"]) == (128, "-5.5", 60000, "°C"), v)
    ck("the GPS: %s km/h, %s m, %s, %s, %s satellites" % tuple(v["gps_" + n]["text"] for n in ("speed", "height", "time", "date", "satellites")), [v["gps_" + n]["text"] for n in ("speed", "height", "time", "date", "satellites")] == ["18.5", "65.5", "12:00:00", "2027-01-01", "9"], v)
    ck("the position stays hidden until it is asked for", v["gps_latitude"]["value"] is None and "52.9" not in json.dumps(v)); P.ask("/api/set", dict(position=True), K); ck("then it is there", P.v()["gps_latitude"]["text"] == "52.95000"); P.ask("/api/set", dict(position=False), K)
    r = P.ask("/api/check", dict(name="pressure", meaning=m, **{"try": 64}), K)[1]; ck("page 2 shows what a range would mean before it is kept", r["ok"] and r["tried"] == "raw 64 = 25 bar = 24.7 atm" and "atm" in r["units"] and "m" not in r["units"] and P.v()["pressure"]["unit"] == "", r)
    C.v[0] = 3890; P.until(lambda v: v["pressure"]["raw"] == 3890); C.v[0] = 12; P.until(lambda v: v["pressure"]["raw"] == 12); x = P.ask("/api/live", tok=K)[1]["status"]["seen"]["pressure"]; ck("the range seen so far: %d to %d, often used: %s" % (x["lo"], x["hi"], x["maybe"]), (x["lo"], x["hi"], x["maybe"][0]) == (12, 3890, [0, 4095]), x); C.v[0] = 128; P.until(lambda v: v["pressure"]["raw"] == 128); x = P.ask("/api/unsee", dict(name="pressure"), K); time.sleep(0.6); x = P.ask("/api/live", tok=K)[1]["status"]["seen"]["pressure"]; ck("forgotten, and watched anew", x["lo"] == x["hi"] == 128, x)
    ck("a wrong one is not kept", P.ask("/api/save", dict(name="pressure", meaning=dict(raw=[0, 0], real=[0, 1])), K)[0] == 409 and P.ask("/api/save", dict(name="nobody", meaning=m), K)[0] == 409)
    P.ask("/api/save", dict(name="pressure", meaning=dict(m, label="Boiler <pressure>")), K); v = P.v()["pressure"]; ck("kept: the same raw 128 is now %s %s" % (v["text"], v["unit"]), (v["value"], v["text"], v["unit"], v["raw"]) == (49.3, "49.3", "atm", 128), v)
    x = P.ask("/names")[1]["pressure"]; ck("/names gives label, unit, places and range", (x["label"], x["unit"], x["places"], x["least"], x["most"]) == ("Boiler <pressure>", "atm", 1, 0.0, 98.7), x)
    s = P.ask("/simple")[1]; ck("the plain page has a box for each, labels can not break it", all('data-imago="%s"' % r["name"] in s for r in R) and "Boiler &lt;pressure&gt;" in s and "latitude" not in s)
    C.v[0] = 300; v = P.until(lambda v: v["pressure"]["raw"] == 300)["pressure"]; ck("above the range: still shown, and marked", v["ok"] and v["outside"] and v["value"] == 115.7, v); C.v[0] = 128
    C.quiet.add(0); v = P.until(lambda v: not v["pressure"]["ok"])["pressure"]; ck("one reading falls silent: no value any more, the last one apart: " + v["why"], v["value"] is None and v["text"] == "--" and v["last"]["text"] in ("49.3", "115.7") and P.v()["hours"]["ok"], v); time.sleep(0.8); C.quiet.clear(); P.until(lambda v: v["pressure"]["ok"])
    C.id = "00000000"; v = P.until(lambda v: not v["hours"]["ok"]); ck("the card holds another design: nothing of it is taken for ours", all(not x["ok"] for x in v.values()) and "another design" in P.ask("/api/live", tok=K)[1]["status"]["state"], v["hours"]); C.id = D["id"]; P.until(lambda v: v["hours"]["ok"])
    w = subprocess.run([sys.executable, o + "/watch_v2.py", "test", "1", "--port", C.dev, "--esp", "/dev/nothing"], capture_output=True, text=True); ck("a second program on the same port is told so" + (" (not seen here: root may always open)" if os.geteuid() == 0 else ""), os.geteuid() == 0 or "can not be opened" in w.stdout, w.stdout)
    # ---- the log
    P.ask("/api/set", dict(log=dict(on=True, every_s=1)), K); [(time.sleep(0.5), P.v()) for _ in range(7)]; r = P.ask("/api/log?name=pressure&hours=1", tok=K)[1]; ck("the log has the values, and the gap where it was silent", any(x["text"] == "49.3" and x["raw"] == 128 for x in r["rows"]) and any(x["raw"] is None for x in r["rows"]) and r["count"] >= 5, r)
    ck("asked by size", all(x["raw"] == 300 for x in P.ask("/api/log?name=pressure&hours=1&least=100", tok=K)[1]["rows"]) and P.ask("/api/log?name=pressure&least=abc", tok=K)[0] == 409)
    P.ask("/api/save", dict(name="pressure", meaning=dict(raw=[0, 255], real=[0, 100], unit="bar", places=2)), K); r = P.ask("/api/log?name=pressure&hours=1", tok=K)[1]["rows"]; ck("the range put right: what was logged before is right too", any(x["text"] == "50.20" for x in r) and not any(x["text"] == "49.3" for x in r), r[:3])
    c = P.ask("/log.csv?name=pressure&hours=1")[1]; ck("as a CSV file", c.startswith("time,pressure (bar),raw\n") and ",50.20,128\n" in c, c[:200]); ck("no position in the log", "latitude" not in open(next(o + "/log/" + f for f in os.listdir(o + "/log"))).read())
    # ---- who may ask
    ck("others are refused: no secret, another website, another name", P.ask("/api/save", dict(name="hours", meaning={}))[0] == 403 and P.ask("/values", Origin="http://evil.example")[0] == 403 and P.ask("/values", host="evil.example:%d" % P.port)[0] == 403)
    ck("nothing can be set in a design that sends nothing out", P.ask("/set", dict(pump=4))[0] == 409)
    n = P.ask("/api/page", {}, K)[1]["page"]; open(o + "/pages/" + n, "a").write("<!-- mine -->"); n2 = P.ask("/api/page", {}, K)[1]["page"]; ck("a page to start from, %s; the next is another file, %s" % (n, n2), n != n2 and "mine" in P.ask("/pages/" + n)[1] and "never overwritten" in P.ask("/pages/" + n2)[1])
    open(o + "/pages/x.py", "w").write("x"); os.symlink("/etc/passwd", o + "/pages/p.txt"); ck("only pages/, only kinds a page needs", [P.ask("/pages/" + p)[0] for p in ("../design.json", "%2e%2e/design.json", "x.py", "p.txt", "no.html")] == [404] * 5, [P.ask("/pages/" + p)[0] for p in ("../design.json", "%2e%2e/design.json", "x.py", "p.txt", "no.html")])
    C.unplug(); v = P.until(lambda v: not v["hours"]["ok"]); ck("unplugged: " + v["hours"]["why"], not any(x["ok"] for x in v.values())); P.end()
    # ---- made again, renamed
    d2 = json.loads(json.dumps(desc)); d2["lines"][0]["readings"][0]["name"] = "boiler"; d2["lines"][0]["readings"][1]["register"] = 9; G.make(d2, o); x = json.load(open(o + "/seen.json")); ck("what was seen is kept for the next time", x["pressure"]["hi"] == 300 and "gps_speed" not in x, x); ck("made again: meaning, log and pages are still there", all(os.path.exists(o + "/" + f) for f in ("meaning.json", "pages/my_page.html", "log", "use_v1.py")))
    open(o + "/meaning.json", "a").close(); P = Prog("--play"); K = P.K; s = P.ask("/api/start", tok=K)[1]; ck("renamed: the meaning goes along, and it is said: " + (s["status"]["notes"] or [""])[0], s["names"]["boiler"]["unit"] == "bar" and "now called boiler" in s["status"]["notes"][0], s["status"]["notes"])
    v = P.until(lambda v: v["boiler"]["ok"]); ck("without the card: made-up values inside the range, each marked as such, none logged", 0 <= v["boiler"]["value"] <= 100 and all(x["played"] for x in v.values()) and sum(f.endswith(".csv") for f in os.listdir(o + "/log")) >= 1 and "boiler" not in "".join(open(o + "/log/" + f).read() for f in os.listdir(o + "/log"))); P.end()
    open(o + "/meaning.json", "w").write("{broken"); P = Prog("--play"); ck("a broken meaning.json is put aside, not lost", os.path.exists(o + "/meaning_unread.json") and "could not be read" in P.ask("/api/start", tok=P.K)[1]["status"]["notes"][0]); P.end()
    P = Prog("--play", "--open"); import socket; me = re.search(r"//([\d.]+):", P.p.stdout.readline() or ""); me = me[1] if me else None
    if me and me != "127.0.0.1": h = "%s:%d" % (me, P.port); a = lambda p, b=None, t=None: P.ask(p, b, t, host=h, at=me)[0]; ck("--open: others read values, names and pages, and can change nothing, even with the secret", [a("/values"), a("/names"), a("/simple"), a("/"), a("/api/start", t=P.K), a("/api/save", dict(name="hours", meaning={}), P.K), a("/set", {}), a("/log.csv?name=hours")] == [200, 200, 200, 200, 403, 403, 403, 403] and "TOKEN" not in P.ask("/", host=h, at=me)[1])
    P.end()
    if "--browser" in sys.argv:
        from playwright.sync_api import sync_playwright
        pics = sys.argv[sys.argv.index("--pictures") + 1] if "--pictures" in sys.argv else T; G.make(desc, o); os.remove(o + "/meaning_unread.json"); C = Card(); P = Prog("--serial", C.dev); u = "http://127.0.0.1:%d" % P.port
        with sync_playwright() as pw:
            B = pw.chromium.launch(executable_path=shutil.which("google-chrome"), args=["--no-sandbox"]); g = B.new_page(viewport=dict(width=1280, height=900)); err = []; g.on("pageerror", lambda e: err.append(str(e))); g.on("console", lambda x: x.type == "error" and "favicon" not in str(x.location) and err.append(x.text)); g.goto(u + "/d/plant")
            g.wait_for_selector(".now:has-text('128')"); g.click("[aria-label='Change pressure']"); E = g.locator(".ed"); g.fill("#side input", "press"); g.locator("#side button", has_text="kilopascal").click(); ck("browser: the units are beside the box; pressing one puts it in", E.get_by_label("Unit", exact=True).input_value() == "kPa"); g.screenshot(path=pics + "/u0_units.png"); E.get_by_label("Unit", exact=True).fill("bar"); f = lambda t, v, n=0: E.get_by_label(t, exact=True).nth(n).fill(v); f("The device sends, from", "0"); f("to", "256", 0); f("That means, from", "0"); f("to", "100", 1); E.locator(".ex b").wait_for(); E.get_by_label("Show it in").select_option("atm"); f("Label on pages", "Boiler pressure"); f("Try a raw number", "128"); E.locator("b:has-text('49.3 atm')").wait_for(timeout=5000)
            ck("browser: the example is worked out as it is typed: " + E.locator("b").inner_text(), True); g.screenshot(path=pics + "/u1_edit.png", full_page=True); E.get_by_text("Keep this").click(); g.wait_for_selector(".now:has-text('49.3')"); ck("browser: kept, and live", "atm" in g.locator(".now").first.inner_text())
            g.click("#newp"); g.wait_for_selector("#pages a"); g.fill("#every", "1"); g.locator("#every").blur(); time.sleep(2.5); g.click("#seek"); g.wait_for_selector("#rows td:has-text('49.3')"); g.screenshot(path=pics + "/u2_page.png", full_page=True)
            g.set_viewport_size(dict(width=390, height=844)); ck("browser: closed, the units are gone", not g.locator("#side *").count()); g.click("[aria-label='Change outside_temp']"); g.wait_for_selector(".ex b"); ck("browser: on a narrow screen they are in the box itself, open at the kind in use", g.locator(".ed .un").count() == 1 and g.locator(".ed .un details[open]").count() == 1 and not g.locator("#side *").count()); w = g.evaluate("document.documentElement.scrollWidth"); ck("browser: on a narrow screen nothing sticks out", w <= 390, w); g.screenshot(path=pics + "/u3_narrow.png", full_page=True)
            h = B.new_page(viewport=dict(width=900, height=600)); open(o + "/pages/mine.html", "w").write('<!DOCTYPE html><meta charset=utf-8><script src="/imago.js"></script><p><span id=a data-imago="pressure"></span><span id=b data-imago="pressure.unit"></span> <span id=c data-imago="presure"></span> <meter id=d data-imago="pressure"></meter><script>let n=0;imago.on(v=>{document.title="heard "+v.hours.value})</script>')
            h.goto(u + "/pages/plant/mine.html"); h.wait_for_selector("#a[data-state=ok]"); ck("browser: a page of one's own, by name only: %s %s; a name that is none: %s" % (h.inner_text("#a"), h.inner_text("#b"), h.inner_text("#c")), (h.inner_text("#a"), h.inner_text("#b"), h.inner_text("#c")) == ("49.3", "atm", "presure?") and abs(h.evaluate("document.getElementById('d').value") - 49.3) < 0.01 and h.title() == "heard 60000", h.title())
            C.quiet.add(0); h.wait_for_selector("#a[data-state=old]", timeout=9000); ck("browser: fallen silent: %s, %s" % (h.inner_text("#a"), h.get_attribute("#a", "title")), h.inner_text("#a") == "--"); C.quiet.clear(); h.goto(u + "/d/plant/simple"); h.wait_for_selector(".value[data-state=ok]"); h.screenshot(path=pics + "/u4_simple.png"); ck("browser: no errors", not err, err)
            P.end(); h.wait_for_selector(".value[data-state=gone]", timeout=9000); ck("browser: the program ended: every box says --", set(h.locator(".value").all_inner_texts()) == {"--"}); B.close()
        C.unplug()
finally:
    if P.p.poll() is None: P.end()
    shutil.rmtree(T, ignore_errors=True)
print("FRONT, PAGE 2", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
