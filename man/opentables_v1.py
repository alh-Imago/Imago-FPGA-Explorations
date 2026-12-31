#!/usr/bin/env python3
"""opentables_v1.py: the pins of a chip out of the tables of the open tools. For gen/gen_chips_v1.py (our chips) and add_v1.py (a user's). Each gives None if the chip is not in the table, else the chip as a dictionary with its pins.
  Lattice iCE40   gen/sources/ice40.json, here: every iCE40 there is a table for, no net needed      names: ice40up5k-sg48  ice40hx8k-ct256
  Lattice ECP5    prjtrellis-db, fetched                                                             names: LFE5U-25F-6BG256C  lfe5u-85f-cabga381
  AMD 7 series    prjxray-db of openXC7, fetched                                                     names: xc7a35tcpg236-1
  Gowin           Apicula, installed (pip install apycula msgpack)                                   names: GW1NR-LV9QN88PC6/I5:GW1N-9C (the version behind the colon, if there are two)"""
import glob, json, lzma, os, re, sys, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import pinread_v1 as R
XRAY = "https://raw.githubusercontent.com/openXC7/prjxray-db/50b40e3080cbfecf8aaefda49e73617c5d50f18b/"; TRELLIS = "https://raw.githubusercontent.com/YosysHQ/prjtrellis-db/68acbbb9dbb4980d414cac06cd20c6d2cfbb50ee/"
class NoTable(Exception): pass
def norm(p): return re.sub(r"[^a-z0-9]", "", p.lower())
def fetch(url):
    try: return urllib.request.urlopen(url, timeout=30).read().decode()
    except Exception as e:
        if getattr(e, "code", 0) == 404: return None
        raise NoTable("the open tools' table could not be fetched (%s). Is the PC on the net?" % e)
def size7(part):
    m = re.match(r"xc7[aksz]\d+t?", part.lower()); v = json.load(open(H + "/gen/sources/sizes.json"))["7series"].get(m[0] if m else "")
    return dict(logic=v[0], logic_unit="LUT6", registers=v[1], block_ram=v[2], block_ram_unit="tiles of 36 Kbit", multipliers=v[3]) if v else {}
def size5(n): v = json.load(open(H + "/gen/sources/sizes.json"))["ecp5"][n]; return dict(logic=v[0], logic_unit="LUT4, about", block_ram=v[2], block_ram_unit="blocks of 18 Kbit", multipliers=v[3])
def xray(part, get=fetch):
    m = re.fullmatch(r"(xc7([akzs])\w+?)(-\w+)?", part.lower())
    if not m: return None
    fam = {"a": "artix7", "k": "kintex7", "z": "zynq7", "s": "spartan7"}[m[2]]
    for g in [m[3]] if m[3] else ["-1", "-2", "-3"]:
        t = get(XRAY + "%s/%s%s/package_pins.csv" % (fam, m[1], g))
        if t: return dict(part=m[1] + g, maker="AMD", vivado_part=m[1] + g, has=size7(part), missing="supply, ground and the fixed loading pins are not in the table", source="openXC7/prjxray-db, " + XRAY.split("/")[-2], pins=R.prjxray(t, m[1] + g)["pins"])
    return None
def ice40(part):
    m = re.fullmatch(r"(?:ice40)?-?(hx|lp|up|lm|u)(\d+k?)[-_ ]?([a-z]{2,3}\d+(?:tr|a)?)(i|itr|itr50|itr1k)?", part.lower().replace("ultraplus", "up"))
    if not m: return None
    D = json.load(open(H + "/gen/sources/ice40.json")); size = m[2] if m[2].endswith("k") or m[2] == "384" else m[2] + "k"; name = m[1] + size; pk = m[3]; four = name in ("hx4k", "lp4k")
    d = next((k for k, x in D["devices"].items() if name in x["names"] or four and k == "8k"), None); T = D["packages"].get("%s-%s%s" % (d, pk, ":4k" if four else ""))
    if not d or not T: return None
    v = D["devices"][d]; clk = [tuple(x) for x in v["clock_places"]]; side = lambda x, y: "top" if y == v["height"] else "bottom" if y == 0 else "left" if x == 0 else "right"
    P = [dict(pin=p, name="IO %d/%d/%d" % (x, y, z), bank=side(x, y), kind="clock-io" if (x, y, z) in clk else "io") for p, x, y, z in T]; h = dict(v["has"])
    if four: h.update(logic=3520, registers=3520, block_ram=20)                          # an 8k chip sold as 4k: the tools hold it to that
    return dict(part="iCE40%s-%s" % (name.upper(), pk.upper()), maker="Lattice", family="ice40", tool_device=name, tool_package=pk, has=h, missing="supply, ground and pins that are not for signals are not in the table; bank: the side of the chip", source="icestorm, gen/sources/ice40.json", pins=P)
