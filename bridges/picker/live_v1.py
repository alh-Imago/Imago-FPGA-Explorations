#!/usr/bin/env python3
"""live_v1.py SPEC.json [--card] [--port 8765] [--no-browser]: opens a page in the browser from which messages are sent into a generated design and what comes out is shown, with details.
  without --card   the same whole chip in simulation (needs Verilator 5 and a C++ compiler). Simulated time runs slower than real time, and stands still while nothing happens
  with --card      the design on the Kintex card, bitstream loaded:
      cd ~/Imago-Unicell-score/s-core
      nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/live_v1.py ~/Imago-FPGA-Explorations/bridges/picker/specs/NAME.json --card
The page is only served to this computer (127.0.0.1). Stop with Ctrl-C. The PC plays the outside lines through the test player in the chip; it does not listen to real wires."""
import http.server, json, os, queue, random, sys, threading, time, webbrowser
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import gen_bridge_v2 as G, session_v1 as S, links_v1 as L
class Runner:
    """the only one that touches the link; the page's wishes come in through a queue"""
    def __init__(s, session): s.s = session; s.q = queue.Queue(); s.lock = threading.Lock(); s.auto = {}; s.stop = False; s.dead = ""
    def do(s, c):
        if s.dead: raise S.Trouble(s.dead)
        r = queue.Queue(); s.q.put((c, r))
        for _ in range(60):
            try: x = r.get(timeout=0.5); break
            except queue.Empty:
                if s.dead: raise S.Trouble(s.dead)
        else: raise S.Trouble("no answer")
        if isinstance(x, Exception): raise x
        return x
    def act(s, c):
        k = c.get("do"); i = c.get("line"); I = lambda x: x if type(x) is int else (_ for _ in ()).throw(S.Refused("a number is missing"))
        if k == "value":
            if c.get("how", "") not in ("", "damaged", "short"): raise S.Refused("unknown kind of message")
            return {"id": s.s.send_value(I(i), I(c.get("unit")), c.get("value", ""), c.get("how", ""))}
        if k == "raw":
            try: b = bytes.fromhex(str(c.get("hex", "")))
            except ValueError: raise S.Refused("bytes are written as pairs of 0-9 and a-f, like 11 03 02")
            return {"id": s.s.send_raw(I(i), b)}
        if k == "hold": s.s.hold(I(i), bool(c.get("on"))); return {}
        if k == "repeat":
            u = I(i), I(c.get("unit")); s.s.unit(*u); ms = c.get("ms") or 0
            if not ms: s.auto.pop(u, None); return {}
            if not 20 <= I(ms) <= 60000: raise S.Refused("20 to 60000 ms")
            s.auto[u] = [s.s.k.now(), ms / 1000, s.s.value(i, c.get("value", ""))]; return {}
        raise S.Refused("unknown wish")
    def repeats(s):
        for (i, u), a in list(s.auto.items()):
            if s.s.k.now() < a[0]: continue
            a[0] = s.s.k.now() + a[1]; a[2] += random.randint(-20, 20)
            try: s.s.send_value(i, u, S.shown(a[2], s.s.places_in[i]))
            except S.Refused: pass                                                # the line is still busy, or the value ran out of its range: the next one
    def run(s):
        sim = s.s.k.name != "card"
        try:
            while not s.stop:
                with s.lock:
                    while True:
                        try: c, r = s.q.get_nowait()
                        except queue.Empty: break
                        try: r.put(s.act(c))
                        except S.Refused as e: r.put(e)
                        except Exception as e: r.put(S.Trouble("the link was lost: %s" % e)); raise      # whoever asked gets an answer, also when the link goes at this very moment
                    s.repeats(); busy = not s.s.rest and s.s.tick()
                    if not busy and (s.auto or not sim): s.s.pairs()              # keeps simulated time going, and notices when the card goes away
                time.sleep(0.001 if busy or (s.auto and sim) else 0.03)
        except Exception as e: s.dead = "%s: %s" % (type(e).__name__, e); s.s.status = "the link was lost. " + s.dead; s.s.rev += 1; print(s.s.status, flush=True)
        finally:
            while not s.q.empty(): s.q.get()[1].put(S.Trouble(s.dead or "stopped"))
    def view(s, rev):
        with s.lock: v = s.s.view(rev); v["auto"] = [[i, u, round(a[1] * 1000)] for (i, u), a in s.auto.items()]; return v
def server(runner, port):
    page = open(os.path.join(HERE, "live", "page_v1.html"), encoding="utf-8").read(); info = runner.s.info()
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(s, *a): pass
        def out(s, code, b, kind="application/json"):
            b = b if isinstance(b, bytes) else json.dumps(b).encode(); s.send_response(code)
            for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY")): s.send_header(k, v)
            s.end_headers(); s.wfile.write(b)
        def mine(s): return s.headers.get("Host", "") in ("127.0.0.1:%d" % s.server.server_port, "localhost:%d" % s.server.server_port)      # another web site must not reach the card through this browser
        def do_GET(s):
            if not s.mine(): return s.out(403, {"error": "not from here"})
            p, _, q = s.path.partition("?")
            if p == "/": return s.out(200, page.encode(), "text/html")
            if p == "/info": return s.out(200, info)
            if p == "/view": return s.out(200, runner.view(int(q[4:]) if q.startswith("rev=") and q[4:].isdigit() else 0))
            s.out(404, {"error": "no such page"})
        def do_POST(s):
            if not s.mine() or s.headers.get("X-Live") != "1": return s.out(403, {"error": "not from here"})
            try:
                n = int(s.headers.get("Content-Length", 0)); c = json.loads(s.rfile.read(n)) if 0 < n < 5000 else None
                if not isinstance(c, dict): raise ValueError
            except ValueError: return s.out(400, {"error": "not understood"})
            try: s.out(200, runner.do(c))
            except S.Refused as e: s.out(200, {"error": str(e)})
            except S.Trouble as e: s.out(500, {"error": str(e)})
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
def main():
    a = sys.argv[1:]; port = 8765
    if "--port" in a: k = a.index("--port"); port = int(a[k + 1]); del a[k:k + 2]
    f = [x for x in a if x[0] != "-"]
    if len(f) != 1: print(__doc__); return 2
    link = None
    try:
        d = G.Design(json.load(open(f[0]))); link = L.CardLink(d) if "--card" in a else L.SimLink(d, say=print); s = S.Session(d, link); s.connect(); r = Runner(s); h = server(r, port)
    except (G.Wrong, L.NoLink, S.Trouble, OSError) as e:
        print("FAIL: %s" % e); 
        if link: link.close()
        return 1
    t = threading.Thread(target=r.run, daemon=True); t.start(); u = "http://127.0.0.1:%d/" % h.server_port; print("design '%s' (%s): open %s   stop with Ctrl-C" % (d.name, link.name, u), flush=True)
    if "--no-browser" not in a: webbrowser.open(u)
    try: h.serve_forever()
    except KeyboardInterrupt: print()
    r.stop = True; t.join(5); link.close(); c = s.count; print("%d messages sent in, %d sent out, %d refused, %d dropped, %d differences from what was expected" % (c["messages"], c["sent"], c["refused"], c["dropped"], len(s.errors))); return bool(s.errors)
if __name__ == "__main__": sys.exit(main())
