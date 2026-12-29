"""channels_v1.py (bridges, picker, live): what the numbers of a channel mean, set by the user (Alan, 29 Dec 2026): name, unit, scale and a meaning in words. Set once and kept, in the user's own folder: ~/.imago-picker/data/DESIGN/channels.json (or $PICKER_DATA), where 'git pull' does not touch it.
Inside the design a value is a whole number of 24 bits, and it stays one: real value = whole number x step + zero. Setting a scale changes no hardware and needs no new build.
Every change is kept with its date, so that history written under an earlier scale is still read with that scale."""
import json, os, time
from decimal import Decimal, InvalidOperation, localcontext
DATA = lambda: os.environ.get("PICKER_DATA") or os.path.expanduser("~/.imago-picker/data")
class Bad(Exception): pass
def dec(x, what):
    try: d = Decimal(str(x).strip())
    except InvalidOperation: raise Bad("%s: '%s' is not a number" % (what, x))
    if not d.is_finite() or len(d.as_tuple().digits) > 12 or not -12 <= d.as_tuple().exponent <= 12: raise Bad("%s: at most 12 digits" % what)
    return d
class Scale:
    def __init__(s, d): s.d = d; s.step = dec(d.get("step", "1"), "one step"); s.zero = dec(d.get("zero", "0"), "the zero point"); s.places = max(0, -s.step.as_tuple().exponent, -s.zero.as_tuple().exponent)
    def real(s, whole):
        with localcontext() as c: c.prec = 40; return "{:.{}f}".format(whole * s.step + s.zero, s.places)
    def text(s, whole): return (s.real(whole) + " " + s.d.get("unit", "")).strip()
    def whole(s, real):
        """the whole number for a real value; it must fall on a step"""
        with localcontext() as c:
            c.prec = 40; x = (dec(real, "the value") - s.zero) / s.step; n = int(x.to_integral_value())
        if x != n: raise Bad("this channel goes in steps of %s; the nearest is %s" % (s.d["step"], s.real(n)))
        return n
    def bound(s, real, up):
        """the whole number at or inside a limit, for searches"""
        with localcontext() as c:
            c.prec = 40; x = (dec(real, "the limit") - s.zero) / s.step; return int(x.to_integral_value("ROUND_CEILING" if up == (s.step > 0) else "ROUND_FLOOR"))
class Channels:
    def __init__(s, name, defaults):
        """defaults: {channel: {"name", "step"}}, from the design: the digits after the point of the protocol that brings the channel in"""
        s.file = os.path.join(DATA(), name, "channels.json"); s.all = json.load(open(s.file)) if os.path.exists(s.file) else {}; s.base = {str(c): dict({"name": "", "unit": "", "step": "1", "zero": "0", "meaning": "", "set": None}, **d) for c, d in defaults.items()}
    def now(s, c): return s.all[str(c)][-1] if s.all.get(str(c)) else s.base[str(c)]
    def scale(s, c): return Scale(s.now(c))
    def set(s, c, d):
        if str(c) not in s.base: raise Bad("this design has no such channel")
        new = {k: str(d.get(k, "")).strip() for k in ("name", "unit", "step", "zero", "meaning")}; new["step"] = new["step"] or "1"; new["zero"] = new["zero"] or "0"
        if any(len(new[k]) > n for k, n in (("name", 40), ("unit", 12), ("meaning", 500))): raise Bad("the name has at most 40 letters, the unit 12, the meaning 500")
        for k, w in (("step", "one step"), ("zero", "the zero point")): new[k] = "{:f}".format(dec(new[k], w))
        if Scale(new).step == 0: raise Bad("one step can not be worth 0")
        if {k: s.now(c)[k] for k in new} == new and s.now(c)["set"]: return s.now(c)
        new["set"] = time.strftime("%Y-%m-%d %H:%M:%S"); L = s.all.get(str(c), []) + [new]; a = dict(s.all, **{str(c): L}); os.makedirs(os.path.dirname(s.file), exist_ok=True)
        t = s.file + ".new"; f = open(t, "w"); json.dump(a, f, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(t, s.file); s.all = a; return new
    def table(s): return {c: dict(s.now(c), example=s.scale(c).text(1250), changes=len(s.all.get(c, []))) for c in s.base}
