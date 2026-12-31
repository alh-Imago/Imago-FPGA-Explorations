#!/usr/bin/env python3
"""test_cards_v1.py: the gathered cards: every file is whole, says where it comes from, and fits itself; ours come first; a sheet says that it was not tried. What they build into: gen/gather/sweep_v1.py."""
import collections, json, os, re, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); os.environ["IMAGO_OWN"] = tempfile.mkdtemp(); sys.path.insert(0, H); import chips_v1 as C, kit_v1 as K, man_v1 as M
bad = 0
def ck(ok, t, more=""): global bad; bad += not ok; print("  %-5s %s %s" % ("ok" if ok else "WRONG", t, "" if ok else str(more)[:600]))
B = {k: json.load(open(p)) for k, p in M.library().items()}; ck(len(B) == 275, "%d cards" % len(B)); ck(all(k == d["id"] == k.lower() for k, d in B.items()), "each has the name of its file")
ck(all(d["gathered"] and d["licence"] and d["copyright"] and d["sources"] and d["sources"][0].startswith("https://github.com/") for d in B.values()), "each names source, licence and people", [k for k, d in B.items() if not d["copyright"]]); ck(not [k for k, d in B.items() for r in d["roles"] if "not tried" not in r["trust"]], "nothing in them is called tried")
ck(not set(B) & set(M.things()), "none has the name of one of ours")
e = [(k, r["id"]) for k, d in B.items() for r in d["roles"] if r["pin"] not in {n["pin"] for n in d["signals"]["nets"]}]; ck(not e, "clock, lights and the rest are among the signals of the card", e[:5])
e = [k for k, d in B.items() if len({n["pin"] for n in d["signals"]["nets"]}) != len(d["signals"]["nets"])]; ck(not e, "one line for a pin", e[:5]); e = [k for k, d in B.items() if len({n["net"] for n in d["signals"]["nets"]}) != len(d["signals"]["nets"])]; ck(not e, "one pin for a name", e[:9])
e = [(k, r) for k, d in B.items() for r in d["roles"] if r["id"] == "clock" and not 1e6 <= r["hz"] <= 5e8]; ck(not e, "clocks between 1 and 500 MHz", e[:5]); ck(not [k for k, d in B.items() if "#" in json.dumps(d["signals"])], "names as they are written")
e = []
for k in B:
    try: s = C.one(k); K.sheet(s, []); e += C.check({k: s})[0]
    except Exception as x: e.append((k, repr(x)))
ck(not e, "each can be opened, checked and put on a page", e[:4])
ck([C.one(x).id for x in ("tang", "kintex", "icebreaker", "qmtech")] == ["tang-nano-20k", "kintex7-ypcb00338", "icebreaker", "qmtech-xc7k325t"], "tang, kintex, icebreaker, qmtech still mean ours"); ck(C.one("basys3").id == "digilent-basys3" and C.one("tang nano 9k").id == "sipeed-tang-nano-9k", "a gathered one by a part of its name")
for w in ("zynq?", "alinx"):
    try: C.one(w); ck(False, w)
    except SystemExit as x: ck(("which one" if w == "alinx" else "not there") in str(x), "'%s': %s" % (w, str(x)[:70]))
k, out, F, why = K.make("basys3", tempfile.mkdtemp() + "/k"); ck("We have not tried this card" in F["SHEET.html"] and "PACKAGE_PIN W5" in F["blink.xdc"] and "-part xc7a35tcpg236-1" in F["build.tcl"] and F["blink.xdc"].count("PACKAGE_PIN") == 9, "Basys 3: the sheet says that it was not tried; clock and eight lights in the project")
k, out, F, why = K.make("xilinx-kc705", tempfile.mkdtemp() + "/k"); ck("blink.v" not in F and "clock" in why, "KC705: its clock is a pair, so a description only"); k, out, F, why = K.make("terasic-de0nano", tempfile.mkdtemp() + "/k"); ck('FAMILY "Cyclone IV E"' in F["blink.qsf"] and 'IO_STANDARD "3.3-V LVTTL"' in F["blink.qsf"], "DE0-Nano: family and level for Quartus")
S = open(H + "/cards/SWEEP.md").read(); ck(all("| %s |" % k in S for k in B) and "NOT BUILT" not in S and "no kit" not in S, "the sweep knows every card, and nothing failed in it")
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))
