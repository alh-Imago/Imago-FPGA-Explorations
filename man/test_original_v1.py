#!/usr/bin/env python3
"""test_original_v1.py: the MAN files brought across from the core project are unchanged, and their generators still write them (Tang: needs pip install apycula msgpack, and yosys)."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "original"); bad = 0
def say(ok, t): global bad; bad += not ok; print("  %-5s %s" % ("ok" if ok else "WRONG", t))
S = [l.split(None, 1) for l in open(O + "/SHA256SUMS").read().splitlines()]; h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
say(all(os.path.exists(O + "/" + p) and h(O + "/" + p) == s for s, p in S), "%d files unchanged" % len(S))
here = {os.path.relpath(os.path.join(d, f), O) for x in ("docs", "tools") for d, _, F in os.walk(O + "/" + x) for f in F if not f.endswith(".pyc")}; say(here == {p for _, p in S}, "none added, none missing")
core = next((p for p in (os.environ.get("CORE_REPO", ""), os.path.expanduser("~/Imago-Unicell-score"), "/home/claude/imago-unicell") if p and os.path.isdir(p + "/docs/man")), None)
if core: d = [p for s, p in S if not os.path.exists(core + "/" + p) or h(core + "/" + p) != s]; say(not d, "the same as in the core project" + (": differs " + ", ".join(d) if d else ""))
else: print("  -     core project not here: not compared")
path = lambda t: re.sub(r"read live from \S+", "read live from X", t)
for g, ref in (("gen_tang_nano_20k_man.py", "docs/man/archive/tang-nano-20k.man.v1_1.json"), ("gen_tang_nano_20k_man_v2.py", "docs/man/tang-nano-20k.man.json"), ("gen_kintex7_ypcb00338_man_v1.py", "docs/man/kintex7-ypcb00338.man.json")):
    t = tempfile.mkdtemp() + "/o"; shutil.copytree(O, t); r = subprocess.run([sys.executable, t + "/tools/man_gen/" + g], capture_output=True, text=True)
    out = t + ("/docs/man/tang-nano-20k.man.json" if "tang" in g else "/" + ref); say(r.returncode == 0 and path(open(out).read()) == path(open(O + "/" + ref).read()), g + " writes its file again (but for where yosys is installed)" if not r.returncode else g + ": " + r.stderr.strip()[-150:]); shutil.rmtree(os.path.dirname(t))
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))
