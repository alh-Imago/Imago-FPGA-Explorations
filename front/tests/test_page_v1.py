#!/usr/bin/env python3
"""test_page_v1.py [--browser] [--pictures FOLDER]: page_v1.py asked as a page asks it, and as others must not. Loading is played by a stand-in for openFPGALoader, building is real (needs the open Gowin tools). --browser: the page itself, used in Chrome with playwright."""
import http.client, json, os, re, shutil, subprocess, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); T = tempfile.mkdtemp(prefix="page_"); bad = 0; PORT = 8437
def ck(n, ok, more=""):
    global bad; bad += not ok; print("%-96s %s%s" % (n, "right" if ok else "WRONG ", "" if ok else more), flush=True)
os.makedirs(T + "/bin"); open(T + "/bin/openFPGALoader", "w").write('#!/bin/sh\necho "stand-in: $*"; [ -s "$3" ] || exit 1; echo "Load SRAM: done"\n'); os.chmod(T + "/bin/openFPGALoader", 0o755)
S = subprocess.Popen([sys.executable, H + "/../page_v1.py", "--no-browser", "--port", str(PORT)], env=dict(os.environ, IMAGO_MADE=T + "/made", IMAGO_PORT_USE="8490", PATH=T + "/bin:" + os.environ["PATH"]), stdout=subprocess.PIPE, text=True); S.stdout.readline()
def ask(path, body=None, tok=None, host=None, **h):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60); h = {k.replace("_", "-"): v for k, v in h.items()}; h["Host"] = host or "127.0.0.1:%d" % PORT
    if tok: h["X-Imago"] = tok
    c.request("POST" if body is not None else "GET", path, None if body is None else body if isinstance(body, str) else json.dumps(body), h); r = c.getresponse(); t = r.read().decode(); return r.status, json.loads(t) if "json" in r.getheader("Content-Type") else t
def wait():
    while True:
        j = ask("/api/job", tok=K)[1]
        if not j["running"]: return j
        time.sleep(0.3)
