"""session_v2.py (bridges, picker, live): session_v1.py for a chip of joined wirefabs with lines: knows the way of every name through the wirefabs, and can send words straight into the entrance, to outs that have no line."""
import time
import session_v1 as S
from session_v1 import Refused, Trouble
class Model(S.M.Model):
    """the model with the S-Core on the way of some channels; 'went' keeps what went into it"""
    def __init__(s, st): import score_setup_v1 as SS; s.SS = SS; s.stk = st; s.state = {}; s.went = []; S.M.Model.__init__(s, st.d)
    def job(s, j, v): v, s.state[j] = s.SS.job(j, v, s.state.get(j, (0, 0))); return v
    def zero(s): S.M.Model.zero(s); s.last = s.went; s.went = []
    def burst(s, i, b):
        n = len(s.R); S.M.Model.burst(s, i, b)
        for k in range(n, len(s.R)):
            ch, v, q, o = s.R[k]; j = s.stk.job(ch); s.went.append(None if j is None else {"job": j, "value": v})
            if j is not None: s.R[k] = ch, s.job(j, v), q, o
class Session(S.Session):
    def __init__(s, st, link, keep=400): s.st = st; s.rich = hasattr(st, "jobs"); s.kept = {}; S.Session.__init__(s, st.d, link, keep); s.open = []; s.words = []; s.wn = 0; s.read_at = None
    def fresh(s):
        S.Session.fresh(s)
        if s.rich: s.m = Model(s.st)
    def keep_(s, name, v):
        """what the chip's memory must hold"""
        if s.rich and name in s.st.rows: L = s.kept.setdefault(name, []); L.append(v & 0xFFFFFF) if not L or L[-1] != v & 0xFFFFFF else None
    def send(s, i, b, info):
        n = S.Session.send(s, i, b, info)
        if s.rich:
            r = s.log[-1]; m = r["readings"]
            for q, w in zip(m, s.m.last):
                name = s.st.names[q["channel"]]
                if w: q["score"] = dict(w, name=s.short(s.st.inname[name]), title=s.title(w["job"])); s.keep_(s.st.inname[name], w["value"])
                s.keep_(name, q["raw"])
        return n
    @staticmethod
    def short(n): return "%d.%d" % tuple(n)
    @staticmethod
    def title(j): from gen_stack_v3 import JOBS; return JOBS[j]
    def way(s, g, c):
        """(stage, cell) of the out of a name, from the specification"""
        a = s.st.c["stages"][0]; cell = a["sinks"][g]; j = a["joints"].get(str(cell)); return [(0, cell)] if j is None else [(0, cell), (j, s.st.c["stages"][j]["sinks"][c])]
    def line_at(s, p): return next((i for i, m in enumerate(s.st.cells) if tuple(p) in m), None)
    def word(s, g, c, v):
        if not (0 <= g < 16 and 0 <= c < 16): raise Refused("group and channel are 0 to 15")
        if not -(1 << 23) <= v < 1 << 23: raise Refused("the value must fit into 24 bits: -8388608 to 8388607")
        w = s.way(g, c); l = s.line_at(w[-1])
        job = s.st.jobs.get(c) if s.rich and g == s.st.sgroup else None; want = v
        if s.rich and g == s.st.sgroup:
            if job is None: raise Refused("the S-Core has no job for channel %d" % c)
            if job[1]: raise Refused("the S-Core's answer to %d.%d goes to a line out as %d.%d. Send that one as a message of a line in" % ((g, c) + job[1]))
        if l is not None: raise Refused("%d.%d comes out at line out '%s'. Send that one as a message of a line in" % (g, c, s.d.outs[l].name))
        if len(s.open) >= 100: raise Refused("100 words are still on their way")
        s.wn += 1; r = {"id": s.wn, "group": g, "channel": c, "value": v, "way": w, "at": s.k.now(), "out": None, "ms": None, "state": "waiting", "want": want}; s.words.append(r); s.open.append(r); del s.words[:-60]
        s.keep_((g, c), v)
        if job: r["want"] = s.m.job(job[0], v); r["score"] = s.title(job[0])
        s.rest = False; s.good = 0; s.stale = True; s.k.word(c << 28 | g << 24 | v & 0xFFFFFF); s.touch(); return r["id"]
    def look(s):
        if not s.open: return
        for stage, cell, flags, w, t in s.k.words():
            v = w & 0xFFFFFF; v -= (v >> 23) << 24; r = next((r for r in s.open if (r["group"], r["channel"], r["want"]) == (w >> 24 & 15, w >> 28, v)), None)
            if r is None: s.wrong("the wirefabs gave out a word that was not sent: %08x" % w); continue
            s.open.remove(r); r.update(out=[stage, cell], ms=round(1000 * (s.k.now() - r["at"]), 2), state="not delivered" if flags & 1 else "arrived"); s.touch()
            if flags & 1: s.wrong("word %d.%d could not be delivered" % (r["group"], r["channel"]))
            elif (stage, cell) != ((len(s.st.c["stages"]), 0) if "score" in r else tuple(r["way"][-1])): s.wrong("word %d.%d came out at wirefab %d, out %d, not where it belongs" % (r["group"], r["channel"], stage + 1, cell))
    reading = None; drained = 0
    def read_memory(s):
        """asks for all that the chip's memory holds up to now; memory_step does it bit by bit"""
        if not s.rich: raise Refused("this design has no memory")
        s.reading = "wait"; s.touch()
    def memory_step(s):
        """called all the time: keeps the chip's memory from running full, and finishes a reading that was asked for"""
        if not s.rich or s.k.mem is None: return
        m = s.k.mem; now = time.monotonic()
        if s.reading is None:
            if s.k.name == "card" and now - s.drained > 0.3: s.drained = now; s.k.memory()
            return
        if s.reading == "wait":                                                  # what is still on its way is not in the memory yet: only at rest are the two comparable
            if s.rest: s.reading = m.status()["now"], now, {n: list(L) for n, L in s.kept.items()}
            return
        T, t0, kept = s.reading
        if any(m.fin.get(s.st.rows[n], -1) < T for n in kept):                   # a silent row is written out by itself in about 2 s of chip time
            if now - t0 > 180: s.reading = None; s.wrong("the memory did not bring all its rows"); return
            if not s.k.memory() and s.k.name != "card": s.k.clocks(50000)
            return
        s.reading = None; s.read_at = T; bad = 0
        for n, L in kept.items():
            G = s.changes(m.got.get(s.st.rows[n], [])); G = [v for t, v in G if t <= T]
            if G[:len(L)] != L: bad += 1; s.wrong("the memory's row of %s does not hold what went by: %d readings, %d expected" % (s.short(n), len(G), len(L)))
        s.mem_ok = not bad; s.touch()
    mem_ok = None
    @staticmethod
    def changes(G): return [x for i, x in enumerate(G) if i == 0 or G[i - 1][1] != x[1]]
    def memview(s):
        if not s.rich or s.k.mem is None: return None
        m = s.k.mem; back = {r: n for n, r in s.st.rows.items()}; sg = lambda v: v - ((v >> 23) << 24)
        rows = [{"row": r, "name": s.short(back[r]), "count": len(s.changes(G)), "last": [[t, sg(v)] for t, v in s.changes(G)[-8:]]} for r, G in sorted(m.got.items())]
        return {"rows": rows, "blocks": m.blocks, "at": s.read_at, "names": len(s.st.rows), "reading": s.reading is not None, "ok": s.mem_ok}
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
        if s.rich:
            back = {n: s.short(s.st.inname[n]) for n in s.st.inname}; i["inside"] = {str(k): back[n] for k, n in enumerate(s.st.names) if n in back}; i["memory"] = {s.short(n): r for n, r in s.st.rows.items()}
            for k, n in enumerate(s.st.names):
                if n in s.st.inname: i["ways"][str(k)] = [list(x) for x in s.way(*s.st.inname[n])] + ["score"] + [list(x) for x in s.way(*n)]
            if s.st.sgroup is not None: i["score"] = {"group": s.st.sgroup, "cell": s.st.scell, "jobs": [{"channel": c, "title": s.title(j), "answer": s.short(a) if a else None} for c, (j, a) in sorted(s.st.jobs.items())]}
        for l, m, (g, q) in zip(i["out"], s.st.cells, s.st.group): l["at"] = m; l["group"] = g; l["behind"] = m[0][0]
        return i
    def view(s, rev=0): v = S.Session.view(s, rev); v["words"] = s.words[-40:]; v["memory"] = s.memview(); return v
