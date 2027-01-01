#!/usr/bin/env python3
"""units_v1.py: what a raw number means. The one place where it is worked out, with exact fractions, for the page, the log and, later, the card.

A meaning is either   {"raw": [0, 256], "real": [0, 100], "unit": "bar", "show": "atm", "places": 1}
or                    {"times": 0.1, "add": -40, "unit": "°C"}
Whatever it says, in the end it is one multiplication and one addition: shown = raw * k + o. line_of() gives k and o.
"""
import math, sys
from fractions import Fraction as F
# one of each = this much of the first of its kind (and that much more, for temperatures)
KINDS = {
 "pressure": {"bar": 1, "mbar": "0.001", "Pa": "0.00001", "hPa": "0.001", "kPa": "0.01", "MPa": 10, "atm": "1.01325", "psi": F("4.4482216152605") / F("0.00064516") / 100000, "mmHg": "0.00133322387415", "inHg": "0.033863886666667", "mH2O": "0.0980665"},
 "temperature": {"°C": 1, "°F": (F(5, 9), F(-160, 9)), "K": (1, "-273.15")},
 "flow": {"l/min": 1, "l/s": 60, "l/h": F(1, 60), "m³/h": F(1000, 60), "gal/min (UK)": "4.54609", "gal/min (US)": "3.785411784"},
 "volume": {"l": 1, "ml": "0.001", "m³": 1000, "gal (UK)": "4.54609", "gal (US)": "3.785411784", "ft³": "28.316846592"},
 "energy": {"kWh": 1, "Wh": "0.001", "MWh": 1000, "J": F(1, 3600000), "kJ": F(1, 3600), "MJ": F(10, 36), "GJ": F(10000, 36)},
 "power": {"W": 1, "mW": "0.001", "kW": 1000, "MW": 1000000, "hp": "745.69987158227022"},
 "voltage": {"V": 1, "mV": "0.001", "kV": 1000}, "current": {"A": 1, "mA": "0.001"},
 "turns or cycles": {"Hz": 1, "kHz": 1000, "rpm": F(1, 60)},
 "length": {"m": 1, "mm": "0.001", "cm": "0.01", "km": 1000, "in": "0.0254", "ft": "0.3048", "mi": "1609.344"},
 "speed": {"m/s": 1, "km/h": F(10, 36), "mph": "0.44704", "kn": F(1852, 3600)},
 "mass": {"kg": 1, "g": "0.001", "t": 1000, "lb": "0.45359237"},
 "time": {"s": 1, "ms": "0.001", "min": 60, "h": 3600, "d": 86400},
 "angle": {"°": 1, "rad": F(180) / F(math.pi)}, "share": {"%": 1, "‰": "0.1"},
}
ALIAS = {"C": "°C", "degC": "°C", "deg C": "°C", "F": "°F", "degF": "°F", "m3/h": "m³/h", "m3": "m³", "ft3": "ft³", "knots": "kn", "kmh": "km/h", "kph": "km/h", "L": "l", "litre": "l", "litres": "l", "L/min": "l/min", "lpm": "l/min", "L/h": "l/h", "deg": "°", "PSI": "psi", "Bar": "bar", "mbar ": "mbar", "RPM": "rpm", "atmospheres": "atm", "atmosphere": "atm", "percent": "%", "hours": "h", "amps": "A", "volts": "V", "watts": "W"}
KIND = {u: k for k, v in KINDS.items() for u in v}
WORDS = {"bar": "bar", "mbar": "millibar", "Pa": "pascal", "hPa": "hectopascal", "kPa": "kilopascal", "MPa": "megapascal", "atm": "atmosphere", "psi": "pounds per square inch", "mmHg": "millimetres of mercury", "inHg": "inches of mercury", "mH2O": "metres of water",
 "°C": "degrees Celsius", "°F": "degrees Fahrenheit", "K": "kelvin", "l/min": "litres a minute", "l/s": "litres a second", "l/h": "litres an hour", "m³/h": "cubic metres an hour", "gal/min (UK)": "UK gallons a minute", "gal/min (US)": "US gallons a minute",
 "l": "litres", "ml": "millilitres", "m³": "cubic metres", "gal (UK)": "UK gallons", "gal (US)": "US gallons", "ft³": "cubic feet", "kWh": "kilowatt-hours", "Wh": "watt-hours", "MWh": "megawatt-hours", "J": "joules", "kJ": "kilojoules", "MJ": "megajoules", "GJ": "gigajoules",
 "W": "watts", "mW": "milliwatts", "kW": "kilowatts", "MW": "megawatts", "hp": "horsepower (mechanical)", "V": "volts", "mV": "millivolts", "kV": "kilovolts", "A": "amps", "mA": "milliamps", "Hz": "hertz, times a second", "kHz": "kilohertz", "rpm": "turns a minute",
 "m": "metres", "mm": "millimetres", "cm": "centimetres", "km": "kilometres", "in": "inches", "ft": "feet", "mi": "miles", "m/s": "metres a second", "km/h": "kilometres an hour", "mph": "miles an hour", "kn": "knots", "kg": "kilograms", "g": "grams", "t": "tonnes", "lb": "pounds",
 "s": "seconds", "ms": "milliseconds", "min": "minutes", "h": "hours", "d": "days", "°": "degrees", "rad": "radians", "%": "percent", "‰": "parts in a thousand"}
