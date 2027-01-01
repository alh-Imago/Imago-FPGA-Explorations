#!/usr/bin/env python3
"""test_list_v1.py [--browser] [--pictures FOLDER]: page 3 of use_v1.py: several designs, one card that changes what it holds, and pages held against both. The card is played on a serial line of this PC; loading is played by a stand-in that changes the number the card says."""
import http.client, json, os, pty, re, shutil, subprocess, sys, tempfile, threading, time, tty
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/.."); import gen_lines_v2 as G, pagecheck_v1 as C
T = tempfile.mkdtemp(prefix="list_"); bad = 0; PORT = 8495
def ck(n, ok, more=""):
    global bad; bad += not ok; print("%-112s %s%s" % (n, "right" if ok else "WRONG ", "" if ok else str(more)[:700]), flush=True)
def design(n, R): return G.make(dict(name=n, board="tang-nano-20k", lines=[dict(name="m", protocol="modbus", every_ms=100, readings=R)]), T + "/made/" + n)[0]
B = design("boiler", [dict(name="pressure", address=1, register=0), dict(name="hours", address=1, register=1)]); P_ = design("pump", [dict(name="pressure", address=3, register=5), dict(name="flow", address=3, register=6)]); D = {"boiler": B, "pump": P_}
def page(d, f, t): os.makedirs(T + "/made/%s/pages" % d, exist_ok=True); open(T + "/made/%s/pages/%s" % (d, f), "w").write(t)
JS = '<script src="/imago.js"></script>'; page("boiler", "good.html", "<!DOCTYPE html><meta charset=utf-8><title>Boiler house</title>%s<span id=a data-imago=pressure></span><span data-imago='hours.unit'></span><!-- <b data-imago=ghost></b> --><img src=data:,x>" % JS)
page("boiler", "typing.html", '<!DOCTYPE html><meta name="imago-needs" content="hours, steam">%s<b data-imago="presure"></b><b data-imago="hours.untis"></b><img src="boiler.png"><script src="https://cdn.example/x.js"></script>' % JS); page("boiler", "noscript.html", '<b data-imago="hours"></b>'); page("boiler", "far.html", '<script src="http://127.0.0.1:8138/imago.js"></script><b data-imago="hours"></b><a href="good.html">x</a>'); page("pump", "pump.html", '<!DOCTYPE html><title>Pump</title>%s<span id=a data-imago="pressure"></span>' % JS)
L = {f: C.look(T + "/made/boiler/pages", f, ["pressure", "hours"]) for f in ("good.html", "typing.html", "noscript.html", "far.html")}
ck("a good page: its names, its title, what is in a comment does not count", L["good.html"]["uses"] == ["pressure", "hours"] and not L["good.html"]["bad"] and not L["good.html"]["notes"] and L["good.html"]["title"] == "Boiler house", L["good.html"])
t = " | ".join(L["typing.html"]["bad"]); ck("a page with slips: " + t, all(x in t for x in ("presure", "steam", ".untis", "boiler.png")) and "cdn.example" in L["typing.html"]["notes"][0], L["typing.html"]); ck("the line that fills the boxes is missing", "imago.js" in L["noscript.html"]["bad"][0]); ck("a fixed address would not move with the page", not L["far.html"]["bad"] and '"/imago.js"' in L["far.html"]["notes"][0], L["far.html"])
class Card:
    def __init__(s): s.a, s.b = pty.openpty(); tty.setraw(s.a); tty.setraw(s.b); s.dev = os.ttyname(s.b); s.on = "boiler"; s.v = [120, 7]; s.stop = False; s.hush = False; threading.Thread(target=s.play, daemon=True).start()
    def play(s):
        while not s.stop:
            d = D.get(s.on); t = ["S00000000" + (d["id"] if d else "12345678")] + ["W%08X" % (r["channel"] << 28 | 2 << 25 | v) for r, v in zip((d or B)["lines"][0]["readings"], s.v)]
            if not s.hush: os.write(s.a, ("\n".join(t) + "\n").encode())
            if os.path.exists(T + "/loaded"): s.on = open(T + "/loaded").read().strip(); os.remove(T + "/loaded")
            time.sleep(0.15)