def ecp5(part, get=fetch):
    m = re.fullmatch(r"(lfe5u(?:m5g|m)?)-?(12|25|45|85)f?-?(?:\d)?-?([a-z]+\d+)(?:c|i)?", part.lower())
    if not m: return None
    dev = "%s-%sF" % (m[1].upper(), m[2]); t = get(TRELLIS + "ECP5/%s/iodb.json" % dev.replace("-12F", "-25F"))
    if not t: return None
    D = json.loads(t); pk = m[3].upper(); num = re.sub(r"\D", "", pk); want = {"BG": "CABGA", "MG": "CSFBGA", "TG": "TQFP", "TQ": "TQFP"}.get(re.sub(r"\d", "", pk)); name = next((k for k in D["packages"] if k.upper() == pk or want and k.upper() == want + num), None)
    if not name: return None
    at = {(x["row"], x["col"], x["pio"]): x for x in D["pio_metadata"]}; T = D["packages"][name]; back = {(v["row"], v["col"], v["pio"]): p for p, v in T.items()}; P = []
    for p, v in T.items():
        k = (v["row"], v["col"], v["pio"]); x = at.get(k, {}); f = x.get("function", ""); o = dict(pin=p, name="R%dC%d%s" % k, bank=str(x.get("bank", "?")), kind="clock-io" if "PCLK" in f else "io"); q = back.get((k[0], k[1], {"A": "B", "B": "A", "C": "D", "D": "C"}[k[2]]))
        if q: o["pair"] = q
        if f: o["also"] = f
        P.append(o)
    return dict(part="%s-%s" % (dev, name), maker="Lattice", family="ecp5", tool_device=dev[:-1].lower().replace("lfe5u-", "").replace("lfe5um-", "um-").replace("lfe5um5g-", "um5g-") + "k", tool_package=name, has=size5(m[2]), missing="supply, ground and the fixed loading pins are not in the table", source="YosysHQ/prjtrellis-db, " + TRELLIS.split("/")[-2], pins=P)
def gowin(part):
    try: import apycula, msgpack
    except ImportError: raise NoTable("for Gowin chips: pip install apycula msgpack")
    part, _, which = part.partition(":"); L = []
    for f in sorted(glob.glob(os.path.dirname(apycula.__file__) + "/*.msgpack.xz")):
        D = msgpack.unpackb(lzma.open(f).read(), raw=False, strict_map_key=False, use_list=False); K = {norm(k): k for k in D.get("packages", {})}
        if norm(part) in K and (not which or norm(which) == norm(os.path.basename(f)[:-11])): L.append((f, D, K))
    if len(L) > 1: raise NoTable("this name is on two versions of the chip, and a design for one does not load into the other. Say which, behind a colon: %s. The version is the letter in the second line printed on the chip, or in the card's papers" % " or ".join("%s:%s" % (part, os.path.basename(f)[:-11]) for f, *_ in L))
    for f, D, K in L:
        part = K[norm(part)]; package, chip, speed = D["packages"][part]; T = D["pinout"][chip][package]; P = []; where = {v[0]: k for k, v in T.items()}; n = lambda l: sum(x in set(D["tile_types"].get(l, ())) for row in D["grid"] for x in row)
        for pin, (loc, fn) in T.items():
            s = "/".join(fn); o = dict(pin=str(pin), name=loc, bank=str(D["pin_bank"].get(loc, "?")), kind="clock-io" if re.search(r"GCLK|PLL\d?_[TC]_IN", s) else "io"); q = where.get(loc[:-1] + {"A": "B", "B": "A"}.get(loc[-1], "?")); q and o.update(pair=str(q)); s and o.update(also=s); P.append(o)
        h = dict(logic=8 * (n("C") + n("M")), logic_unit="LUT4", block_ram=n("B"), block_ram_unit="blocks of 18 Kbit"); chip.startswith("GW5") or h.update(registers=6 * (n("C") + n("M")), multipliers=4 * n("D"))
        return dict(part=part, maker="Gowin", tool_family=os.path.basename(f)[:-11], has=h, missing="supply and ground pins are not in the table", source="Apicula, %s, chip %s, package %s" % (os.path.basename(f)[:-11], chip, package), pins=P)
    return None
def find(part, get=fetch):
    p = part.lower()
    return gowin(part) if p.startswith("gw") else xray(part, get) if p.startswith("xc7") else ecp5(part, get) if p.startswith("lfe5") else ice40(part)
