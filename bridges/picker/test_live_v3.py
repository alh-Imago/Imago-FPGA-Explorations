#!/usr/bin/env python3
"""test_live_v3.py [n]: the live session (live/session_v2.py, links_v2.py) against the whole simulated chip of joined wirefabs with lines (wfstk2).
1. n random wishes: values, damaged and cut messages, own bytes, lines out stopped, and words by hand to all kinds of outs, mixed. Every reading and every word must arrive or be explained; nothing may differ.
2. A link that swallows or changes something: the session must notice.
3. The local server with the wishes of the new page. 4. Settings go in under the names of the chip."""
import http.client, json, os, random, shutil, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(prefix="live3_"); os.environ["PICKER_DATA"] = D; sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import links_v2 as L, session_v2 as S, session_v1 as S1, test_live_v1 as T, live_v3 as V, live_v2 as V2, channels_v1 as C, history_v1 as H
bad = 0
def ck(name, ok, more=""):
    global bad; bad += not ok; print("%-72s %s" % (name, "right" if ok else "WRONG " + str(more)[:500]), flush=True)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40; spec = os.path.join(HERE, "../../wirefab-stack/builds/wfstk2/build/wfstk2.json"); st = L.S2.Stack(json.load(open(spec))); k = L.SimLink(st, say=lambda t: print(t, flush=True)); s = S.Session(st, k); s.connect(); r = random.Random(3)
free = [(g, c) for g in range(16) for c in range(16) if s.line_at(s.way(g, c)[-1]) is None]; plain = s.send_value; W = []
def also(*a, **q):                                                               # words by hand in between
    for _ in range(r.randrange(3)): W.append(s.word(*r.choice(free), r.choice([0, -1, 7, (1 << 23) - 1, -(1 << 23), r.randrange(-9999, 9999)])))
    return plain(*a, **q)
s.send_value = also; t = time.time(); T.wishes(s, n, r); s.send_value = plain; c = s.count
ck("%d messages, %d sent out, %d refused, %d dropped, %d words by hand" % (c["messages"], c["sent"], c["refused"], c["dropped"], len(W)), not s.errors and not T.books(s), s.errors[:3] or T.books(s)); ck("every word by hand arrived where it belongs", W and all(x["state"] == "arrived" and tuple(x["out"]) == x["way"][-1] for x in s.words)); ck("some readings were dropped, each with a reason", c["dropped"] > 0)
def refused(*a):
    try: s.word(*a); return False
    except S.Refused: return True
ck("words that can not be: refused", all(refused(*a) for a in ((16, 0, 1), (0, -1, 1), (0, 0, 1 << 23), (3, 0, 1), (15, 0, 1), (15, 9, 1))))
def fault(name, change, act, want):
    real = k.words, k.read; change(real); act(); T.rest(s); k.words, k.read = real; e = [x["text"] for x in s.errors]; ck("fault: " + name, any(want in x for x in e), e); s.errors = []; s.b = [b""] * 4
def eat(real): k.words = lambda: real[0]() and []
def other(real): k.words = lambda: [(a, b, f, w ^ 1, t) for a, b, f, w, t in real[0]()]
def moved(real): k.words = lambda: [(a, b + 2, f, w, t) for a, b, f, w, t in real[0]()]
def byte(real): q = [0]; k.read = lambda: b"".join(bytes([x[0], x[1] ^ (x[0] == 97)]) for x in zip(*[iter(real[1]())] * 2))
fault("a word is swallowed", eat, lambda: s.word(1, 1, 5), "never came out"); fault("a word is changed", other, lambda: s.word(1, 1, 5), "not sent"); fault("a word comes out elsewhere", moved, lambda: s.word(1, 1, 5), "not where it belongs"); fault("bytes of a line are changed", byte, lambda: s.send_value(0, 0, "55"), "message")
ch = C.Channels(st.name, V2.defaults(st.d)); hist = H.History(st.name); hist.begin(k.name); hist.seen = s.n; R = V.Runner(s, ch, hist); h = V2.server(st.name, s.info(), ch, hist, R, 0, "page_v3.html", {"/steps": lambda: V.advice(st, spec)}); [threading.Thread(target=f, daemon=True).start() for f in (R.run, h.serve_forever)]
def ask(m, p, b=None): q = http.client.HTTPConnection("127.0.0.1", h.server_port, timeout=60); q.request(m, p, b, {"X-Live": "1"}); a = q.getresponse(); z = a.read(); q.close(); return a.status, z
do = lambda **o: json.loads(ask("POST", "/do", json.dumps(o))[1]); g = lambda p: json.loads(ask("GET", p)[1])
i = g("/info"); ck("the page and what it needs", ask("GET", "/")[0] == 200 and i["names"]["1"] == "15.0" and i["ways"]["1"] == [[0, 94], [1, 25]] and len(i["stages"]) == 2 and i["out"][0]["behind"] == 0 and i["out"][2]["behind"] == 1, i); x = g("/steps"); ck("the steps", [q["step"] for q in x["steps"]] == ["described", "simulated", "timing", "on the card"] and "builder_v1.py" in x["commands"], x)
b = len(s.words); do(do="word", group=0, channel=2, value="-8"); do(do="value", line=0, unit=1, value="4321"); do(do="sheet", channel=1, name="Boiler", unit="bar", step="0.1")
for _ in range(400):
    v = g("/view")
    if v["rest"]: break
    time.sleep(.1)
ck("a word and a message through the page", v["words"][-1]["state"] == "arrived" and v["wrong"] == 0 and v["log"][-1]["readings"][0]["outs"][0]["state"] == "sent", v["words"][-1]); time.sleep(.3); hh = g("/history?channel=1"); ck("in the history, with the way it took", hh["rows"][0]["whole"] == 4321 and hh["rows"][0]["fate"][0]["line"] == "plant", hh["rows"][:1])
ck("senseless wishes refused", all("error" in do(**o) for o in (dict(do="word"), dict(do="word", group=0, channel=0, value="x"), dict(do="word", group="0", channel=0, value="1"), dict(do="word", group=3, channel=0, value="1"), dict(do="word", group=0, channel=0, value="1e3"), dict(do="word", group=True, channel=0, value="1"))))
R.stop = True; h.shutdown(); time.sleep(.3); k.close(); shutil.rmtree(D); print("LIVE VIEW 3 %s (%.0f s)" % ("FAIL" if bad else "PASS", time.time() - t)); sys.exit(bad != 0)