def built(n, good=True): p = T + "/made/" + n; os.makedirs(p + "/out", exist_ok=True); open(p + "/out/%s.fs" % n, "w").write("x"); m = re.search(r"^\[ -f \S+ \].*$", open(p + "/load.sh").read(), re.M)[0]; open(p + "/load.sh", "w").write("#!/bin/bash\n%s\necho loading %s; sleep 1; %s\n" % (m, n, "printf %s > %s/loaded" % (n, T) if good else "echo 'no device found'; exit 1"))
card = Card(); S = None
def start(*a):
    global S, K; S = subprocess.Popen([sys.executable, H + "/../use_v1.py", "--no-browser", "--port", str(PORT), *a], env=dict(os.environ, IMAGO_MADE=T + "/made"), stdout=subprocess.PIPE, text=True); S.stdout.readline(); K = re.search(r'TOKEN="([^"]+)"', ask("/")[1])[1]
def ask(path, body=None, tok=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20); c.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), {"X-Imago": tok} if tok else {}); r = c.getresponse(); t = r.read(); ask.h = r.headers; return r.status, json.loads(t) if "json" in r.getheader("Content-Type") else t.decode()
def until(f, secs=12):
    t = time.time() + secs
    while True:
        l = ask("/api/list", tok=K)[1]
        if f(l) or time.time() > t: return l
        time.sleep(0.2)
