#!/usr/bin/env python3
"""design_card_v2.py SPEC.json [n]: the test of a generated design (test_design_v2.py: same traffic, same model) on the Kintex card over JTAG user register 4. The PC plays all outside lines.
Run (Alan's machine), with the design's bitstream loaded:
  cd ~/Imago-Unicell-score/s-core
  nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/card/design_card_v2.py ~/Imago-FPGA-Explorations/bridges/picker/specs/NAME.json
The first part uses the settings the chip came up with. For a second run load the bitstream again: the test leaves the sequence numbers and settings changed.
The result, and the timing of the last Vivado run, are noted in the user's library for each library part in the design."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), ""); sys.path.insert(0, CORE)
import gen_bridge_v2 as G, picker_model_v2 as M, test_design_v2 as T
def say(s): print(s, flush=True)
class Fail(Exception): pass
class Card:
    def __init__(s, d):
        import jtagport_v3 as jp
        sc = jp.FastOpenOcdScanner("jtag"); sc.cmd("irscan %s 0x23" % sc.tap); s.s = jp.JtagSerial("jtag", timeout=0.05, scanner=sc); s.d = d; s.g = M.Reader(d); s.part = b""; s.n = 0
        for _ in range(6): s.s.reset_input_buffer()
        while s.s.read(64): pass
        s.g.v = b""; s.send(b"V"); s.wait(lambda: len(s.g.v) >= 8)
        if s.g.v != d.mark: raise Fail("the card does not hold the design '%s' as this spec describes it (mark %s, wanted %s). Load its bitstream, or build it again if the spec was changed" % (d.name, s.g.v.hex() or "none", d.mark.hex()))
    def send(s, b): s.s.write(bytes(b)); s.s.flush()
    def poll(s):
        b = s.part + s.s.read(2) + s.s.read(s.s.in_waiting); s.part = b[len(b) & ~1:]
        for k, x in zip(b[0::2], b[1::2]): s.g.pair(k, x); s.n += 1
    def wait(s, f, t=5.0):
        t0 = time.time()
        while not f() and time.time() - t0 < t: s.poll()
        return f()
    def quiet(s, still):
        """until the card says twice that all is done, 'still' seconds apart, and nothing came in between"""
        t0 = time.time(); good = 0
        while good < 2:
            if time.time() - t0 > 20: raise Fail("the design does not come to rest")
            s.g.rest = None; n = s.n; s.send(b"I")
            if not s.wait(lambda: s.g.rest is not None, 2.0): raise Fail("no answer")
            good = good + 1 if s.g.rest and s.n == n + 1 else 0; time.sleep(still)
def main():
    a = [x for x in sys.argv[1:] if x[0] != "-"]; d = G.Design(json.load(open(a[0]))); n = int(a[1]) if len(a) > 1 else 12; t0 = time.time(); bad = 0; k = None; part = 0
    say("== generated design '%s' on the card, %s ==" % (d.name, time.strftime("%Y-%m-%d %H:%M")))
    for l in d.ins + d.outs: say("   line %-3s %d %-10s protocol %-15s link %-10s %d bits a second" % (l.side, l.i, l.name, l.p, l.l, l.baud if l.uart else l.rate))
    try:
        k = Card(d); s = T.scenario(d, 3, n); still = 13 * max(l.byte for l in d.ins + d.outs) / d.clock
        for x in s.L:
            if x == "i": k.quiet(still)
            elif x[0] == "w": time.sleep(int(x.split()[1]) / d.clock); k.poll()
            else:
                k.send(int(y, 16) for y in x.split()[2:]); k.poll()
            if len(k.g.c) == 3:
                name, m, also = s.parts[part]; w = M.check(k.g, m) or also(k.g, m); E = k.g.E; b = lambda q: sum(bin(y >> 4).count("1") for y in E[q]); bad += bool(w); part += 1
                say("%d. %-40s %3d readings, %3d sent, %2d refused in, %2d too big, replaced %d, given up %d, no room %d, slots used %d: %s" % (part, name, len(m.R), k.g.frames(), len(E["X"]), len(E["N"]), b("W"), b("G"), len(E["F"]), k.g.used(), "WRONG: " + w[:500] if w else "right")); k.g.clear()
        if part != len(s.parts): raise Fail("%d of %d parts" % (part, len(s.parts)))
    except Fail as e: say("FAIL: %s" % e); bad += 1
    say("GENERATED DESIGN CARD TEST %s %s (%.1f s)" % (d.name, "PASS" if not bad else "FAIL", time.time() - t0))
    if k: k.s.close()
    if k and d.parts():                                                          # only what this design really was tested with; nothing is noted if the card did not hold it
        for n, v in d.parts().items(): G.LIB.note(n, "card", "FAILED" if bad else "PASS", "in design '%s', %d parts of the test" % (d.name, part), v)
        try: G.LIB.built(d.name)
        except (G.LIB.Wrong, OSError): say("(no timing result of this design was found to note)")
        say("noted in the library for: " + ", ".join(d.parts()))
    return bad != 0
if __name__ == "__main__": sys.exit(main())
