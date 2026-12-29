#!/usr/bin/env python3
"""library_v1.py (bridges, picker): the library of protocol descriptions, and what is known about each.
  python3 library_v1.py list                     all parts, with their state
  python3 library_v1.py show NAME                description, examples, all notes
  python3 library_v1.py check NAME|FILE.json     is the description complete, and do its examples come out right?
  python3 library_v1.py copy NAME NEWNAME        a known part as the start of one of your own
  python3 library_v1.py note NAME "text"         a remark of your own
  python3 library_v1.py built DESIGN             takes over the timing result of the last Vivado run of a design
Known parts are in library/known. Your own are in ~/.imago-picker/library (or $PICKER_LIBRARY): 'git pull' does not touch them. New ones are made with ask_v1.py.
NOTES of a part (NAME.notes.jsonl) are only ever added to. Tests write them themselves. A note belongs to the version of the description it was made with: change the description, and the part is untested again."""
import hashlib, json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); KNOWN = os.path.join(HERE, "library", "known"); MINE = os.environ.get("PICKER_LIBRARY") or os.path.expanduser("~/.imago-picker/library")
class Wrong(Exception): pass
def num(x): return int(x, 0) if isinstance(x, str) else int(x)
def ckbyte(kind, poly, c, d):
    if kind == "xor": return c ^ d
    if kind == "sum": return c + d & 255
    if kind == "crc16_low_first":
        c ^= d
        for _ in range(8): c = c >> 1 ^ poly if c & 1 else c >> 1
        return c
    c ^= d << 8
    for _ in range(8): c = (c << 1 ^ poly if c & 0x8000 else c << 1) & 0xFFFF
    return c