of = lambda l, k: next(d for d in l["designs"] if d["key"] == k); pg = lambda l, k, f: next(p for p in of(l, k)["pages"] if p["file"] == f)
try:
    start("--serial", card.dev); l = until(lambda l: of(l, "boiler")["good"] and not pg(l, "boiler", "good.html")["silent"]); ck("the card says what it holds: boiler comes first, pump waits: " + of(l, "pump")["state"], l["designs"][0]["key"] == "boiler" and "another design: boiler" in of(l, "pump")["state"], l)
    ck("the list has every page and what is wrong with it", [p["file"] for p in of(l, "boiler")["pages"]] == ["far.html", "good.html", "noscript.html", "typing.html"] and len(pg(l, "boiler", "typing.html")["bad"]) == 3, l)
    a, b = ask("/d/boiler/values")[1]["pressure"], ask("/d/pump/values")[1]["pressure"]; ck("both have a 'pressure': only the page of the design on the card gets one", a["value"] == 120 and b["value"] is None and "another design" in b["why"], (a, b)); ck("the page is told so itself", ask.h["X-Imago-Good"] == "0" and "another%20design" in ask.h["X-Imago-State"])
    ck("/values without a name is that of the card", ask("/values")[1]["pressure"]["value"] == 120 and "hours" in ask("/names")[1])
    ck("a page comes only from its own design", ask("/pages/pump/good.html")[0] == 404 and ask("/pages/boiler/good.html")[0] == 200 and ask("/pages/nobody/good.html")[0] == 404 and ask("/d/nobody/values")[0] == 404 and ask("/pages/../boiler/design.json")[0] == 404)
    ck("loading what is not built is refused, and without the secret", ask("/api/load", dict(design="pump"), K)[0] == 409 and ask("/api/load", dict(design="pump"))[0] == 403 and ask("/api/load", dict(design="../x"), K)[0] == 409)
    built("pump"); built("boiler", False); r = ask("/api/load", dict(design="pump"), K); ck("loading begins; a second is refused meanwhile", r[0] == 200 and ask("/api/load", dict(design="boiler"), K)[0] == 409, r)
    l = until(lambda l: of(l, "pump")["good"]); ck("pump is on the card now, boiler is not, and the values have gone over", not of(l, "boiler")["good"] and l["designs"][0]["key"] == "pump" and ask("/d/boiler/values")[1]["pressure"]["value"] is None, l); time.sleep(0.5); ck("pump's page has its value", ask("/d/pump/values")[1]["pressure"]["value"] == 120)
    ask("/api/load", dict(design="boiler"), K); l = until(lambda l: not l["job"]["running"]); ck("a load that fails is said, with the words of the tool: " + l["job"]["out"][-1], not l["job"]["ok"] and "no device" in l["job"]["out"][-1], l["job"]); l = until(lambda l: of(l, "pump")["good"]); ck("and the card is heard again", of(l, "pump")["good"])
    p = T + "/made/pump/load.sh"; s = open(p).read(); open(p, "w").write(s + "# iceprog\n"); card.on = "boiler"; until(lambda l: of(l, "boiler")["good"]); ck("a card that keeps what is loaded wants a yes", "say yes" in ask("/api/load", dict(design="pump"), K)[1]["error"]); open(p, "w").write(s)
    card.on = "stranger"; l = until(lambda l: not l["good"]); ck("a design that is not known here: " + l["state"], "not known here (12345678)" in l["state"] and not any(d["good"] for d in l["designs"]), l["state"])
    D["late"] = design("late", [dict(name="level", address=1, register=0)]); card.on = "late"; l = until(lambda l: any(d["good"] for d in l["designs"])); ck("a design made while this runs is found", of(l, "late")["good"])
    os.makedirs(T + "/made/broken"); open(T + "/made/broken/design.json", "w").write("{"); l = until(lambda l: l["unread"]); ck("a broken one does not stop the others", "broken" in l["unread"] and len(l["designs"]) == 3); shutil.rmtree(T + "/made/broken")
    ask("/d/boiler/api/save", dict(name="pressure", meaning=dict(raw=[0, 256], real=[0, 100], unit="bar")), K); ck("a meaning stays with its design", ask("/d/boiler/names")[1]["pressure"]["unit"] == "bar" and ask("/d/pump/names")[1]["pressure"]["unit"] == "")
    card.hush = True; l = until(lambda l: "nothing is heard" in l["state"], 20); ck("the card falls silent: " + l["state"], "nothing is heard" in l["state"] and not l["good"]); card.hush = False; card.on = "boiler"; until(lambda l: of(l, "boiler")["good"])
    if "--browser" in sys.argv:
        from playwright.sync_api import sync_playwright
        pics = sys.argv[sys.argv.index("--pictures") + 1] if "--pictures" in sys.argv else T; shutil.rmtree(T + "/made/late"); page("boiler", "typing.html", '<!DOCTYPE html><title>Boiler, upstairs</title>%s<b data-imago="presure"></b><b data-imago="hours"></b><img src="boiler.png">' % JS); [os.remove(T + "/made/boiler/pages/" + f) for f in ("noscript.html", "far.html")]; until(lambda l: len(l["designs"]) == 2)
        with sync_playwright() as pw:
            Br = pw.chromium.launch(executable_path=shutil.which("google-chrome"), args=["--no-sandbox"]); g = Br.new_page(viewport=dict(width=1100, height=900)); err = []; g.on("pageerror", lambda e: err.append(str(e))); u = "http://127.0.0.1:%d" % PORT; g.goto(u); g.wait_for_selector("section.on a.go"); g.screenshot(path=pics + "/l1_list.png", full_page=True)
            h = Br.new_page(); h.on("pageerror", lambda e: err.append(str(e))); h.goto(u + "/pages/pump/pump.html"); h.wait_for_selector("#imago-note"); ck("browser: the page of a design that is not on the card says so itself: " + h.inner_text("#imago-note"), "another design: boiler" in h.inner_text("#imago-note") and h.inner_text("#a") == "--")
            g.click("[data-k=lpump]"); g.wait_for_selector(".warn button.go"); g.screenshot(path=pics + "/l2_ask.png", full_page=True); g.click(".warn button.go"); g.wait_for_selector("section.on[aria-label=pump]", timeout=15000); ck("browser: asked first, then loaded", True)
            h.wait_for_selector("#a[data-state=ok]", timeout=9000); ck("browser: the page that was open fills by itself once its design is there: " + h.inner_text("#a"), h.inner_text("#a") == "120" and not h.locator("#imago-note").count())
            g.click("[data-k=mboiler]"); g.wait_for_selector(".v"); g.click("text=Page 3"); g.wait_for_selector("section.on"); g.set_viewport_size(dict(width=390, height=844)); w = g.evaluate("document.documentElement.scrollWidth"); ck("browser: to page 2 and back; on a narrow screen nothing sticks out", w <= 390, w); g.screenshot(path=pics + "/l3_narrow.png", full_page=True); ck("browser: no errors", not err, err); Br.close()
    S.terminate(); S.wait(10); start("--play"); l = until(lambda l: l["play"]); ck("without the card: every page can be tried, loading is refused", all(d["good"] for d in l["designs"]) and ask("/api/load", dict(design="pump"), K)[0] == 409 and ask("/d/pump/values")[1]["pressure"]["played"])
finally: card.stop = True; S and S.terminate(); shutil.rmtree(T, ignore_errors=True)
print("FRONT, PAGE 3", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