try:
    st, page = ask("/"); K = re.search(r'TOKEN="([^"]+)"', page)[1]; ex = lambda n: json.load(open(H + "/../designs/%s.json" % n))
    ck("the page is there", st == 200 and "%TOKEN%" not in page)
    ck("without the secret nothing is told or started", ask("/api/start")[0] == 403 and ask("/api/build", dict(design=ex("two_lines")))[0] == 403 and ask("/api/check", {}, "wrong")[0] == 403)
    ck("another website is refused, by its name and by its origin", ask("/", host="evil.example")[0] == 403 and ask("/", host="evil.example:%d" % PORT)[0] == 403 and ask("/api/job", tok=K, Origin="http://evil.example")[0] == 403)
    ck("not reachable from the network", [l.split()[1] for l in open("/proc/net/tcp").readlines()[1:] if l.split()[1].endswith(":%04X" % PORT) and l.split()[3] == "0A"] == ["0100007F:%04X" % PORT])
    s = ask("/api/start", tok=K)[1]; ok = [c for c in s["cards"] if not c["no"]]; ck("%d cards, %d of them can take lines, each of the others says why" % (len(s["cards"]), len(ok)), len(ok) >= 75 and all(c["no"] is None or c["no"] for c in s["cards"]))
    odd = [c["id"] for c in s["cards"] if ask("/api/card/" + c["id"], tok=K)[0] != 200 or ask("/sheet/" + c["id"])[0] != 200]; ck("every card opens, and its data sheet", not odd, odd)
    odd = [c["id"] for c in ok if not (lambda r: r[0] == 200 and (r[1]["ok"] or r[1]["problems"]))(ask("/api/check", dict(design=dict(name="x", board=c["id"], lines=[dict(protocol="modbus", readings=[dict(address=1, register=0)])])), K))]; ck("every one that can take lines answers for a design", not odd, odd)
    ck("paths that are not there, or lead out", [ask(p, tok=K)[0] for p in ("/x", "/api/card/nothing-like-it", "/sheet/../../etc/passwd", "/api/card/..")] == [404] * 4)
    q = ask("/api/check", dict(design=ex("two_lines")), K)[1]; ck("a design is checked: size, wires, folder", q["ok"] and 15 < q["percent"] < 30 and len(q["wiring"]) == 2 and not q["folder"]["there"])
    for n, d, w in (("nothing", None, "not a list"), ("a number for a name", dict(ex("two_lines"), name=5), "name"), ("a name that leads out of the folder", dict(ex("two_lines"), name="../x"), "name"), ("a card that is none", dict(ex("two_lines"), board=["a"]), "not there"), ("lines that are none", dict(ex("two_lines"), lines="ab"), "lines"), ("a register that is missing", dict(name="x", board="tang-nano-20k", lines=[dict(protocol="modbus", readings=[dict(address=1)])]), "register")):
        r = ask("/api/check", dict(design=d), K); ck("said, not broken: " + n, r[0] == 200 and not r[1]["ok"] and w in " ".join(r[1]["problems"]), r)
    ck("load and test before the build are refused", ask("/api/load", dict(design=ex("boiler_room")), K)[0] == 409 and ask("/api/test", dict(design=ex("boiler_room")), K)[0] == 409 and not os.path.exists(T + "/made"))
    ck("a port that is no port is refused", ask("/api/make", dict(design=ex("two_modbus"), port="/dev/x; ls"), K)[0] == 409 and ask("/api/make", dict(design=ex("two_modbus"), port="/dev/../etc"), K)[0] == 409 and not os.path.exists(T + "/made/two_modbus"))
    r = ask("/api/make", dict(design=ex("boiler_room")), K); ck("the folder is made", r[0] == 200 and r[1]["folder"]["same"] and not r[1]["folder"]["built"], r)
    ck("the build begins; a second job is refused meanwhile", ask("/api/build", dict(design=ex("boiler_room")), K)[0] == 200 and ask("/api/build", dict(design=ex("two_lines")), K)[0] == 409 and not os.path.exists(T + "/made/two_lines"))
    ask("/api/stop", {}, K); j = wait(); time.sleep(0.3); ck("stopped when asked, with all it had started", j["stopped"] and not j["ok"] and subprocess.run(["pgrep", "-f", T + "/made"], capture_output=True).stdout == b"")
    ask("/api/build", dict(design=ex("boiler_room")), K); j = wait(); ck("built: %s" % next((l for l in j["out"] if "MHz" in l), "no"), j["ok"] and "made: out/boiler_room.fs" in j["out"][-1], j)
    d = ex("boiler_room"); d["lines"][0]["readings"][0]["name"] = "steam"; r = ask("/api/check", dict(design=d), K)[1]["folder"]; ck("another name for a reading: the build still holds, the folder is written again", r["built"] and not r["same"])
    ask("/api/load", dict(design=d), K); j = wait(); ck("loaded, by the command of the card", j["ok"] and "stand-in: -b tangnano20k out/boiler_room.fs" in j["out"][0] and "steam" in open(T + "/made/boiler_room/design.json").read(), j)
    r = ask("/api/test", dict(design=d, port="/dev/null"), K); j = wait(); ck("the test runs, and says when there is no board to hear", r[0] == 200 and not j["ok"] and j["out"], j)
    r = ask("/api/use", dict(design=d, play=True), K); c = http.client.HTTPConnection("127.0.0.1", 8490, timeout=9); c.request("GET", "/d/boiler_room/values"); v = json.loads(c.getresponse().read()); ck("page 2 starts from page 1, here with made-up values", r[0] == 200 and r[1]["on"] and "steam" in v and v["steam"]["played"], r)
    ask("/api/load", dict(design=d), K); wait(); u = ask("/api/job", tok=K)[1]["use"]; ck("loading leaves pages 2 and 3 running", u["on"] and u["url"].endswith("/d/boiler_room"), u)
    d["lines"][0]["readings"][0]["register"] = 77; ck("page 2 with the card wants a built design", ask("/api/use", dict(design=d), K)[0] == 409); r = ask("/api/check", dict(design=d), K)[1]["folder"]; ck("another register: must be built again, loading is refused", not r["built"] and ask("/api/load", dict(design=d), K)[0] == 409)
    os.makedirs(T + "/made/foreign"); open(T + "/made/foreign/letter.txt", "w").write("mine"); r = ask("/api/make", dict(design=dict(d, name="foreign")), K); ck("a folder it did not make is not touched", r[0] == 409 and os.listdir(T + "/made/foreign") == ["letter.txt"])
    ice = dict(name="ice", board="icebreaker", lines=d["lines"]); [l.pop("pins", 0) for l in ice["lines"]]; r = ask("/api/check", dict(design=ice), K)[1]; ck("a card that keeps what is loaded says so", r["ok"] and r["load"]["stays"], r)
    if "--browser" in sys.argv:
        from playwright.sync_api import sync_playwright
        P = sys.argv[sys.argv.index("--pictures") + 1] if "--pictures" in sys.argv else T
        with sync_playwright() as pw:
            B = pw.chromium.launch(executable_path=shutil.which("google-chrome"), args=["--no-sandbox"]); g = B.new_page(viewport=dict(width=1280, height=900)); err = []; g.on("pageerror", lambda e: err.append(str(e))); g.on("console", lambda m: m.type == "error" and err.append(m.text)); g.goto("http://127.0.0.1:%d/" % PORT)
            g.wait_for_selector("#cards button"); g.screenshot(path=P + "/1_empty.png"); g.fill("#find", "tang 20k"); g.screenshot(path=P + "/2_find.png"); g.locator("#cards button", has_text="Tang Nano 20K").first.click(); g.wait_for_selector("#chosen b")
            g.fill("#name", "Heat Pump"); g.locator("#name").blur(); ck("browser: a name is made fit: " + g.input_value("#name"), g.input_value("#name") == "heat_pump"); g.click("#addm"); g.click("text=Add a reading"); g.click("#addg"); g.wait_for_selector("#fit .state.ok")
            ck("browser: it fits, and the wiring is there", "Should fit" in g.inner_text("#fit") and g.locator("#wiring details").count() == 2)
            g.fill("[aria-label='reading 2: unit address']", "44"); g.wait_for_selector("#fit .bad"); ck("browser: a wrong address is said beside the line and in the panel", "1 to 16" in g.inner_text("#err0") and "1 to 16" in g.inner_text("#fit") and g.is_disabled("#build")); g.screenshot(path=P + "/3_wrong.png", full_page=True)
            g.fill("[aria-label='reading 2: unit address']", "2"); g.wait_for_selector("#fit .state.ok"); g.click("#lines summary >> nth=0"); g.screenshot(path=P + "/4_right.png", full_page=True); ck("browser: load is off before the build", g.is_disabled("#load"))
            g.click("#build"); g.wait_for_selector("#stop:visible"); g.wait_for_selector("#job.ok, #job.no", timeout=240000); ck("browser: " + g.inner_text("#job"), "Built" in g.inner_text("#job")); g.wait_for_selector("#load:enabled"); g.click("#load"); g.wait_for_selector("#job.ok:has-text('Loaded')"); g.screenshot(path=P + "/5_loaded.png", full_page=True)
            g.click("#usep"); g.wait_for_selector("#usay a"); h = B.new_page(); h.goto(g.locator("#usay a").first.get_attribute("href")); h.wait_for_selector(".now:not(.old)"); ck("browser: page 2 opens from it", h.is_visible("#played")); h.close(); g.screenshot(path=P + "/7_use.png", full_page=True)
            g.reload(); g.wait_for_selector("#fit .state.ok"); ck("browser: the form is still filled after loading the page again", g.input_value("#name") == "heat_pump" and g.locator(".line").count() == 2)
            g.select_option("#open", label=next(o for o in g.locator("#open option").all_inner_texts() if o.startswith("two_modbus"))); g.wait_for_selector("#fit dd:has-text('4800'), #fit dt:has-text('yard')"); ck("browser: the name goes with it", g.input_value("#name") == "two_modbus"); ck("browser: an example opens", g.locator(".line").count() == 2)
            g.select_option("#open", label=next(o for o in g.locator("#open option").all_inner_texts() if o.startswith("units_in_card"))); g.wait_for_selector("#fit dt:has-text('meters')"); g.wait_for_selector("#lines table"); ck("browser: a design made of blocks opens, fits and can be built", "pressure in atm" in g.inner_text("#lines") and "Should fit" in g.inner_text("#fit") and g.is_enabled("#build") and g.locator("#wiring details").count() == 2); g.screenshot(path=P + "/8_blocks.png", full_page=True)
            g.select_option("#open", label=next(o for o in g.locator("#open option").all_inner_texts() if o.startswith("two_modbus"))); g.wait_for_selector(".line >> nth=1")
            g.set_viewport_size(dict(width=390, height=844)); g.emulate_media(color_scheme="dark"); g.wait_for_timeout(300); wide = g.evaluate("document.documentElement.scrollWidth"); ck("browser: on a narrow screen nothing sticks out", wide <= 390, wide); g.screenshot(path=P + "/6_narrow.png", full_page=True); ck("browser: no errors", not err, err); B.close()
finally: S.terminate(); S.wait(10); shutil.rmtree(T, ignore_errors=True)
print("FRONT, PAGE 1", "FAIL" if bad else "PASS"); sys.exit(bad > 0)
