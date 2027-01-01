#!/usr/bin/env python3
"""page_v1.py [--port 8137] [--no-browser]: the front end, page 1, in the browser of this PC.

    python3 front/page_v1.py        opens http://127.0.0.1:8137 ; Ctrl-C ends it

Choose the card, say what is on its lines, see whether it fits and how to wire it, then make the folder, build, load, test.
It is a face on gen_lines_v2.py, which does the work: all that the page makes stands in front/made/NAME and can be built there by hand.
Only this PC can open it: it listens on 127.0.0.1 and starts nothing for a page of another website (address, origin and a secret made at each start are looked at). It runs only the scripts gen_lines_v2.py wrote.
"""
import glob, json, os, re, secrets, shutil, signal, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + "/../man", H + "/../bridges/builds/rw4/card"]
import add_v1, gen_lines_v2 as G, kit_v1, watch_v2 as W
M = G.man_v1; MADE = os.environ.get("IMAGO_MADE", H + "/made"); TOKEN = secrets.token_urlsafe(24); NAME = r"[a-z][a-z0-9_]{0,31}"
def cards():
    o = []; T = M.things(); lib = M.library()
    for k in list(T) + [k for k in lib if k not in T]:
        b = T.get(k) or M.load(lib[k])
        if b["kind"] != "fpga board": continue
        try: no = G.why_not(b)
        except Exception as e: no = "its file could not be read (%s)" % e                                  # one bad file of the user's own must not close the page
        o.append(dict(id=b["id"], name=b["name"], part=b["chip"].get("part", ""), maker=b["chip"].get("maker", ""), no=no, whose="yours" if b.get("own") else "gathered" if b.get("gathered") else "ours", tried=b["id"] == "tang-nano-20k"))
    return o
def one(k):
    b = M.card(k, None); free, seen = G.free_pins(b) if b.get("rows") else ([], {}); at = {p["pin"]: M.where(r, p) for r in b.get("rows", []) for p in r["pins"]}; c = M.role(b, "clock")
    return dict(id=b["id"], name=b["name"], part=b["chip"].get("part"), gathered=bool(b.get("gathered")), cautions=b.get("cautions", []), hold=b.get("hold"), clock=c and c["hz"], pins=[dict(pin=p, at=at.get(p, ""), seen=seen.get(p, "")) for p in free], no=G.why_not(b))
def sheet(k):
    b = M.card(k, None); s = kit_v1.C.one(b["id"]); return kit_v1.sheet(s, [])
def tools(b):
    """(what is missing for a build on this PC or None, what to add to the environment)"""
    f = b["pinfile"]["format"]; have = lambda *n: any(shutil.which(x) for x in n)
    if f in ("xdc", "qsf"):
        t = add_v1.tool_at(f == "qsf"); n = "Quartus" if f == "qsf" else "Vivado"
        if not t: return "%s was not found. Is it on a drive that is not mounted? Open that drive once in the file manager." % n, {}
        return None, {} if not t[0] else dict(PATH=t[1] + ":" + os.environ["PATH"]) if f == "qsf" else dict(VIVADO=t[1])
    need = [("yosys",)] + dict(cst=[("nextpnr-himbaechel", "nextpnr-himbaechel-gowin", "yowasp-nextpnr-himbaechel-gowin"), ("gowin_pack",)], pcf=[("nextpnr-ice40", "yowasp-nextpnr-ice40"), ("icepack",)], lpf=[("nextpnr-ecp5", "yowasp-nextpnr-ecp5"), ("ecppack",)])[f]
    miss = [n[0] for n in need if not have(*n)]; return ("not found on this PC: " + ", ".join(miss)) if miss else None, {}
def folder(X):
    """what stands in the design's folder now"""
    p = MADE + "/" + X["d"]["name"]; o = dict(path=os.path.relpath(p, os.path.dirname(H)), there=os.path.isdir(p) and bool(os.listdir(p)), same=False, built=False)
    try: old = json.load(open(p + "/design.json"))
    except (OSError, ValueError): return o
    o["same"] = old == json.loads(json.dumps(X["d"])); o["built"] = old.get("id") == X["d"]["id"] and os.path.exists(p + "/" + X["made"]); return o
def check(d):
    try: X = G.prepare(d)
    except G.No as e: return dict(ok=False, problems=str(e).split("\n"))
    b, t = X["b"], X["b"]["tools"]; load = "load.sh" in X["files"]; miss = tools(b)[0]
    return dict(ok=True, problems=[], design=X["d"], size=X["size"], percent=X["percent"], hz=X["hz"], wiring=[s.strip("\n") for s in re.split(r"\n=+\n", X["wiring"])], files=sorted(X["files"]) + ["design.json", "README.md", "WIRING.txt", "watch_v2.py", "rtl/", "esp32/"], folder=folder(X), missing=miss,
                load=dict(can=load, stays=load and "iceprog" in t["load"], how=t.get("load"), note=t.get("note", "")))