def reminder():
    """the units by kind, with their names, and what one of each is in the first of its kind"""
    o = []
    for k, L in KINDS.items():
        first = next(iter(L)); o.append(dict(kind=k, units=[dict(unit=u, name=WORDS[u], makes="" if u == first or k == "temperature" else "%s %s" % ("0.00001" if u == "Pa" else "%.6g" % float(part(u)[0]), first)) for u in L]))
    return o
class No(Exception): pass
def unit(u): u = (u or "").strip(); return ALIAS.get(u, u)
def like(u): return list(KINDS[KIND[u]]) if u in KIND else [u]
def part(u): x = KINDS[KIND[u]][u]; x = x if isinstance(x, tuple) else (x, 0); return F(x[0]), F(x[1])
def change(a, b):
    """(k, o): a number in b = a number in a * k + o"""
    if a == b: return F(1), F(0)
    if a not in KIND or KIND.get(b) != KIND[a]: raise No("%s can not be turned into %s" % (a or "a number without a unit", b or "a number without a unit"))
    (k, o), (q, p) = part(a), part(b); return k / q, (o - p) / q
def num(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) > 1e15: raise No("%s: a number is wanted" % what)
    return F(repr(v))
def line_of(m):
    """{"real": (k, o), "shown": (k, o)}: raw * k + o in the unit of the device, and in the unit shown"""
    if "raw" in m or "real" in m:
        for k, t in (("raw", "what the device sends"), ("real", "what that means")):
            if not isinstance(m.get(k), list) or len(m[k]) != 2: raise No("%s: from and to are wanted" % t)
        a, b = num(m["raw"][0], "the device sends, from"), num(m["raw"][1], "the device sends, to"); c, d = num(m["real"][0], "that means, from"), num(m["real"][1], "that means, to")
        if a == b: raise No("the device sends the same number at both ends: no range")
        if c == d: raise No("it would mean the same at both ends: no range")
        k = (d - c) / (b - a); o = c - a * k
    else:
        k, o = num(m.get("times", 1), "one count is worth"), num(m.get("add", 0), "and then added")
        if not k: raise No("one count can not be worth nothing")
    u = unit(m.get("unit")); q, p = change(u, unit(m.get("show")) or u); return dict(real=(k, o), shown=(k * q, o * q + p))
def places_for(k):
    """as many decimal places as one count is worth, no more: 0.39 -> 1, 0.01 -> 2"""
    k = abs(k); p = 0
    while p < 6 and F(1, 10 ** p) > k: p += 1
    return p