KINDS = {"none": 0, "xor": 1, "sum": 2, "crc16_low_first": 3, "crc16_high_first": 4}
class Frame:
    """a description, checked; it can write a message and read messages. This is the model that the hardware is tested against: it works on whole messages, not step by step as the hardware does"""
    def __init__(s, d):
        s.d = d; s.name = d.get("name", ""); F = s.f = d.get("frame", []); no = lambda m: (_ for _ in ()).throw(Wrong(m))
        if not re.fullmatch(r"[a-z][a-z0-9_]{2,40}", s.name): no("the name must be 3 to 41 small letters, digits or _, beginning with a letter")
        s.text = {"binary": False, "text": True}.get(d.get("form")); 
        if s.text is None: no("'form' must be binary or text")
        for i, x in enumerate(F):
            if x.get("is") not in ("fixed", "address", "value", "counter", "any", "check"): no("part %d: '%s' is not a kind of part (fixed, address, value, counter, any, check)" % (i + 1, x.get("is")))
        one = lambda k, need: ([x for x in F if x["is"] == k] or [None])[0] if sum(x["is"] == k for x in F) <= 1 and (not need or any(x["is"] == k for x in F)) else no("there must be %s '%s' in the message" % ("one" if need else "at most one", k))
        s.v = one("value", True); s.a = one("address", False); s.c = one("counter", False); s.k = one("check", False); s.places = num(s.v.get("places", 0)) if s.text else 0; s.signed = bool(s.v.get("signed", True)); s.notes = []
        s.vb = 4 if s.text else num(s.v.get("bytes", 0)); s.ab = num(s.a.get("bytes", 1)) if s.a and not s.text else 0; s.cb = num(s.c.get("bytes", 1)) if s.c else 0; s.links = d.get("links", ["uart"]); s.kind = s.k["kind"] if s.k else "none"
        if s.kind not in KINDS: no("the check '%s' is not one of: %s" % (s.kind, ", ".join(KINDS)))
        s.poly, s.init, s.xo = (num(s.k.get(n, 0)) if s.k else 0 for n in ("poly", "start", "xor")); s.kb = 0 if not s.k else 1 if KINDS[s.kind] <= 2 else 2; i = F.index(s.k) if s.k else 0; s.cov = s.k.get("covers", [1, i]) if s.k else [0, 0]
        if any(not 0 <= x <= 0xFFFF for x in (s.poly, s.init, s.xo)) or (s.kb == 1 and max(s.init, s.xo) > 255): no("the numbers of the check are too large")
        if s.kb == 2 and not s.poly: no("a CRC needs its polynomial")
        if s.k and not (1 <= s.cov[0] <= s.cov[1] <= i): no("the check can only cover parts that come before it (1 to %d)" % i)
        s.fix = lambda x: x["text"].encode("latin1") if "text" in x else bytes.fromhex(x["hex"])
        for i, x in enumerate(F):
            if x["is"] == "fixed" and not s.fix(x): no("part %d: a fixed part must not be empty" % (i + 1))
        if s.text:
            if s.c or any(x["is"] == "any" for x in F): no("in a text message there can be no counter and no 'any' part yet")
            if not F or F[0]["is"] != "fixed": no("a text message must begin with a fixed character that shows its start (like $)")
            s.mark = s.fix(F[0])[0]; rest = s.fix(F[0])[1:] + b"".join(s.fix(x) for x in F[1:] if x["is"] == "fixed")
            if s.mark in rest or chr(s.mark) in "0123456789-.ABCDEF": no("the start character '%s' must not occur anywhere else in the message" % chr(s.mark))
            for i, x in enumerate(F):
                if x["is"] in ("address", "value") and (i + 1 == len(F) or F[i + 1]["is"] != "fixed" or chr(s.fix(F[i + 1])[0]) in "0123456789-."): no("after a number there must be a fixed character that is not part of a number (like , or a line end)")
            if F[-1]["is"] in ("address", "value"): no("a text message can not end with a number: its end would not be known")
            if not 0 <= s.places <= 6: no("0 to 6 digits after the point")
        else:
            if not 1 <= s.vb <= 4: no("a value has 1 to 4 bytes")
            if s.a and s.ab not in (1, 2): no("an address has 1 or 2 bytes")
            if s.c and s.cb not in (1, 2): no("a counter has 1 or 2 bytes")
            s.mark = s.fix(F[0])[0] if F and F[0]["is"] == "fixed" else None
            if s.mark is None: s.notes.append("the message has no start mark: after a damaged one the line must be silent before the next is found")
        if not s.k: s.notes.append("the message has NO CHECK: damage in the value can not be noticed")
        elif s.kb == 1: s.notes.append("an 8-bit check misses about one of 256 random damages")
        cover = range(s.cov[0] - 1, s.cov[1])
        if s.k: [s.notes.append("the check does not cover the %s" % x["is"]) for j, x in enumerate(F) if x["is"] in ("address", "value") and j not in cover]
        for x in (y for y in (s.a, s.v, s.c, s.k) if y and not s.text and num(y.get("bytes", 2 if y is s.k and s.kb == 2 else 1)) > 1):
            if x.get("order") not in ("high first", "low first"): no("the %s has more than one byte: its 'order' must be 'high first' or 'low first'" % x["is"])
        s.silence, s.pause = float(d.get("silence", 3.5)), float(d.get("pause", 0)); s.steps()
        if len(s.st) > 40: no("the message is too long: %d steps, 40 at most" % len(s.st))
        if s.silence < 1.5: no("the silence that ends a message must be at least 1.5 characters")
    def steps(s):
        S = []; cover = range(s.cov[0] - 1, s.cov[1])
        def add(op, arg, i): S.append([op, bool(s.k) and i in cover, arg])
        def multi(op, n, order, i): [add(op, j, i) for j in (range(n) if order == "low first" else reversed(range(n)))]
        for i, x in enumerate(s.f):
            k = x["is"]
            if k == "fixed": [add(0, c, i) for c in s.fix(x)]
            elif k == "any": [add(4, num(x.get("send", 0)), i) for _ in range(num(x.get("bytes", 1)))]
            elif k == "check": [add(8, j, i) for j in reversed(range(2 * s.kb))] if s.text else multi(5, s.kb, x.get("order"), i)
            elif s.text: add(6 if k == "address" else 7, 0, i)
            elif k == "address": multi(1, s.ab, x.get("order"), i)
            elif k == "value": multi(2, s.vb, x.get("order"), i)
            else: multi(3, s.cb, x.get("order"), i)
        s.st = S
    def params(s, out=False):
        """the settings of in_frame_v1 / out_frame_v1"""
        P = sum((op << 12 | summed << 11 | (i == len(s.st) - 1) << 10 | arg) << 16 * i for i, (op, summed, arg) in enumerate(s.st)); L = [("N", len(s.st)), ("PROG", "640'h%x" % P), ("CK", KINDS[s.kind]), ("POLY", "16'h%04x" % s.poly), ("INIT", "16'h%04x" % s.init), ("XOROUT", "16'h%04x" % s.xo), ("VBYTES", s.vb), ("SIGNED", int(s.signed)), ("TEXT", int(s.text)), ("PLACES", s.places)]
        return ", ".join(".%s(%s)" % x for x in L + ([] if out else [("CBYTES", s.cb), ("MARK", int(s.mark is not None)), ("UNIQ", int(s.text))]))
    # writing
    def fits(s, v): return -(1 << 23) <= v < 1 << 23 and (s.text or (-(1 << 8 * s.vb - 1) <= v < 1 << 8 * s.vb - 1 if s.signed else 0 <= v < 1 << 8 * s.vb))
    def sumof(s, parts): c = s.init; [c := ckbyte(s.kind, s.poly, c, b) for p in parts[s.cov[0] - 1:s.cov[1]] for b in p]; return c ^ s.xo
    def build(s, addr, value, seq=0, force=False):
        """one message; None if the value does not fit (force: for tests, as far as the bytes go)"""
        if not force and not s.fits(value): return None
        parts = []; order = lambda x: "little" if x.get("order") == "low first" else "big"
        for x in s.f:
            k = x["is"]
            if k == "fixed": p = s.fix(x)
            elif k == "any": p = bytes([num(x.get("send", 0))]) * num(x.get("bytes", 1))
            elif k == "address": p = b"%d" % addr if s.text else (addr & (1 << 8 * s.ab) - 1).to_bytes(s.ab, order(x))
            elif k == "value": p = s.decimal(value) if s.text else (value & (1 << 8 * s.vb) - 1).to_bytes(s.vb, order(x))
            elif k == "counter": p = (seq & (1 << 8 * s.cb) - 1).to_bytes(s.cb, order(x))
            else: c = s.sumof(parts); p = b"%0*X" % (2 * s.kb, c) if s.text else c.to_bytes(s.kb, order(x))
            parts.append(p)
        return b"".join(parts)
    def decimal(s, v): t = "%0*d" % (s.places + 1, abs(v)); return (("-" if v < 0 else "") + (t[:-s.places] + "." + t[-s.places:] if s.places else t)).encode()
    # reading
    def read(s, burst):
        """[("msg", address, value or None if over, counter, length)] or ("bad", why, length); the address is not looked up here"""
        return s.read_text(burst.decode("latin1")) if s.text else s.read_binary(burst)
    def read_text(s, t):
        toks = []; D = "[0-9]"; whole = []; e = re.escape
        for x in s.f:
            k = x["is"]
            if k == "fixed": f = s.fix(x).decode("latin1"); toks += [e(c) for c in f]; whole.append(e(f))
            elif k == "address": toks.append("[0-9]{1,4}"); whole.append("[0-9]{1,4}")
            elif k == "value": toks += ["-", "[0-9]+"] + ([e(".")] + [D] * s.places if s.places else []); whole.append("-?[0-9]+" + (r"\.[0-9]{%d}" % s.places if s.places else ""))
            else: toks += ["[0-9A-F]"] * (2 * s.kb); whole.append("[0-9A-F]{%d}" % (2 * s.kb))
        part = ""
        for x in reversed(toks): part = "-?" + (part or "") if x == "-" else "(%s%s)?" % (x, part)
        W = re.compile("".join("(%s)" % w for w in whole), re.S); B = re.compile(part, re.S); m0 = chr(s.mark); res = []; i = t.find(m0); i = len(t) if i < 0 else i
        if i: res.append(("bad", 2, i))
        while i < len(t):
            j = t.find(m0, i + 1); j = len(t) if j < 0 else j; seg = t[i:j]; i = j; m = W.match(seg)
            if not m: res.append(("bad", 4 if B.fullmatch(seg) else 2, len(seg))); continue
            g = [x.encode("latin1") for x in m.groups()]; ix = {x["is"]: n for n, x in enumerate(s.f) if x["is"] != "fixed"}; vt = g[ix["value"]].decode(); dg = vt.replace("-", "").replace(".", ""); v = int(vt.replace(".", ""))
            if s.k and int(g[ix["check"]], 16) != s.sumof(g): res.append(("bad", 1, m.end()))
            else: res.append(("msg", int(g[ix["address"]]) if s.a else 0, v if len(dg) <= 7 and -(1 << 23) <= v < 1 << 23 else None, None, m.end()))
            if m.end() < len(seg): res.append(("bad", 2, len(seg) - m.end()))
        return res
    def read_binary(s, b):
        pos = []; n = 0; L = [len(s.fix(x)) if x["is"] == "fixed" else num(x.get("bytes", 1)) if x["is"] == "any" else {"address": s.ab, "value": s.vb, "counter": s.cb, "check": s.kb}[x["is"]] for x in s.f]
        for k in L: pos.append((n, n + k)); n += k
        fixed = {p + q: c for (p, _), x in zip(pos, s.f) if x["is"] == "fixed" for q, c in enumerate(s.fix(x))}; res = []; i = 0
        while i < len(b):
            f = b[i:i + n]; wrong = next((q for q in range(len(f)) if q in fixed and f[q] != fixed[q]), None)
            if wrong is not None:
                j = b.find(bytes([s.mark]), i + wrong) if s.mark is not None else -1; j = len(b) if j < 0 else j; res.append(("bad", 2, j - i)); i = j; continue
            if len(f) < n: res.append(("bad", 4, len(f))); break
            i += n; g = [f[p:q] for p, q in pos]; val = lambda x: int.from_bytes(g[s.f.index(x)], "little" if x.get("order") == "low first" else "big", signed=x is s.v and s.signed)
            if s.k and val(s.k) != s.sumof(g): res.append(("bad", 1, n)); continue
            v = val(s.v); res.append(("msg", val(s.a) if s.a else 0, v if -(1 << 23) <= v < 1 << 23 else None, val(s.c) if s.c else None, n))
        return res
    def length(s, longest): return len(s.build(2047 if s.text else 1, (-(1 << 23) if longest else 0), 0, True))
    def examples(s):
        """'' or what is wrong with the examples: real messages from the device or its manual, with the address and value they mean"""
        E = s.d.get("examples", []); bad = []
        if len(E) < 2: bad.append("at least two examples are needed, better more: real messages with the address and value they mean")
        for i, e in enumerate(E):
            b = e["text"].encode("latin1") if "text" in e else bytes.fromhex(e["hex"]); r = s.read(b); want = ("msg", num(e.get("address", 0)), num(e["value"]))
            if len(r) != 1 or r[0][:3] != want: bad.append("example %d gives %s, but should give address %d, value %d" % (i + 1, "; ".join("refused: " + WHY[x[1]] if x[0] == "bad" else "address %d, value %s" % (x[1], x[2]) for x in r) or "nothing", want[1], want[2]))
            elif not e.get("read_only") and s.build(want[1], want[2], r[0][3] or 0) != b: bad.append("example %d is read rightly, but written back it would be %r. If the device accepts both forms, mark the example 'read_only'" % (i + 1, s.build(want[1], want[2], r[0][3] or 0)))
        if E and len({num(e["value"]) for e in E}) < 2: bad.append("the examples must have different values, or a wrong byte order is not noticed")
        return "\n".join(bad)
