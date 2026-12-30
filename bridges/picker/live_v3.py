#!/usr/bin/env python3
"""live_v3.py SPEC.json [--card | --history] [--port 8765] [--no-browser]: the live page (live_v2.py) for a chip of joined wirefabs with lines (wirefab-stack/builds/wfstk2), also with S-Core and explorable memory (wfstk3). It shows the design as a picture, messages crossing it, how far the design has come (described, simulated, timing, on the card), and it can send words straight into the wirefabs.
  without an option   the whole chip in simulation (needs Verilator 5 and a C++ compiler; 4 minutes to make once, then about a minute to start)
  --card              the design on the Kintex card, bitstream loaded:
      cd ~/Imago-Unicell-score/s-core
      nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/live_v3.py ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk2/build/wfstk2.json --card
  --history           only looks back
A SPEC without wirefabs is given to live_v2.py. The page is only served to this computer (127.0.0.1). Stop with Ctrl-C."""
import json, os, sys, threading, webbrowser
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import live_v2 as V2, live_v1 as V1, links_v2 as L, session_v2 as S, channels_v1 as C, history_v1 as H, steps_v1 as ST
class Runner(V2.Runner):
    def act(s, c):
        if c.get("do") == "memory": s.s.read_memory(); return {}
        if c.get("do") != "word": return V2.Runner.act(s, c)
        if type(c.get("group")) is not int or type(c.get("channel")) is not int: raise S.Refused("group and channel are whole numbers")
        try: v = int(str(c.get("value", "")).strip())
        except ValueError: raise S.Refused("a whole number is needed")
        return {"id": s.s.word(c["group"], c["channel"], v)}
    def repeats(s): V2.Runner.repeats(s); s.s.memory_step()
def advice(st, spec):
    X = ST.steps(st); Q = {x["step"]: x["state"] for x in X}; b = "cd %s\npython3 builder_v1.py %s" % (HERE, os.path.abspath(spec))
    if Q["timing"] != "done": n = ("Timing is not met: the design must be made smaller or slower" if Q["timing"] == "failed" else "Next: build it, and load it if timing is met"), b
    elif Q["on the card"] != "done": n = "Next: load it and test it on the card", b + " --test"
    else: n = "Open it on the card", b
    return {"steps": X, "next": n[0], "commands": n[1]}
def main():
    a = sys.argv[1:]; port = 8765
    if "--port" in a: k = a.index("--port"); port = int(a[k + 1]); del a[k:k + 2]
    f = [x for x in a if x[0] != "-"]
    if len(f) != 1 or set(a) - set(f) - {"--card", "--history", "--no-browser"}: print(__doc__); return 2
    link = None; r = t = None
    try:
        c = json.load(open(f[0]))
        if "stages" not in c: return V2.main()
        st = L.stack(c); ch = C.Channels(st.name, V2.defaults(st.d)); hist = H.History(st.name)
        if "--history" in a: s = S.Session(st, V2.NoLink)
        else: link = L.CardLink(st) if "--card" in a else L.SimLink(st, say=lambda x: print(x, flush=True)); s = S.Session(st, link); s.connect(); hist.begin(link.name); r = Runner(s, ch, hist)
        h = V2.server(st.name, s.info(), ch, hist, r, port, "page_v3.html", {"/steps": lambda: advice(st, f[0])})
    except (L.S2.Wrong, L.NoLink, S.Trouble, C.Bad, OSError, ValueError) as e:
        print("FAIL: %s" % e)
        if link: link.close()
        return 1
    if r: t = threading.Thread(target=r.run, daemon=True); t.start()
    u = "http://127.0.0.1:%d/" % h.server_port; print("design '%s' (%s): open %s   stop with Ctrl-C" % (st.name, s.k.name, u), flush=True)
    if "--no-browser" not in a: webbrowser.open(u)
    try: h.serve_forever()
    except KeyboardInterrupt: print()
    if r: r.stop = True; t.join(5); hist.look(s, ch)
    hist.close()
    if link:
        link.close(); n = s.count; x = "%d messages and %d words by hand, %d differences" % (n["messages"], s.wn, len(s.errors)); print(x + ". History: " + hist.file)
        if n["messages"] + s.wn: ST.note(st, "card" if link.name == "card" else "simulated", not s.errors, x + (" (live page)" if not s.errors else ""))
    return bool(s.errors)
if __name__ == "__main__": sys.exit(main())
