"""history_v1.py (bridges, picker, live): every message of the live view and what became of it, kept on disk: ~/.imago-picker/data/DESIGN/history.sqlite. It is only added to.
Whole numbers are stored as they were in the design, each with the scale that held at the time. Runs of the simulated chip and of the card are kept apart ('link').
A message is written when it is sent and completed when its fate is known, so nothing is missing after a crash but the last second."""
import json, os, sqlite3, time
from channels_v1 import DATA, Scale
KEYS = ("name", "unit", "step", "zero", "meaning")
class History:
    def __init__(s, name, read_only=False):
        s.file = os.path.join(DATA(), name, "history.sqlite"); os.makedirs(os.path.dirname(s.file), exist_ok=True); s.db = sqlite3.connect(s.file, check_same_thread=False); s.db.row_factory = sqlite3.Row
        s.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
          CREATE TABLE IF NOT EXISTS run (id INTEGER PRIMARY KEY, began REAL, link TEXT);
          CREATE TABLE IF NOT EXISTS scale (id INTEGER PRIMARY KEY, channel INT, name TEXT, unit TEXT, step TEXT, zero TEXT, meaning TEXT, UNIQUE(channel, name, unit, step, zero, meaning));
          CREATE TABLE IF NOT EXISTS message (id INTEGER PRIMARY KEY, run INT, n INT, t REAL, chip REAL, line TEXT, how TEXT, hex TEXT, refused TEXT);
          CREATE TABLE IF NOT EXISTS reading (id INTEGER PRIMARY KEY, message INT, t REAL, channel INT, whole INT, scale INT, fate TEXT);
          CREATE INDEX IF NOT EXISTS by_time ON reading (channel, t); CREATE INDEX IF NOT EXISTS by_message ON message (t);""")
        s.open = {}; s.seen = 0; s.last = time.monotonic(); s.dirty = False; s.run = None
    def begin(s, link): s.run = s.db.execute("INSERT INTO run (began, link) VALUES (?, ?)", (time.time(), link)).lastrowid; s.db.commit()
    def scale(s, c, d):
        v = [c] + [d[k] for k in KEYS]; s.db.execute("INSERT OR IGNORE INTO scale (channel, name, unit, step, zero, meaning) VALUES (?,?,?,?,?,?)", v)
        return s.db.execute("SELECT id FROM scale WHERE channel=? AND name=? AND unit=? AND step=? AND zero=? AND meaning=?", v).fetchone()[0]
    @staticmethod
    def fate(q, outs): return json.dumps([{"line": outs[o["line"]].name, "address": o["address"], "state": o["state"], "ms": o.get("ms"), "hex": o["hex"]} for o in q["outs"]] or [{"line": "", "address": 0, "state": "the channel goes nowhere", "ms": None, "hex": ""}])
    def look(s, session, channels):
        """takes over what is new in the session's log"""
        new = [r for r in session.log if r["id"] > s.seen]
        for r in new:
            s.seen = r["id"]; t = time.time(); m = s.db.execute("INSERT INTO message (run, n, t, chip, line, how, hex, refused) VALUES (?,?,?,?,?,?,?,?)", (s.run, r["id"], t, r["at"], session.d.ins[r["line"]].name, r["how"], r["hex"], "; ".join(x["why"] for x in r["refused"]))).lastrowid
            ids = [s.db.execute("INSERT INTO reading (message, t, channel, whole, scale, fate) VALUES (?,?,?,?,?,?)", (m, t, q["channel"], q["raw"], s.scale(q["channel"], channels.now(q["channel"])), s.fate(q, session.d.outs))).lastrowid for q in r["readings"]]; s.open[r["id"]] = r, ids; s.dirty = True
        for n, (r, ids) in list(s.open.items()):
            if r["done"]: [s.db.execute("UPDATE reading SET fate=? WHERE id=?", (s.fate(q, session.d.outs), i)) for q, i in zip(r["readings"], ids)]; del s.open[n]; s.dirty = True
        if s.dirty and time.monotonic() - s.last > 1: s.save()
    def save(s): s.db.commit(); s.dirty = False; s.last = time.monotonic()
    def close(s): s.save(); s.db.close()
    # looking back
    def scales(s, c): return {r["id"]: Scale({k: r[k] for k in KEYS}) for r in s.db.execute("SELECT * FROM scale WHERE channel=?", (c,))}
    def where(s, c, link="", t0=None, t1=None, low=None, high=None):
        w = ["r.channel=?"]; a = [c]
        if link: w.append("u.link=?"); a.append(link)
        if t0 is not None: w.append("r.t>=?"); a.append(t0)
        if t1 is not None: w.append("r.t<=?"); a.append(t1)
        if low is not None or high is not None:                                      # limits are real values; each scale has its own whole numbers for them
            o = []
            for i, k in s.scales(c).items():
                x = ["r.scale=%d" % i]
                if low is not None: x.append("r.whole%s?" % (">=" if k.step > 0 else "<=")); a.append(k.bound(low, True))
                if high is not None: x.append("r.whole%s?" % ("<=" if k.step > 0 else ">=")); a.append(k.bound(high, False))
                o.append("(" + " AND ".join(x) + ")")
            w.append("(" + (" OR ".join(o) or "0") + ")")
        return " FROM reading r JOIN message m ON m.id=r.message JOIN run u ON u.id=m.run WHERE " + " AND ".join(w), a
    def row(s, r, K): k = K[r["scale"]]; return {"id": r["id"], "t": r["t"], "whole": r["whole"], "text": k.text(r["whole"]), "real": k.real(r["whole"]), "link": r["link"], "line": r["line"], "fate": json.loads(r["fate"])}
    def find(s, c, limit=200, points=400, **f):
        """the readings of one channel: the newest 'limit' as rows, all of them as at most 'points' groups in time (first, lowest, highest, last), so that no peak is lost in the picture"""
        w, a = s.where(c, **f); K = s.scales(c); n, t0, t1 = s.db.execute("SELECT count(*), min(r.t), max(r.t)" + w, a).fetchone(); out = {"channel": c, "count": n, "from": t0, "to": t1, "rows": [], "points": [], "grouped": False}
        if not n: return out
        out["rows"] = [s.row(r, K) for r in s.db.execute("SELECT r.*, m.line, u.link" + w + " ORDER BY r.t DESC, r.id DESC LIMIT ?", a + [limit])]; k = 1; width = (t1 - t0) / points or 1; G = {}; out["grouped"] = n > points
        for t, v, sc in s.db.execute("SELECT r.t, r.whole, r.scale" + w + " ORDER BY r.t, r.id", a):
            y = float(K[sc].step) * v + float(K[sc].zero); b = min(int((t - t0) / width), points - 1) if n > points else k; k += 1; g = G.get(b)
            if g is None: G[b] = [t, y, y, y, y, t]
            else: g[2] = min(g[2], y); g[3] = max(g[3], y); g[4] = y; g[5] = t
        out["points"] = list(G.values()); out["units"] = sorted({K[r[0]].d["unit"] for r in s.db.execute("SELECT DISTINCT r.scale" + w, a)}); return out
    def moment(s, t, link=""):
        """the last reading of every channel at one moment: what else was going on"""
        out = []
        for (c,) in s.db.execute("SELECT DISTINCT channel FROM reading ORDER BY channel").fetchall():
            w, a = s.where(c, link=link, t1=t); r = s.db.execute("SELECT r.*, m.line, u.link" + w + " ORDER BY r.t DESC, r.id DESC LIMIT 1", a).fetchone()
            if r: out.append(dict(s.row(r, s.scales(c)), channel=c, name=s.db.execute("SELECT name FROM scale WHERE id=?", (r["scale"],)).fetchone()[0], before=t - r["t"]))
        return out
    def csv(s, c, **f):
        w, a = s.where(c, **f); K = s.scales(c); yield "time,channel,value,unit,whole number,source,line in,what became of it\r\n"; q = lambda x: '"' + ("'" if str(x)[:1] in "=+@" else "") + str(x).replace('"', '""') + '"'
        for r in s.db.execute("SELECT r.*, m.line, u.link" + w + " ORDER BY r.t, r.id", a):
            k = K[r["scale"]]; ms = int(r["t"] * 1000 + .5); yield ",".join([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ms // 1000)) + ".%03d" % (ms % 1000), str(c), k.real(r["whole"]), q(k.d["unit"]), str(r["whole"]), q(r["link"]), q(r["line"]), q("; ".join("%s %s: %s" % (o["line"], o["address"], o["state"]) for o in json.loads(r["fate"])))]) + "\r\n"
