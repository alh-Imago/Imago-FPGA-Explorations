#!/usr/bin/env python3
"""test_random_v2.py [count] [first]: designs nobody made by hand: random choices of lines, protocols, links, speeds, units and routes; each is generated and must pass test_design_v2. Also specs that are not possible, which must be refused."""
import copy, json, os, random, sys, tempfile
os.environ["PICKER_LIBRARY"] = tempfile.mkdtemp(prefix="library_")                # a library of its own: the user's is not touched
import gen_bridge_v2 as G, test_design_v2 as T
import library_v1 as L, test_frame_v1 as F
def invented(k):
    """an invented protocol put into the (temporary) library, with examples made from its own model: these tests are about the joining"""
    d = F.invent(k); d["title"] = "invented"; d["silence"] = random.Random(k).choice([1.5, 2, 3.5, 10]); d["pause"] = random.Random(k).choice([0, 0, 3.5]); f = L.Frame(d); vs = [v for v in (1, 100, 77, -5) if f.fits(v)][:2]; d["examples"] = [{"hex": f.build(1 if f.a else 0, v).hex(), "address": 1 if f.a else 0, "value": v} for v in vs]
    e = L.Frame(d).examples(); assert not e, e; L.save(d); return d["name"]
def spec(k):
    r = random.Random(k); ni, no = r.randrange(1, 5), r.randrange(1, 5); P = list(G.CAT["protocols"]) + [invented(1000 + 3 * k + j) for j in range(3)] + ["psns_text", r.choice(["modbus_fn3_4byte", "modbus_fn4_2byte"])]; ch = list(range(16)); r.shuffle(ch); S = {"name": "random_%d" % k, "slots": r.randrange(1, 9), "wait_ms": r.choice([20, 100, 300]), "in": [], "out": [], "routes": []}
    def line(name):
        p = r.choice(P); lib = p not in G.CAT["protocols"]; l = "uart" if lib else r.choice(G.CAT["protocols"][p]["links"]); d = {"name": name, "protocol": p, "link": l}; d.update({"baud": r.choice([38400, 57600, 115200, 230400, 460800] + ([9600, 19200] if lib else []))} if l == "uart" else {"bits_per_second": r.choice([125000, 250000, 500000, 1000000])}); return d
    mb = lambda: {"function": r.choice([3, 4]), "bytes": r.choice([2, 4])}; used = []
    def room(p):
        if p in G.CAT["protocols"]: return 99
        f = L.Frame(L.load(p)); return 1 if not f.a else 2048 if f.text or f.ab == 2 else 256
    for i in range(ni):
        d = line("in_%d" % i); top = room(d["protocol"]); c = [ch.pop() for _ in range(min(top, r.randrange(1, 16 // ni + 1)))]; used += c; key = ("address", range(top)) if d["protocol"] not in G.CAT["protocols"] else {"modbus_rtu": ("address", range(1, 17)), "nmea_psns": ("number", range(16)), "sensorpack_can": ("identifier", range(2048))}[d["protocol"]]
        d["units"] = [dict({key[0]: a, "channel": x}, **(mb() if d["protocol"] == "modbus_rtu" else {}), **({"newest_only": True} if r.random() < .2 else {})) for a, x in zip(r.sample(list(key[1]), len(c)), c)]; S["in"].append(d)
    free = {}; kind = {}
    for j in range(no):
        d = line("out_%d" % j); S["out"].append(d); kind[d["name"]] = d["protocol"]; free[d["name"]] = ("address", r.sample(range(room(d["protocol"])), min(64, room(d["protocol"])))) if d["protocol"] not in G.CAT["protocols"] else {"modbus_rtu": ("address", r.sample(range(1, 17), 16)), "nmea_psns": ("number", r.sample(range(16), 16)), "sensorpack_can": ("identifier", r.sample(range(2048), 64))}[d["protocol"]]
    for c in used:
        for _ in range(r.choice([0, 1, 1, 1, 2, 3, 4])):
            o = r.choice(S["out"])["name"]; k_, a = free[o]
            if a: S["routes"].append(dict({"channel": c, "to": o, k_: a.pop()}, **(mb() if kind[o] == "modbus_rtu" else {})))
    return S
def refused():
    base = json.load(open("specs/like_brg4.json")); bad = 0
    def t(what, f):
        nonlocal bad
        s = copy.deepcopy(base); f(s)
        try: G.Design(s); print("  TAKEN, but should be refused: %s" % what); bad += 1
        except G.Wrong as e: print("  refused: %-46s %s" % (what, str(e)[:150]))
    t("a protocol over a link it does not use", lambda s: s["in"][0].update(link="can_fields")); t("a link that is not made (I2C)", lambda s: s["out"][0].update(link="i2c")); t("a protocol that is not made (GPGLL)", lambda s: s["in"][2].update(protocol="nmea_gpgll")); t("NMEA at its usual 4,800 baud", lambda s: s["in"][2].update(baud=4800)); t("a baud rate the clock can not make", lambda s: s["in"][0].update(baud=4000000))
    t("a channel used twice", lambda s: s["in"][1]["units"][0].update(channel=0)); t("an address used twice on a line out", lambda s: s["routes"][1].update(number=0)); t("a route from a channel nobody gives", lambda s: s["routes"][0].update(channel=15)); t("a route to a line that is not there", lambda s: s["routes"][0].update(to="nowhere"))
    t("Modbus unit 17", lambda s: s["in"][0]["units"][0].update(address=17)); t("five places for one channel", lambda s: s["routes"].extend([{"channel": 0, "to": "log", "number": 15}] ) or [r.update(channel=0) for r in s["routes"][:5]]); t("nine slots", lambda s: s.update(slots=9)); t("a protocol that is in no library", lambda s: s["in"][2].update(protocol="acme_meter")); t("a library part, address over one byte", lambda s: s["in"][0].update(protocol="modbus_fn3_4byte", units=[{"address": 256, "channel": 0}]))
    d = L.load("modbus_fn3_4byte"); d["name"] = "wrong_example"; d["examples"][0]["value"] = 9; L.save(d); t("a library part whose examples do not come out", lambda s: s["in"][0].update(protocol="wrong_example", units=[{"address": 1, "channel": 0}])); return bad
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20; first = int(sys.argv[2]) if len(sys.argv) > 2 else 1; bad = refused()
    for k in range(first, first + n):
        s = spec(k); r, d, _ = T.test(s, 12, k, False); bad += r != "PASS"; short = lambda ls: ", ".join("%s/%s %s" % (l.p, l.l, l.baud if l.uart else l.rate) for l in ls); print("  %-10s %2d units, %2d routes, %d slots | in: %s | out: %s | %s" % (s["name"], len(d.units), len(s["routes"]), d.slots, short(d.ins), short(d.outs), r), flush=True)
    print("RANDOM DESIGNS %s" % ("PASS" if not bad else "FAIL: %d" % bad)); return bad != 0
if __name__ == "__main__": sys.exit(main())