WHY = {1: "the check is wrong", 2: "the format does not fit", 3: "unknown address", 4: "it is cut short", 5: "the value needs more than 24 bits"}
# the library
def version(d): return hashlib.sha256(json.dumps({k: d[k] for k in ("form", "frame", "silence", "pause") if k in d}, sort_keys=True).encode()).hexdigest()[:10]
def path(name):
    for w in (MINE, KNOWN):
        p = os.path.join(w, name + ".json")
        if os.path.exists(p): return p
    raise Wrong("there is no part '%s' in the library" % name)
def names(): return sorted({f[:-5] for w in (KNOWN, MINE) if os.path.isdir(w) for f in os.listdir(w) if f.endswith(".json")})
def load(name): return json.load(open(name if name.endswith((".json", ".draft")) else path(name)))
def notes(name): return [json.loads(l) for w in (KNOWN, MINE) for f in [os.path.join(w, name + ".notes.jsonl")] if os.path.exists(f) for l in open(f) if l.strip()]
def note(name, kind, result, detail, ver=None):
    """adds a note; always in the user's own library, also for a known part"""
    d = load(name); os.makedirs(MINE, exist_ok=True); n = {"when": time.strftime("%Y-%m-%d %H:%M"), "kind": kind, "result": result, "detail": detail, "version": ver or version(d)}
    with open(os.path.join(MINE, name + ".notes.jsonl"), "a") as f: f.write(json.dumps(n) + "\n")