def text(v, p):
    q = math.floor(v * 10 ** p + F(1, 2));      # an exact half goes up, as in the card (wf_scale_v1.v)
    s = "%0*d" % (p + 1, abs(q)); return ("-" if q < 0 else "") + (s[:-p] + "." + s[-p:] if p else s)
def nice(v):
    """a number for a sentence: as it is if short, else 6 figures"""
    return "%.6g" % float(v) if abs(v) < 10 ** 6 else "%.10g" % float(v)
def clean(m, lo=None, hi=None):
    """(the meaning with everything in it, remarks). lo, hi: what the register can hold"""
    if not isinstance(m, dict): raise No("a meaning is a list of named things")
    known = {"raw", "real", "times", "add", "unit", "show", "places", "label"}; x = set(m) - known
    if x: raise No("not known: " + ", ".join(sorted(map(str, x))))
    for k, n in (("unit", 16), ("show", 16), ("label", 60)):
        if k in m and (not isinstance(m[k], str) or len(m[k]) > n or any(ord(c) < 32 for c in m[k])): raise No("%s: a word of up to %d letters" % (k, n))
    L = line_of(m); u = unit(m.get("unit")); o = {k: m[k] for k in ("raw", "real", "times", "add") if k in m}; o.update(unit=u, show=unit(m.get("show")) or u, label=m.get("label", "").strip()); say = []; k, off = L["shown"]
    if m.get("places") is not None:
        if isinstance(m["places"], bool) or not isinstance(m["places"], int) or not 0 <= m["places"] <= 6: raise No("decimal places: 0 to 6")
        o["places"] = m["places"]
        if m["places"] > places_for(k): say.append("One count of the device is %s %s. More than %d decimal places show more than it knows." % (nice(abs(k)), o["show"], places_for(k)))
    if "raw" in m:
        a, b = sorted(m["raw"])
        if lo is not None and (a < lo or b > hi): raise No("the device sends: this reading can only hold %d to %d" % (lo, hi))
        if b in (256, 1024, 4096, 16384, 32768, 65536) and a == 0: say.append("Does the manual really say %d? Such a range mostly ends at %d." % (b, b - 1))
    if KIND.get(u) == "pressure" and o["show"] != u: say.append("If the sensor counts from the air around it (gauge), so does the number in %s. They are not turned into each other." % o["show"])
    if u and u not in KIND: say.append("The unit %s is taken as it is; it can not be turned into another." % u)
    return o, say
def shown(m, raw):
    """(number, text, outside) for a raw value"""
    L = line_of(m); k, o = L["shown"]; p = m["places"] if m.get("places") is not None else places_for(k); t = text(raw * k + o, p); return float(t), t, "raw" in m and not min(m["raw"]) <= raw <= max(m["raw"])
COMMON = [(0, 100), (0, 255), (0, 1000), (0, 1023), (0, 4095), (4000, 20000), (0, 10000), (0, 20000), (0, 27648), (0, 32767), (0, 65535)]
def guess(lo, hi, lowest, highest):
    """ranges that devices often use and that hold all that was seen, the tightest first. A hint: the manual decides"""
    return [list(c) for c in sorted((c for c in COMMON if c[0] <= lo and hi <= c[1] and lowest <= c[0] and c[1] <= highest and hi > c[1] / 20), key=lambda c: c[1] - c[0])][:3]
def sentence(m, raw):
    L = line_of(m); k, o = L["real"]; v, t, out = shown(m, raw); u = unit(m.get("unit")); s = unit(m.get("show")) or u
    return " = ".join(["raw %s" % nice(F(raw))] + (["%s %s" % (nice(raw * k + o), u)] if s != u else []) + [("%s %s" % (t, s)).strip()]) + (" (outside the range)" if out else "")
if __name__ == "__main__":
    for k, v in KINDS.items(): print("%-16s %s" % (k, ", ".join(v)))
