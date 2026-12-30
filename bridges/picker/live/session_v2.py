"""session_v2.py (bridges, picker, live): session_v1.py for a chip of joined wirefabs with lines: knows the way of every name through the wirefabs, and can send words straight into the entrance, to outs that have no line."""
import session_v1 as S
from session_v1 import Refused, Trouble
class Session(S.Session):
    def __init__(s, st, link, keep=400): S.Session.__init__(s, st.d, link, keep); s.st = st; s.open = []; s.words = []; s.wn = 0
    def way(s, g, c):
        """(stage, cell) of the out of a name, from the specification"""
        a = s.st.c["stages"][0]; cell = a["sinks"][g]; j = a["joints"].get(str(cell)); return [(0, cell)] if j is None else [(0, cell), (j, s.st.c["stages"][j]["sinks"][c])]
    def line_at(s, p): return next((i for i, m in enumerate(s.st.cells) if tuple(p) in m), None)
    def word(s, g, c, v):
        if not (0 <= g < 16 and 0 <= c < 16): raise Refused("group and channel are 0 to 15")
        if not -(1 << 23) <= v < 1 << 23: raise Refused("the value must fit into 24 bits: -8388608 to 8388607")
        w = s.way(g, c); l = s.line_at(w[-1])
        if l is not None: raise Refused("%d.%d comes out at line out '%s'. Send that one as a message of a line in" % (g, c, s.d.outs[l].name))
        if len(s.open) >= 100: raise Refused("100 words are still on their way")
        s.wn += 1; r = {"id": s.wn, "group": g, "channel": c, "value": v, "way": w, "at": s.k.now(), "out": None, "ms": None, "state": "waiting"}; s.words.append(r); s.open.append(r); del s.words[:-60]
        s.rest = False; s.good = 0; s.stale = True; s.k.word(c << 28 | g << 24 | v & 0xFFFFFF); s.touch(); return r["id"]
    def look(s):
        if not s.open: return
        for stage, cell, flags, w, t in s.k.words():
            v = w & 0xFFFFFF; v -= (v >> 23) << 24; r = next((r for r in s.open if (r["group"], r["channel"], r["value"]) == (w >> 24 & 15, w >> 28, v)), None)
            if r is None: s.wrong("the wirefabs gave out a word that was not sent: %08x" % w); continue
            s.open.remove(r); r.update(out=[stage, cell], ms=round(1000 * (s.k.now() - r["at"]), 2), state="not delivered" if flags & 1 else "arrived"); s.touch()
            if flags & 1: s.wrong("word %d.%d could not be delivered" % (r["group"], r["channel"]))
            elif (stage, cell) != tuple(r["way"][-1]): s.wrong("word %d.%d came out at wirefab %d, out %d, not where it belongs" % (r["group"], r["channel"], stage + 1, cell))
    def tick(s): s.look(); return S.Session.tick(s)
    def settle(s):
        for _ in range(50):
            if not s.open: break
            s.look()
        for r in s.open: r["state"] = "MISSING"; s.wrong("word %d.%d went in and never came out" % (r["group"], r["channel"]))
        s.open = []; S.Session.settle(s)
    def info(s):
        i = S.Session.info(s); c = s.st.c; names = {str(k): "%d.%d" % n for k, n in enumerate(s.st.names)}
        i.update(name=s.st.name, names=names, ways={str(k): s.way(*n) for k, n in enumerate(s.st.names)}, stages=[{"w": x["w"], "h": x["h"], "sinks": x["sinks"], "joints": x.get("joints", {})} for x in c["stages"]])
        for l, m, (g, q) in zip(i["out"], s.st.cells, s.st.group): l["at"] = m; l["group"] = g; l["behind"] = m[0][0]
        return i
    def view(s, rev=0): v = S.Session.view(s, rev); v["words"] = s.words[-40:]; return v
