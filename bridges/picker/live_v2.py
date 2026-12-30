#!/usr/bin/env python3
"""live_v2.py SPEC.json [--card | --history] [--port 8765] [--no-browser]: the live view (live_v1.py) with a scale, unit and meaning for each channel, and with the history of all that was sent.
  without an option   the whole chip in simulation (needs Verilator 5 and a C++ compiler)
  --card              the design on the Kintex card, bitstream loaded:
      cd ~/Imago-Unicell-score/s-core
      nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/live_v2.py ~/Imago-FPGA-Explorations/bridges/picker/specs/NAME.json --card
  --history           only looks back: needs no card and no Verilator
It takes designs of all three generators; the simulated chip is made by the newest (gen_bridge_v3).
Scales and history are kept in ~/.imago-picker/data/DESIGN (or $PICKER_DATA). The page is only served to this computer (127.0.0.1). Stop with Ctrl-C."""
import http.server, json, os, sys, threading, time, urllib.parse, webbrowser
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import gen_bridge_v2 as V2, gen_bridge_v3 as G, session_v1 as S, links_v1 as L, live_v1 as V1, channels_v1 as C, history_v1 as H
def defaults(d): return {c: {"name": "%s %d" % (l.name, k), "step": "1" if not (l.f and l.f.places) else "0." + "0" * (l.f.places - 1) + "1"} for l in d.ins for k, c in enumerate((c for x, n, c in d.units if x is l), 1)}
class Runner(V1.Runner):
    """values from the page are real ones; the session gets them in the form of the protocol"""
    def __init__(s, session, channels, history): V1.Runner.__init__(s, session); s.ch = channels; s.h = history
    def channel(s, i, u): s.s.unit(i, u); return next(c for l, n, c in s.s.d.units if l.i == i and n == u)
    def act(s, c):
        c = dict(c)
        if c.get("do") in ("value", "repeat") and "value" in c and type(c.get("line")) is int and type(c.get("unit")) is int: c["value"] = S.shown(s.ch.scale(s.channel(c["line"], c["unit"])).whole(c["value"]), s.s.places_in[c["line"]])
        r = V1.Runner.act(s, c); s.h.look(s.s, s.ch); return r
    def repeats(s): V1.Runner.repeats(s); s.h.look(s.s, s.ch)
def act_bad(f):
    def g(s, c):
        try: return f(s, c)
        except C.Bad as e: raise S.Refused(str(e))
    return g
Runner.act = act_bad(Runner.act)
def server(name, info, ch, hist, runner, port, page="page_v2.html", more={}):
    page = open(os.path.join(HERE, "live", page), encoding="utf-8").read(); lock = runner.lock if runner else threading.Lock()
    class Hd(http.server.BaseHTTPRequestHandler):
        def log_message(s, *a): pass
        def out(s, code, b, kind="application/json", **hd):
            b = b if isinstance(b, bytes) else json.dumps(b).encode(); s.send_response(code)
            for k, v in [("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY")] + list(hd.items()): s.send_header(k.replace("_", "-"), v)
            s.end_headers(); s.wfile.write(b)
        def mine(s): return s.headers.get("Host", "") in ("127.0.0.1:%d" % s.server.server_port, "localhost:%d" % s.server.server_port)      # another web site must not reach the card through this browser
        def do_GET(s):
            if not s.mine(): return s.out(403, {"error": "not from here"})
            p = urllib.parse.urlsplit(s.path); q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
            if p.path == "/": return s.out(200, page.encode(), "text/html")
            if p.path == "/info": return s.out(200, dict(info, live=runner is not None))
            if p.path == "/view" and runner: v = runner.view(int(q["rev"]) if q.get("rev", "").isdigit() else 0); v["sheet"] = ch.table(); return s.out(200, v)
            if p.path in more: return s.out(200, more[p.path]())
            if p.path == "/sheet": return s.out(200, ch.table())
            if p.path in ("/history", "/moment", "/csv"):
                try:
                    T = lambda k: float(q[k]) if q.get(k) else None
                    if any(x is not None and not abs(x) < 1e12 for x in (T("t0"), T("t1"), T("t"))): raise ValueError
                    f = dict(link=q.get("link", ""), t0=T("t0"), t1=T("t1"), low=q.get("low") or None, high=q.get("high") or None)
                    with lock:
                        if p.path == "/moment": return s.out(200, hist.moment(T("t") or 0, q.get("link", "")))
                        c = int(q["channel"])
                        if p.path == "/history": return s.out(200, hist.find(c, **f))
                        return s.out(200, "".join(hist.csv(c, **f)).encode(), "text/csv", Content_Disposition='attachment; filename="%s_channel_%d.csv"' % (name, c))
                except C.Bad as e: return s.out(200, {"error": str(e)})
                except (ValueError, KeyError): return s.out(400, {"error": "not understood"})
            s.out(404, {"error": "no such page"})
        def do_POST(s):
            if not s.mine() or s.headers.get("X-Live") != "1": return s.out(403, {"error": "not from here"})
            try:
                n = int(s.headers.get("Content-Length", 0)); c = json.loads(s.rfile.read(n)) if 0 < n < 5000 else None
                if not isinstance(c, dict): raise ValueError
            except ValueError: return s.out(400, {"error": "not understood"})
            try:
                if c.get("do") == "sheet":
                    with lock: return s.out(200, {"sheet": ch.set(c.get("channel"), c)})
                if not runner: raise S.Refused("this page only looks back")
                s.out(200, runner.do(c))
            except (S.Refused, C.Bad) as e: s.out(200, {"error": str(e)})
            except S.Trouble as e: s.out(500, {"error": str(e)})
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), Hd)
class NoLink: name = "history only"; now = staticmethod(lambda: 0.0)
def main():
    a = sys.argv[1:]; port = 8765
    if "--port" in a: k = a.index("--port"); port = int(a[k + 1]); del a[k:k + 2]
    f = [x for x in a if x[0] != "-"]
    if len(f) != 1 or set(a) - set(f) - {"--card", "--history", "--no-browser"}: print(__doc__); return 2
    link = None; r = t = None
    try:
        d = G.Design(json.load(open(f[0]))); ch = C.Channels(d.name, defaults(d)); hist = H.History(d.name)
        if "--history" in a: s = S.Session(d, NoLink)
        else: link = L.CardLink(d) if "--card" in a else L.SimLink(d, say=print); s = S.Session(d, link); s.marks.append(V2.Design(d.spec).mark); s.connect(); hist.begin(link.name); r = Runner(s, ch, hist)
        h = server(d.name, s.info(), ch, hist, r, port)
    except (G.Wrong, L.NoLink, S.Trouble, C.Bad, OSError, ValueError) as e:
        print("FAIL: %s" % e)
        if link: link.close()
        return 1
    if r: t = threading.Thread(target=r.run, daemon=True); t.start()
    u = "http://127.0.0.1:%d/" % h.server_port; print("design '%s' (%s): open %s   stop with Ctrl-C" % (d.name, s.k.name, u), flush=True)
    if "--no-browser" not in a: webbrowser.open(u)
    try: h.serve_forever()
    except KeyboardInterrupt: print()
    if r: r.stop = True; t.join(5); hist.look(s, ch)
    hist.close()
    if link: link.close(); c = s.count; print("%d messages sent in, %d sent out, %d refused, %d dropped, %d differences from what was expected. History: %s" % (c["messages"], c["sent"], c["refused"], c["dropped"], len(s.errors), hist.file))
    return bool(s.errors)
if __name__ == "__main__": sys.exit(main())
