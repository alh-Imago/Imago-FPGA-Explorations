#!/usr/bin/env python3
"""test_live_v3s.py [n]: the live session against the whole simulated chip wfstk3: joined wirefabs with an S-Core and an explorable memory.
1. n random wishes with words by hand in between, also through the S-Core. Every reading must come out as the model of the S-Core's jobs says. 2. The memory: every row must hold exactly what went by.
3. Planted faults the session must notice. 4. The local server with the wishes of the page."""
import http.client, json, os, random, shutil, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(prefix="live3s_"); os.environ["PICKER_DATA"] = D; sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import links_v2 as L, session_v2 as S, test_live_v1 as T, live_v3 as V, live_v2 as V2, channels_v1 as C, history_v1 as H
bad = 0
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-78s %s" % (name, "right" if ok else "WRONG " + str(more)[:600]), flush=True)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 24; st = L.stack(json.load(open(os.path.join(HERE, "../../wirefab-stack/builds/wfstk3/build/wfstk3.json"))))
k = L.SimLink(st, say=lambda t: print(t, flush=True), **({"exe": os.environ["LIVE_EXE"]} if "LIVE_EXE" in os.environ else {})); s = S.Session(st, k); s.connect(); r = random.Random(31)
free = [(g, c) for g in range(16) for c in range(16) if g != st.sgroup and s.line_at(s.way(g, c)[-1]) is None]; hand = [c for c, (j, a) in st.jobs.items() if a is None]; plain = s.send_value; W = []
def also(*a, **q):
    for _ in range(r.randrange(3)): W.append(s.word(*((st.sgroup, r.choice(hand)) if r.random() < .5 else r.choice(free)), r.choice([0, -1, (1 << 23) - 1, -(1 << 23), r.randrange(-9999, 9999)])))
    return plain(*a, **q)
s.send_value = also; t = time.time(); T.wishes(s, n, r); s.send_value = plain; c = s.count; T.rest(s)
sc = sum("score" in q for x in s.log for q in x["readings"]); ws = [w for w in s.words if "score" in w]
ck("%d messages, %d sent out, %d refused, %d readings by the S-Core" % (c["messages"], c["sent"], c["refused"], sc), sc and not s.errors and not T.books(s), s.errors[:3] or T.books(s))
ck("%d words by hand, %d through the S-Core: all came out" % (len(W), len(ws)), ws and all(w["state"] == "arrived" for w in s.words), [w for w in s.words if w["state"] != "arrived"][:2])
def refused(*a):
    try: s.word(*a); return False
    except S.Refused: return True
ck("words the S-Core has no job or no free answer for: refused", refused(st.sgroup, 9, 1) and refused(st.sgroup, 0, 1))
def readall():
    s.read_memory()
    while s.reading: s.tick(); s.memory_step()
readall(); m = s.memview(); ck("the memory: %d readings in %d rows, exactly what went by" % (sum(x["count"] for x in m["rows"]), len(m["rows"])), m["ok"] and not s.errors and len(m["rows"]) == len(s.kept), s.errors[:3])
def fault(name, change, act, want):
    real = k.words, k.read; change(real); act(); T.rest(s); k.words, k.read = real; e = [x["text"] for x in s.errors]; ck("fault: " + name, any(want in x for x in e), e); s.errors = []; s.b = [b""] * 4
def other(real): k.words = lambda: [(a, b, f, w ^ 1, t) for a, b, f, w, t in real[0]()]
fault("the S-Core's answer to the PC is off by one", other, lambda: s.word(st.sgroup, hand[0], 77), "not sent")
row = next(iter(s.kept)); s.kept[row].insert(0, 123456); readall(); ck("fault: the memory misses a reading", s.mem_ok is False and any("memory" in x["text"] for x in s.errors), s.errors); s.kept[row].pop(0); s.errors = []
was = {q: list(x) for q, x in s.kept.items()}; real = S.Model.job; S.Model.job = lambda q, j, v: real(q, j, v) + 1; plain(1, 7, "4321"); T.rest(s); S.Model.job = real; ck("fault: a reading the S-Core worked out differs from the job", bool(s.errors), "not noticed"); s.errors = []; s.b = [b""] * 4; last = s.log[-1]["readings"][0]; name = st.names[last["channel"]]; s.kept = was; s.keep_(st.inname[name], 4321); s.keep_(name, last["raw"] - 1)
ch = C.Channels(st.name, V2.defaults(st.d)); hist = H.History(st.name); hist.begin(k.name); hist.seen = s.n; R = V.Runner(s, ch, hist); h = V2.server(st.name, s.info(), ch, hist, R, 0, "page_v3.html", {"/steps": lambda: {}}); [threading.Thread(target=f, daemon=True).start() for f in (R.run, h.serve_forever)]
def ask(m, p, b=None): q = http.client.HTTPConnection("127.0.0.1", h.server_port, timeout=120); q.request(m, p, b, {"X-Live": "1"}); a = q.getresponse(); z = a.read(); q.close(); return a.status, z
do = lambda **o: json.loads(ask("POST", "/do", json.dumps(o))[1]); g = lambda p: json.loads(ask("GET", p)[1])
i = g("/info"); ck("the page and what it needs", ask("GET", "/")[0] == 200 and i["inside"] == {"4": "0.1", "6": "0.0", "7": "0.2"} and i["ways"]["4"] == [[0, 49], "score", [0, 94], [1, 27]] and len(i["memory"]) == 13 and i["score"]["cell"] == 49, i)
do(do="word", group=st.sgroup, channel=hand[0], value="-900"); do(do="value", line=1, unit=7, value="2500"); do(do="memory"); v = {}
for _ in range(3000):
    v = g("/view")
    if v["rest"] and not v["memory"]["reading"] and v["memory"]["at"]: break
    time.sleep(.1)
ck("a word and a message through the S-Core, and the memory read, by the page", v["words"][-1]["state"] == "arrived" and v["log"][-1]["readings"][0].get("score", {}).get("value") == 2500 and v["memory"]["ok"] and v["wrong"] == 0, (v["words"][-1], v["memory"], v.get("errors")))
h.shutdown(); R.stop = True; k.close(); shutil.rmtree(D); print("LIVE VIEW 3, S-CORE AND MEMORY %s (%.0f s)" % ("FAIL" if bad else "PASS", time.time() - t)); sys.exit(bad != 0)