class Job:
    """one thing at a time: building, loading or watching"""
    def __init__(s): s.lock = threading.Lock(); s.p = None; s.out = []; s.what = s.name = None; s.t0 = s.t1 = 0; s.code = None; s.stopped = False; s.n = 0
    def start(s, what, name, cmd, cwd, env):
        with s.lock:
            if s.p and s.code is None: raise G.No("%s of %s is still running" % (s.what, s.name))
            s.n += 1; s.out = []; s.what, s.name, s.code, s.t0, s.t1, s.stopped = what, name, None, time.time(), 0, False
            s.p = subprocess.Popen(cmd, cwd=cwd, env=dict(os.environ, PYTHONUNBUFFERED="1", **env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        threading.Thread(target=s.read, args=(s.p, s.n), daemon=True).start()
    def read(s, p, n):
        for l in p.stdout:
            l = re.sub(r"\x1b\[[0-9;]*m", "", l.decode("utf-8", "replace")).rstrip("\n").split("\r")
            s.out.append(l[-1] or (l[-2] if len(l) > 1 else ""))                          # a progress bar writes over its own line
            if len(s.out) > 5000: s.out[100:200] = []
        c = p.wait(); s.t1 = time.time(); s.code = c
    def stop(s):
        with s.lock:
            if s.p and s.code is None:
                s.stopped = True
                try: os.killpg(s.p.pid, signal.SIGTERM)
                except ProcessLookupError: pass
    def say(s): return dict(n=s.n, what=s.what, name=s.name, running=bool(s.p) and s.code is None, ok=s.code == 0, stopped=s.stopped, secs=round((s.t1 or time.time()) - s.t0, 1) if s.p else 0, out=s.out[-400:])
JOB = Job()
class Use:
    """pages 2 and 3, as a program of its own; it ends with this one, or when the card's port is wanted for loading or testing"""
    def __init__(s): s.p = None; s.name = s.url = None; s.play = False
    def on(s): return s.p is not None and s.p.poll() is None
    def stop(s):
        if s.on(): s.p.terminate(); s.p.wait(10)
        s.p = None
    def start(s, q):
        X = G.prepare(q["design"]); f = folder(X); p = MADE + "/" + X["d"]["name"]; play = q.get("play") is True
        if not play and not f["built"]: raise G.No("this design is not built yet, or was changed since: build and load it first, or try page 2 with made-up values")
        if JOB.p and JOB.code is None and JOB.what != "build": raise G.No("%s of %s is still running" % (JOB.what, JOB.name))
        s.stop()
        if not f["same"]: G.make(q["design"], p)
        port = q.get("port") or ""; port = port if isinstance(port, str) and re.fullmatch(r"/dev/[\w./-]+", port) and ".." not in port else ""
        for n in range(PORT2, PORT2 + 10):
            s.p = subprocess.Popen([sys.executable, H + "/use_v1.py", "--no-browser", "--port", str(n)] + (["--play"] if play else []) + (["--serial", port] if port else []), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=sys.stderr, text=True, env=dict(os.environ, IMAGO_MADE=os.path.abspath(MADE))); l = s.p.stdout.readline(); m = re.search(r"http://\S+", l)
            if l.startswith("your pages are at") and m: s.name, s.url, s.play = X["d"]["name"], m[0], play; return s.say()
            s.p.wait(10)
            if "is taken" not in l: raise G.No("page 2 did not start: " + l)
        raise G.No("page 2 found no free port between %d and %d" % (PORT2, PORT2 + 9))
    def say(s): return dict(on=s.on(), name=s.name, url=s.url and s.url + "/d/" + s.name, all=s.url, play=s.play)
USE = Use(); PORT2 = int(os.environ.get("IMAGO_PORT2", 8138))
def run(what, q):
    X = G.prepare(q["design"]); f = folder(X); p = MADE + "/" + X["d"]["name"]
    if JOB.p and JOB.code is None: raise G.No("%s of %s is still running" % (JOB.what, JOB.name))
    if what in ("load", "test") and not f["built"]: raise G.No("this design is not built yet, or was changed since: build it first")
    if what == "load" and "load.sh" not in X["files"]: raise G.No("how this card is loaded is not known here: use the maker's tool")
    if what == "load" and "iceprog" in X["b"]["tools"]["load"] and q.get("stays") is not True: raise G.No("this card keeps what is loaded, and what is in it now is lost: tick the box first")
    miss, env = tools(X["b"])
    if what == "build" and miss: raise G.No(miss)
    port = q.get("port") or ""
    if not isinstance(port, str) or not re.fullmatch(r"(/dev/[\w./-]+)?", port) or ".." in port: raise G.No("that is no serial port")
    if what in ("load", "test"): USE.stop()                                               # the port has room for one
    if not f["same"]: G.make(q["design"], p)
    if what != "make": JOB.start(what, X["d"]["name"], dict(build=["bash", "build.sh"], load=["bash", "load.sh"], test=[sys.executable, "watch_v2.py", "test", "30"] + (["--port", port] if port else []))[what], p, env)
    return dict(folder=folder(X))
def saved():
    o = []
    for p in sorted(glob.glob(MADE + "/*/design.json")) + sorted(glob.glob(H + "/designs/*.json")):
        try: d = json.load(open(p))
        except (OSError, ValueError): continue
        if isinstance(d, dict) and isinstance(d.get("name"), str): o.append(dict(design=d, example=p.startswith(H + "/designs"), when=os.path.getmtime(p)))
    return o
def ports(q):
    X = G.prepare(q["design"]); return dict(ports=[dict(dev=d, text=t, mine=k == "card") for d, t, k in W.mine(X["d"], W.ports())])
class Page(BaseHTTPRequestHandler):
    server_version = "imago"; protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def send(s, code, body, kind="application/json"):
        b = body.encode() if isinstance(body, str) else json.dumps(body).encode(); s.send_response(code)
        for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")): s.send_header(k, v)
        s.end_headers(); s.wfile.write(b)
    def ours(s):
        """asked for by this PC's own page, not by another website that points here"""
        me = ["%s:%d" % (h, s.server.server_port) for h in ("127.0.0.1", "localhost")]; o = s.headers.get("Origin"); return s.headers.get("Host") in me and (o is None or o in ["http://" + m for m in me])
    def answer(s, f):
        try: r = f()
        except G.No as e: return s.send(409, dict(error=str(e)))
        except SystemExit as e: return s.send(404, dict(error=str(e)))
        except (BrokenPipeError, ConnectionResetError): raise
        except Exception as e:
            print("page_v1.py: %s: %s: %s" % (s.path, type(e).__name__, e), file=sys.stderr, flush=True); return s.send(500, dict(error="something went wrong in the program: %s: %s" % (type(e).__name__, e)))
        s.send(200, r, "text/html" if isinstance(r, str) else "application/json")
    def do_GET(s):
        if not s.ours(): return s.send(403, dict(error="only this PC's own page may ask"))
        p = unquote(urlsplit(s.path).path); m = re.fullmatch(r"/(sheet|api/card)/([a-zA-Z0-9_.-]+)", p)
        if p == "/": return s.answer(lambda: open(H + "/page_v1.html", encoding="utf-8").read().replace("%TOKEN%", TOKEN))
        if m and m[1] == "sheet": return s.answer(lambda: sheet(m[2]))
        if s.headers.get("X-Imago") != TOKEN: return s.send(403, dict(error="this page is from an earlier start of the program: load it again"))
        if m: return s.answer(lambda: one(m[2]))
        if p == "/api/start": return s.answer(lambda: dict(cards=cards(), bauds={k: list(v) for k, v in G.BAUDS.items()}, saved=saved()))
        if p == "/api/job": return s.answer(lambda: dict(JOB.say(), use=USE.say()))
        s.send(404, dict(error="not there"))
    def do_POST(s):
        try: n = int(s.headers.get("Content-Length", ""))
        except ValueError: n = -1
        if not s.ours() or not 0 <= n <= 200000 or s.headers.get("X-Imago") != TOKEN: s.close_connection = True; return s.send(403, dict(error="this page is from an earlier start of the program: load it again"))
        try: q = json.loads(s.rfile.read(n)); assert isinstance(q, dict)
        except (ValueError, AssertionError): return s.send(400, dict(error="not understood"))
        p = urlsplit(s.path).path
        if p == "/api/check": return s.answer(lambda: check(q.get("design")))
        if p == "/api/ports": return s.answer(lambda: ports(q))
        if p == "/api/use": return s.answer(lambda: USE.start(q))
        if p == "/api/stop": JOB.stop(); return s.send(200, JOB.say())
        if p in ("/api/make", "/api/build", "/api/load", "/api/test"): return s.answer(lambda: run(p[5:], q))
        s.send(404, dict(error="not there"))
def main(a):
    port = 8137
    if "--port" in a: i = a.index("--port"); port = int(a[i + 1]); del a[i:i + 2]
    quiet = "--no-browser" in a; a = [x for x in a if x != "--no-browser"]
    if a: print(__doc__); return 2
    try: S = ThreadingHTTPServer(("127.0.0.1", port), Page)
    except OSError: print("port %d is taken: is the page open already? Look at http://127.0.0.1:%d, or: python3 front/page_v1.py --port %d" % (port, port, port + 1)); return 1
    S.daemon_threads = True; u = "http://127.0.0.1:%d" % S.server_port; print("the page is at  %s   (this PC only; Ctrl-C ends it)" % u, flush=True)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    if not quiet: threading.Timer(0.4, webbrowser.open, [u]).start()
    try: S.serve_forever()
    except KeyboardInterrupt: print()
    JOB.stop(); USE.stop(); return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
