#!/usr/bin/env python3
"""test_design_v3.py SPEC.json|all [n]: test_design_v2.py for designs of gen_bridge_v3, with three more parts for the buffer that keeps the newest reading (brg_obuf_v3):
  a. lines out stopped for longer than the longest wait: the newest reading of every channel still goes out afterwards, and nothing is given up
  b. one slot, held by an old newest reading: a reading of another channel takes the slot, and the old one is reported as given up
  c. the same while the old one has not waited long enough: the new one is refused (no room)
--old runs the same parts with the buffer of version 2, which must fail part a."""
import json, os, sys
import gen_bridge_v2 as V2, gen_bridge_v3 as V3, test_design_v2 as T, picker_model_v2 as M
plain = T.scenario; G = V3; T.G = V3
def scenario(d, seed, n):
    s = plain(d, seed, n); byte = s.slow; W = 40; tick = 256; long = (W + 12) * tick + 40 * byte; U = [(l, u, c) for l, u, c in d.units if any(d.list[4 * c:4 * c + 4])]
    def one(l, u, v): s.burst(l.i, [s.m.good(l.i, u, v)]); s.wait(int(1.2 * s.last * (l.byte + l.cpb)) + 2 * l.gap + 2000)
    s.newest(0xFFFF); s.set(G.WAIT, 0, W); s.set(G.SLOTS, 0, 8); s.cmd([72, 15])
    few = U[:d.slots]                                                            # no more channels than the design has slots
    for v in (201, 202):
        for l, u, c in few: one(l, u, v)
    s.wait(3 * long); s.cmd([72, 0]); s.end("a. the newest kept however long it takes", lambda g, m: "given up although nothing needed the slot" if g.E["G"] or g.E["F"] else M.newest_arrived(g, m))
    line = lambda x: d.list[4 * x[2]] >> 11 & 3; two = next(((p, q) for i, p in enumerate(U) for q in U[i + 1:] if line(p) == line(q)), None)      # two channels of one line out: with joined wirefabs each line has a buffer of its own
    if two:
        a, b = two
        for part, wait, ev, no in (("b. an old one makes room for a new one", W, "G", "F"), ("c. a young one does not", 65535, "F", "G")):
            # two readings of a first: one may be taken by an OUT block at once, so that the slot is then held by the second
            s.set(G.SLOTS, 0, 1); s.set(G.WAIT, 0, wait); s.cmd([72, 15]); [one(a[0], a[1], v) for v in (301, 302, 303)]; s.wait(2 * long if ev == "G" else 2000); one(b[0], b[1], 304); [one(b[0], b[1], v) for v in (305, 306)]; s.wait(2000); s.cmd([72, 0])
            s.end(part, lambda g, m, ev=ev, no=no: "%s seen" % no if g.E[no] else "" if g.E[ev] else "no %s" % ev)
    s.set(G.SLOTS, 0, d.slots); s.set(G.WAIT, 0, d.wait); s.newest(d.newest); return s
T.scenario = scenario
def main():
    a = [x for x in sys.argv[1:] if x[0] != "-"]; n = int(a[1]) if len(a) > 1 else 8; bad = 0; H = T.HERE; L = sorted(os.listdir(H + "/specs")) if a[0] == "all" else [a[0]]
    if "--old" in sys.argv: T.G = type("Old", (), dict(vars(V3), Design=V2.Design))
    for f in L:
        r, d, t = T.test(json.load(open(os.path.join(H, "specs", f) if a[0] == "all" else f)), n, show="--show" in sys.argv); print("%s: %s" % (d.name, r), flush=True); bad |= r != "PASS"
    print("GENERATED DESIGNS V3: %s" % ("FAIL" if bad else "PASS")); return bad
if __name__ == "__main__": sys.exit(main())
