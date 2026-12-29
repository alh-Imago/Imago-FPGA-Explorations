#!/usr/bin/env python3
"""test_live_v1.py [n]: the live view's session (live/session_v1.py) against whole simulated chips.
1. Every design in specs/: n random wishes (values, damaged and cut messages, own bytes, lines out stopped and released), after which every reading must be sent or explained and nothing may differ.
2. The same with a bitstream of the first generator (workshop_gateway as it ran on the card).
3. Chips with a planted fault: the session must notice, but for the three in BLIND, which it can not see; test_design_v2.py finds those.
4. The local server: wishes that make no sense, and pages from elsewhere, are refused."""
import http.client, json, os, random, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import gen_bridge_v1 as G1, gen_bridge_v2 as G, links_v1 as L, session_v1 as S, test_design_v2 as T, picker_model_v2 as M, live_v1 as V
spec = lambda n: json.load(open(os.path.join(HERE, "specs", n + ".json")))
BLIND = {"the settings are not written at power-up": "it sends all settings itself when it connects", "a setting is missing": "it sends all settings itself when it connects", "only the newest: never": "an older reading that is sent, not replaced, is no error in its account"}
def rest(s, t=120):
    t0 = time.monotonic()
    while s.tick():
        if time.monotonic() - t0 > t: raise S.Trouble("it does not come to rest")
def wishes(s, n, r):
    d = s.d; refused = 0
    for q in range(n):
        i = r.randrange(len(d.ins)); u = r.choice([x for l, x, c in d.units if l.i == i]); k = r.random()
        try:
            v = r.choice([r.randrange(-99, 99), r.randrange(-30000, 30000), r.randrange(-1 << 23, 1 << 23), 0, (1 << 23) - 1, 5, 5, 5])
            if k < .7: s.send_value(i, u, S.shown(v, s.places_in[i]), r.choice(["", "", "", "", "damaged", "short"]))
            elif k < .8: s.send_raw(i, bytes(r.randrange(256) for _ in range(r.randrange(1, 30))))
            elif k < .9: b = b"".join(s.m.good(i, u, r.randrange(0, 200)) for _ in range(2)); s.send_raw(i, b[:64])
            else: s.hold(r.randrange(len(d.outs)), r.random() < .5)
        except S.Refused: refused += 1
        if r.random() < .5: [s.tick() for _ in range(r.randrange(60))]
        if r.random() < .15: [s.hold(j, False) for j in range(len(d.outs))]; rest(s)
    [s.hold(j, False) for j in range(len(d.outs))]; rest(s)
    for j in range(len(d.outs)): s.hold(j, True)                                 # and once for certain: lines out stopped for longer than the longest wait, so that readings are dropped
    for v in (7, 8, 9):
        for l in d.ins:
            try: s.send_value(l.i, next(x for k, x, c in d.units if k is l), S.shown(v, s.places_in[l.i]))
            except S.Refused: refused += 1
        t = s.k.now()
        while s.k.now() - t < .05: s.tick()
    t = s.k.now(); w = 1.3 * d.wait * 256 / d.clock
    while s.k.now() - t < w: s.tick()
    [s.hold(j, False) for j in range(len(d.outs))]; rest(s); return refused
def books(s):
    """counted again from the log, without the session's own sums"""
    o = [x for m in s.log for q in m["readings"] for x in q["outs"]]
    if any(not m["done"] or m["left"] for m in s.log): return "a message is not finished"
    if any(x["state"] not in ("sent",) + tuple(S.STATE.values()) for x in o): return "a reading without a fate"
    if any(not y["seen"] for m in s.log for y in m["refused"]): return "a refusal not seen"
    if len(s.log) == s.count["messages"] and (sum(x["state"] == "sent" for x in o), sum(x["state"] == S.STATE["N"] for x in o)) != (s.count["sent"], s.count["too big"]): return "the sums are wrong"
    for m in s.log:
        for q in m["readings"]:
            for x in q["outs"]:
                if x["state"] == "sent" and x["at"] <= m["at"]: return "it arrived before it was sent"
    return ""
