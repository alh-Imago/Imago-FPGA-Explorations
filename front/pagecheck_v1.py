#!/usr/bin/env python3
"""pagecheck_v1.py: reads a page of the user's and says what it asks for, so that it can be held against a design before it is opened. Only what stands in the HTML can be seen; a name used in a script alone is seen if the page says so:  <meta name="imago-needs" content="pressure, hours">"""
import os, re
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
PARTS = ("value", "text", "unit", "label", "at", "age", "raw", "why", "ok", "outside", "played")
class Look(HTMLParser):
    def __init__(s): super().__init__(convert_charrefs=True); s.boxes = []; s.needs = []; s.files = []; s.title = ""; s.intitle = False; s.js = []
    def handle_starttag(s, t, a):
        a = {k: v or "" for k, v in a}
        if "data-imago" in a: s.boxes.append(a["data-imago"])
        if t == "meta" and a.get("name", "").lower() == "imago-needs": s.needs += [x for x in re.split(r"[\s,]+", a.get("content", "")) if x]
        if t == "title": s.intitle = True
        if t == "script" and "src" in a: s.js.append(a["src"])
        for k in ("src", "href"):
            if k in a and (k == "src" or t == "link") or k == "href" and t == "a" and a.get(k, "").split("#")[0].endswith((".html", ".htm")): s.files.append(a.get(k, ""))
    handle_startendtag = handle_starttag
    def handle_endtag(s, t): s.intitle &= t != "title"
    def handle_data(s, d): s.title += d if s.intitle else ""
def look(root, f, names):
    """dict(file, title, uses [names], bad [what will not work], notes, size). root: the folder pages/ of the design; names: those of the design"""
    p = os.path.join(root, f); L = Look(); r = dict(file=f, title=f, uses=[], bad=[], notes=[], size=os.path.getsize(p))
    try: L.feed(open(p, encoding="utf-8").read()); L.close()
    except UnicodeDecodeError: r["bad"].append("it is not written in UTF-8: save it as UTF-8"); return r
    r["title"] = " ".join(L.title.split()) or f; use = {}
    for b in L.boxes:
        n, _, part = b.partition("."); use[n] = 1
        if part and part not in PARTS: r["bad"].append("asks for %s: there is no .%s (there are: %s)" % (b, part, ", ".join("." + x for x in PARTS[2:8])))
    for n in L.needs: use[n] = 1
    r["uses"] = [n for n in use if n in names]; miss = [n for n in use if n not in names]
    if miss: r["bad"].append("asks for %s: no value of this design has that name" % ", ".join("'%s'" % n for n in miss))
    js = [x for x in L.js if urlsplit(x).path.endswith("imago.js")]
    if use and not js: r["bad"].append('has boxes, but not the line that fills them: <script src="/imago.js"></script>')
    if not use: r["notes"].append("no box with a value was found in it")
    for x in js:
        if x != "/imago.js": r["notes"].append('take "/imago.js" in place of "%s": then the page works wherever it is stored' % x)
    far = []
    for x in dict.fromkeys(L.files):
        u = urlsplit(x)
        if u.scheme in ("data", "mailto", "blob") or x in js or not u.path or u.path == "/": continue
        if u.netloc or u.scheme: far.append(u.netloc or x); continue
        if u.path.startswith("/"): continue
        q = os.path.realpath(os.path.join(root, os.path.dirname(f), unquote(u.path)))
        if not q.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(q): r["bad"].append("asks for the file %s, which is not in pages/" % u.path)
    if far: r["notes"].append("takes something from the internet (%s): without it that part is missing" % ", ".join(sorted(set(far))))
    r["bad"] = list(dict.fromkeys(r["bad"])); return r