def state(name):
    """what the notes say about the description as it is now: the last result of each kind"""
    d = load(name); v = version(d); last = {}
    for n in notes(name):
        if n["version"] == v and n["kind"] != "remark": last[n["kind"]] = n
    ex = Frame(d).examples(); show = lambda k: "%s (%s)" % (last[k]["result"], last[k]["when"][:10]) if k in last else "not yet"
    return {"examples": "right" if not ex else "WRONG", "simulated": show("simulation"), "timing": show("timing"), "on the card": show("card")}
def save(d, where=None):
    Frame(d); os.makedirs(MINE, exist_ok=True); p = os.path.join(MINE, d["name"] + ".json")
    if os.path.exists(os.path.join(KNOWN, d["name"] + ".json")): raise Wrong("'%s' is a known part; give yours another name" % d["name"])
    open(p, "w").write(json.dumps(d, indent=1) + "\n"); return p
def main():
    a = sys.argv[1:] or ["list"]
    try:
        if a[0] == "list":
            for n in names(): s = state(n); print("%-24s %-6s %s\n%-24s        examples %s | simulated: %s | timing: %s | on the card: %s" % (n, "own" if path(n).startswith(MINE) else "known", load(n).get("title", ""), "", s["examples"], s["simulated"], s["timing"], s["on the card"]))
        elif a[0] == "show":
            d = load(a[1]); print(json.dumps(d, indent=1)); f = Frame(d); print("\nversion %s" % version(d)); [print("remember: " + x) for x in f.notes]; print("notes:")
            for n in notes(a[1]): print("  %s  %-10s %-8s %s%s" % (n["when"], n["kind"], n["result"], n["detail"], "" if n["version"] == version(d) else "   [an EARLIER version of the description]"))
        elif a[0] == "check":
            f = Frame(load(a[1])); e = f.examples(); [print("remember: " + x) for x in f.notes]; print("%s: %s" % (f.name, "the description is complete and its %d examples come out right" % len(f.d["examples"]) if not e else "NOT RIGHT:\n" + e)); return bool(e)
        elif a[0] == "copy": d = load(a[1]); d["name"] = a[2]; d["made_from"] = a[1]; print("written to " + save(d)); note(a[2], "remark", "", "made as a copy of '%s'" % a[1])
        elif a[0] == "note": note(a[1], "remark", "", a[2]); print("noted")
        elif a[0] == "built": return built(a[1])
        else: print(__doc__); return 1
    except (Wrong, ValueError, KeyError) as e: print("NOT RIGHT: %s" % (e if not isinstance(e, KeyError) else "there is no %s where one is needed" % e)); return 1
    return 0
