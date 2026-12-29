#!/usr/bin/env python3
"""gen_bridge_v3.py (bridges, picker): gen_bridge_v2.py (left as it is) with the buffer brg_obuf_v3: on a channel with 'newest_only' the last reading is kept until it can go, however long that takes; it is given up only when it is older than the longest wait and its slot is needed.
  python3 gen_bridge_v3.py specs/NAME.json [--check]   -> designs_v3/NAME/ (the designs that ran on the card stay in designs/)"""
import hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gen_bridge_v2 as V2
from gen_bridge_v2 import *
class Design(V2.Design):
    def __init__(s, spec, clock=None): V2.Design.__init__(s, spec, clock); s.mark = hashlib.sha256(s.mark + b"v3").digest()[:8]
    def files(s, player=True): return sorted(f.replace("brg_obuf_v2", "brg_obuf_v3") for f in V2.Design.files(s, player))
    def bridge(s): t = V2.Design.bridge(s); assert t.count("brg_obuf_v2") == 1; return t.replace("brg_obuf_v2", "brg_obuf_v3").replace("gen_bridge_v2.py", "gen_bridge_v3.py")
    def tcl(s): return V2.Design.tcl(s).replace("brg_obuf_v2", "brg_obuf_v3")
    def report(s): return V2.Design.report(s).replace("gen_bridge_v2.py", "gen_bridge_v3.py")
def main():
    try: d = Design(json.load(open(next(a for a in sys.argv[1:] if a[0] != "-")))); print(d.report())
    except (Wrong, LIB.Wrong) as e: print("NOT POSSIBLE: %s" % e); return 1
    if "--check" not in sys.argv: o = os.path.join(HERE, "designs_v3", d.name); d.write(o); print("written to %s" % o)
    return 0
if __name__ == "__main__": sys.exit(main())
