"""pair_v1.py: how page_v1.py (page 1) and use_v1.py (pages 2 and 3) find each other on this PC, whichever was started first. Each leaves a note with its address and a secret, readable by this user only."""
import hashlib, http.client, json, os, re, secrets, stat, subprocess, sys, tempfile, threading
H = os.path.dirname(os.path.abspath(__file__)); LOCK = threading.Lock(); CHILD = {}
MADE = os.path.abspath(os.environ.get("IMAGO_MADE", H + "/made")); WHAT = dict(page=("page_v1.py", r"the page is at  (http://\S+)", 8137), use=("use_v1.py", r"your pages are at  (http://\S+)", 8138))
def note(kind): return "%s/imago_%d_%s_%s.json" % (tempfile.gettempdir(), os.getuid(), hashlib.sha256(MADE.encode()).hexdigest()[:12], kind)
class Busy(Exception): pass
def leave(kind, port):
    """writes the note; gives the secret"""
    s = secrets.token_urlsafe(24); n = note(kind)
    try: os.remove(n)
    except FileNotFoundError: pass
    with os.fdopen(os.open(n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "w") as f: json.dump(dict(port=port, secret=s), f)
    return s
def gone(kind, secret):
    try:
        if json.load(open(note(kind)))["secret"] == secret: os.remove(note(kind))
    except (OSError, ValueError, KeyError): pass
def call(kind, body=None, wait=12):
    """asks the other program; None if it does not run"""
    try:
        with open(note(kind)) as f:
            i = os.fstat(f.fileno())
            if i.st_uid != os.getuid() or stat.S_IMODE(i.st_mode) & 0o077: return None
            n = json.load(f); port, s = int(n["port"]), str(n["secret"])
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=wait); c.request("POST", "/api/pair", json.dumps(body or {}), {"X-Pair": s}); r = c.getresponse(); t = json.loads(r.read())
    except (OSError, ValueError, KeyError, http.client.HTTPException): return None
    if r.status == 409: raise Busy(t.get("error", "not now"))
    return dict(t, url="http://127.0.0.1:%d" % port) if r.status == 200 else None
def need(kind):
    """the address of the other program, started if it does not run yet"""
    with LOCK:
        r = call(kind)
        if r: return r["url"]
        f, says, first = WHAT[kind]; first = int(os.environ.get("IMAGO_PORT_" + kind.upper(), first))
        if not os.path.exists(H + "/" + f): raise Busy("%s is not beside this program" % f)
        for n in range(first, first + 10):
            p = subprocess.Popen([sys.executable, H + "/" + f, "--no-browser", "--port", str(n)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=sys.stderr, text=True, env=dict(os.environ, IMAGO_MADE=MADE)); l = p.stdout.readline(); m = re.match(says, l)
            if m: CHILD[kind] = p; threading.Thread(target=p.stdout.read, daemon=True).start(); return m[1]
            p.wait(10)
            if "is taken" not in l: raise Busy("%s did not start: %s" % (f, l.strip()))
        raise Busy("no free port for %s between %d and %d" % (f, first, first + 9))
def end():
    for p in CHILD.values():
        if p.poll() is None: p.terminate(); p.wait(10)