def built(design):
    """the result the build script left behind -> a note for each library part in the design"""
    w = [os.path.join(D, x, "timing_result.txt") for D in (os.path.join(HERE, k, design) for k in ("designs", "designs_v3")) if os.path.isdir(D) for x in os.listdir(D) if x.startswith("vivado_out_")]; w = [x for x in w if os.path.exists(x)]
    if not w: raise Wrong("no finished Vivado run of '%s' was found" % design)
    w = max(w, key=os.path.getmtime); D = os.path.dirname(os.path.dirname(w)); t = open(w).read().strip(); wns, whs, un = re.fullmatch(r"WNS (\S+) WHS (\S+) UNROUTED (\d+)", t).groups(); ok = float(wns) >= 0 and float(whs) >= 0 and un == "0"; spec = json.load(open(os.path.join(D, "spec.json"))); done = []
    used = json.load(open(os.path.join(D, "parts.json"))); line = "in design '%s': WNS %s, WHS %s, unrouted nets %s" % (design, wns, whs, un)
    for n, v in used.items():
        if not any(x["kind"] == "timing" and x["detail"] == line and x["version"] == v for x in notes(n)): note(n, "timing", "MET" if ok else "FAILED", line, v); done.append(n)
    print("%s: %s%s" % (line, "timing met" if ok else "TIMING FAILED", "; noted for " + ", ".join(done) if done else "")); return 0
if __name__ == "__main__": sys.exit(main())