def one(name, d, chip, n, seed, texts=None):
    k = L.SimLink(chip, texts); s = S.Session(d, k)
    try:
        s.connect(); w = wishes(s, n, random.Random(seed)); e = "; ".join(x["text"] for x in s.errors[:3]) or books(s)
    except S.Trouble as x: e = str(x)
    finally: k.close()
    return e, s
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 150; bad = 0; say = lambda *a: print(*a, flush=True)
    names = sorted(f[:-5] for f in os.listdir(os.path.join(HERE, "specs")) if f.endswith(".json"))
    for i, x in enumerate(names):
        d = G.Design(spec(x)); e, s = one(x, d, d, n, i); c = s.count; bad += bool(e); say("%-18s %d messages, %d sent out, %d refused, %d dropped, %d too big, %d differences: %s" % (x, c["messages"], c["sent"], c["refused"], c["dropped"], c["too big"], len(s.errors), e or "right"))
    d = G.Design(spec("workshop_gateway")); e, s = one("v1", d, G1.Design(spec("workshop_gateway")), n, 9); bad += bool(e); say("workshop_gateway as made by the first generator: %d messages, %d sent out: %s" % (s.count["messages"], s.count["sent"], e or "right"))
    d = G.Design(spec("tank_yard")); b = "tank_yard_bridge.v"; t = d.bridge()
    for name, x, y in T.faults(t, False, False): e, s = one(name, d, d, 60, 3, {b: t.replace(x, y)}); bad += bool(e) == (name in BLIND); say("fault: %-44s %s" % (name, "noticed: " + e[:110] if e else "not seen, as known: " + BLIND[name] if name in BLIND else "NOT NOTICED"))
    d2 = G.Design(dict(spec("tank_yard"), slots=5)); e, s = one("other design", d, d2, 1, 1); bad += "this is not the design" not in e; say("another design in the chip: %s" % e[:60])
    k = L.SimLink(d); s = S.Session(d, k); s.connect(); r = V.Runner(s); h = V.server(r, 0); threading.Thread(target=r.run, daemon=True).start(); threading.Thread(target=h.serve_forever, daemon=True).start(); p = h.server_port
    def http_(m, path, body=None, **hd):
        c = http.client.HTTPConnection("127.0.0.1", p, timeout=30); H = {"Host": "127.0.0.1:%d" % p}; H.update({a.replace("_", "-"): b for a, b in hd.items()}); c.request(m, path, body, H); q = c.getresponse(); z = q.read(); c.close(); return q.status, z
    do = lambda o: json.loads(http_("POST", "/do", json.dumps(o), X_Live="1")[1])
    C = [("page", http_("GET", "/")[0] == 200), ("send", do({"do": "value", "line": 0, "unit": 0, "value": "3.25"}).get("id") == 1), ("page from elsewhere", http_("GET", "/info", Host="evil.example")[0] == 403), ("wish from elsewhere", http_("POST", "/do", "{}")[0] == 403), ("no file is served", http_("GET", "/../live_v1.py")[0] == 404)]
    C += [("refused: %r" % o, "error" in do(o)) for o in ({"do": "value", "line": 0, "unit": 0, "value": "3.255"}, {"do": "value", "line": 0, "unit": 0, "value": "nan"}, {"do": "value", "line": 0, "unit": 0, "value": "x"}, {"do": "value", "line": 7, "unit": 0, "value": "1"}, {"do": "value", "line": 0, "unit": 9, "value": "1"}, {"do": "value", "line": 0, "unit": 0, "value": "99999999"}, {"do": "raw", "line": 0, "hex": "zz"}, {"do": "raw", "line": 0, "hex": ""}, {"do": "raw", "line": 0, "hex": "00" * 65}, {"do": "raw", "line": -1, "hex": "00"}, {"do": "hold", "line": 5, "on": True}, {"do": "value"}, {"do": "boom"}, {})]
    do({"do": "repeat", "line": 1, "unit": 0, "value": "40", "ms": 100}); time.sleep(4); do({"do": "repeat", "line": 1, "unit": 0, "ms": 0}); time.sleep(4); v = json.loads(http_("GET", "/view?rev=0")[1])
    C += [("repeat", v["count"]["messages"] > 3), ("the page's account", v["wrong"] == 0 and v["rest"] and v["log"][0]["readings"][0]["outs"][0]["state"] == "sent")]
    k.p.kill(); time.sleep(.3); do({"do": "value", "line": 0, "unit": 0, "value": "1"}); time.sleep(.5); C.append(("a lost link is shown", "lost" in json.loads(http_("GET", "/view")[1])["status"])); r.stop = True; h.shutdown()
    for name, ok in C:
        if not ok: bad += 1; say("server: %s: WRONG" % name)
    say("server: %d of %d checks right" % (sum(o for _, o in C), len(C))); say("LIVE VIEW %s" % ("FAIL" if bad else "PASS")); return bad != 0
if __name__ == "__main__": sys.exit(main())
