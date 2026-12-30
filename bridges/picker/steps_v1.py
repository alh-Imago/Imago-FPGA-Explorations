#!/usr/bin/env python3
"""steps_v1.py SPEC.json: how far a design has come: described, simulated, timing, on the card; and what to do next. The notes are in ~/.imago-picker/data/DESIGN/steps.jsonl (or $PICKER_DATA) and are only added to. Each belongs to one version of the description: change it, and the design counts as untested again."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "live")]
from channels_v1 import DATA; import links_v2
BUILDS = os.path.normpath(os.path.join(HERE, "../../wirefab-stack/builds")); STACK = os.path.join(BUILDS, "wfstk2")
def place(st): return os.path.join(BUILDS, "wfstk4" if "copies" in st.c else "wfstk3" if links_v2.rich(st.c) else "wfstk2")
def tool(st, kind): return os.path.join(place(st), {"gen": "build/gen_stack_v%s.py", "tcl": "build/run_vivado_v%s.tcl", "card": "card/wfstk%s_card_v1.py"}[kind] % place(st)[-1])
def mark(st): return st.d.mark.hex()
def file(name): return os.path.join(DATA(), name, "steps.jsonl")
def note(st, kind, ok, detail):
    f = file(st.name); os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "a") as h: h.write(json.dumps({"when": time.strftime("%Y-%m-%d %H:%M"), "step": kind, "ok": bool(ok), "detail": detail, "mark": mark(st)}) + "\n")
def notes(st):
    try: return [json.loads(l) for l in open(file(st.name)) if l.strip()]
    except OSError: return []
def out(st): return os.path.join(place(st), "build", "vivado_out_" + st.name)
def timing(st):
    """(met, text, mark) of the last build; None if there is none"""
    d = out(st)
    try: w = open(os.path.join(d, "timing_result.txt")).read().split(); r = dict(zip(w[0::2], w[1::2]))
    except OSError: return (True, "a bitstream is there, from before the results were noted; it is only written when timing is met", None) if os.path.exists(os.path.join(d, st.name + ".bit")) else None
    try: ok = float(r["WNS"]) >= 0 and float(r["WHS"]) >= 0 and int(r["UNROUTED"]) == 0 and os.path.exists(os.path.join(d, st.name + ".bit"))
    except (KeyError, ValueError): return False, "the build did not end", r.get("MARK")
    return ok, "WNS %s ns, WHS %s ns, unrouted nets %s" % (r["WNS"], r["WHS"], r["UNROUTED"]), r.get("MARK")
def steps(st):
    N = notes(st); m = mark(st); S = [{"step": "described", "state": "done", "text": "%d lines in, %d wirefabs, %d lines out, %d names" % (len(st.d.ins), len(st.c["stages"]), len(st.d.outs), len(st.names))}]
    def last(k, title, none):
        x = [n for n in N if n["step"] == k and n["mark"] == m]; old = any(n["step"] == k for n in N); S.append({"step": title, "state": ("done" if x[-1]["ok"] else "failed") if x else "open", "text": "%s (%s)" % (x[-1]["detail"], x[-1]["when"]) if x else "not since the last change" if old else none})
    last("simulated", "simulated", "not yet"); t = timing(st)
    S.append({"step": "timing", "state": "open" if not t or t[2] not in (None, m) else "done" if t[0] else "failed", "text": "not built yet" if not t else "built from an earlier version of the description" if t[2] not in (None, m) else t[1] if t[0] else t[1] + ": not met. Nothing to load"}); last("card", "on the card", "not yet"); return S
if __name__ == "__main__":
    st = links_v2.stack(json.load(open(sys.argv[1])))
    for s in steps(st): print("%-12s %-7s %s" % (s["step"], s["state"], s["text"]))
