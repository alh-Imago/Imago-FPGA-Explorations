#!/usr/bin/env python3
"""xmem_host_v1.py - PC side of the explorable memory on the Tang Nano 20K (xmem_top_tang_v1).
  python3 xmem_host_v1.py test   [PORT]          the card test, about a minute, ends in PASS or FAIL
  python3 xmem_host_v1.py watch  [PORT]          run the card's own sensors and print readings as blocks arrive (Ctrl-C stops)
  python3 xmem_host_v1.py record FILE [PORT]     the same, but save the blocks to FILE (Ctrl-C stops)
  python3 xmem_host_v1.py show   FILE [sensor]   list the readings in a saved file
  python3 xmem_host_v1.py test   --sim           the same test against the Verilog itself (needs Icarus Verilog)
PORT defaults to the last /dev/ttyUSB*. Linux, no extra Python packages."""
import datetime, glob, os, re, select, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); WORDS = 41

# ------------------------------------------------------------------ links
class SerialPort:
    sim = False
    def __init__(s, dev):
        import termios
        s.fd = os.open(dev, os.O_RDWR | os.O_NOCTTY); a = termios.tcgetattr(s.fd)
        a[0] = a[1] = a[3] = 0; a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL; a[4] = a[5] = termios.B115200
        a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(s.fd, termios.TCSANOW, a); time.sleep(0.3); termios.tcflush(s.fd, termios.TCIOFLUSH)
    def write(s, b):
        while b: b = b[os.write(s.fd, b):]
    def read(s, n, timeout=2.0):
        r = b""; end = time.time() + timeout
        while len(r) < n:
            left = end - time.time()
            if left <= 0 or not select.select([s.fd], [], [], left)[0]: break
            r += os.read(s.fd, n - len(r))
        return r
    def sleep(s, t): time.sleep(t)

class SimPort:
    """talks to the simulated card; its millisecond is shortened (MS clocks), so sleep() is scaled the same way"""
    sim = True; MS = 400
    def __init__(s):
        r = HERE + "/../rtl/"; out = "/tmp/xmem_link_%d.vvp" % os.getpid()
        subprocess.check_call(["iverilog", "-g2005", "-Ptb_link_v1.MS=%d" % s.MS, "-Ptb_link_v1.CPB=8", "-o", out, HERE + "/../tests/tb_link_v1.v", HERE + "/../build/xmem_top_tang_v1.v"]
            + [r + f for f in ("xmem_live_v2.v", "xmem_store_v1.v", "wf_bram_v1.v", "board_uart_rx.v", "board_uart_tx.v")])
        s.p = subprocess.Popen(["vvp", "-n", out], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def write(s, b): s.p.stdin.write("".join("w %02x\n" % x for x in b)); s.p.stdin.flush()
    def _r(s, n, us): s.p.stdin.write("r %d %d\n" % (n, us)); s.p.stdin.flush(); return bytes.fromhex(s.p.stdout.readline().strip())
    def read(s, n, timeout=2.0): return s._r(n, int(timeout * 20000))
    def sleep(s, t): s._r(0, 0); s._idle(t)
    def _idle(s, t):
        left = int(t * 1000 * s.MS / 27)
        s.pend = s._r(60000, left); assert not s.pend, "bytes nobody asked for: %r" % s.pend

class Card:
    def __init__(s, port): s.p = port
    def ask(s, b, n):
        s.p.write(b); r = s.p.read(n)
        if len(r) != n: raise SystemExit("FAIL: no full answer to %r: %d of %d bytes %r" % (b[:1], len(r), n, r[:20]))
        return r
    def version(s):
        for _ in range(3):                       # a freshly opened port can hold old bytes
            s.p.write(b"V"); r = s.p.read(14, 1.0)
            if len(r) == 14 and r[:6] == b"VXMEM2": return "%08x" % int.from_bytes(r[9:13], "little"), r[13]
            s.p.read(500, 0.5)
        raise SystemExit("FAIL: this is not the xmem2 design (answer %r). Is it loaded, and is this the right port?" % r)
    def ok(s, b): assert s.ask(b, 1) == b".", b
    def status(s):
        r = s.ask(b"S", 9); return dict(now=int.from_bytes(r[1:5], "little"), waiting=r[5], lost=int.from_bytes(r[6:8], "little"), flags=r[8])
    def many(s, cmds):
        """send commands in lots of at most 60 bytes, the card's command buffer is 64"""
        lot, n = b"", 0
        for c in list(cmds) + [None]:
            if c is None or len(lot) + len(c) > 60:
                if n:
                    r = s.ask(lot, n)
                    if r != b"." * n: raise SystemExit("FAIL: bad answers %r to %r" % (r, lot))
                lot, n = b"", 0
            if c: lot += c; n += 1
    def peek(s):
        """the oldest block, still kept on the card: (number, words) or None"""
        r = s.ask(b"B", 2)
        if r[1] == 0: return None
        q = s.p.read(168)
        if len(q) != 168: raise SystemExit("FAIL: block cut short, %d of 168 bytes" % len(q))
        if sum(q[:166]) & 0xffff != int.from_bytes(q[166:], "little"): raise SystemExit("FAIL: block arrived damaged")
        return int.from_bytes(q[:2], "little"), [int.from_bytes(q[2+4*i:6+4*i], "little") for i in range(WORDS)]
    def done(s, num): return s.ask(b"K" + num.to_bytes(2, "little"), 1) == b"."
    def drain(s, into):
        k = 0
        while True:
            b = s.peek()
            if b is None: return k
            if not s.done(b[0]): raise SystemExit("FAIL: the card would not free block %d" % b[0])
            into.append(b); k += 1

# ------------------------------------------------------------------ blocks
def rows_of(words):
    """-> [(sensor, link, [(time, value) x 8]), ...], from the layout in rtl/xmem_live_v2.v"""
    T = words[0]; out = []
    for r in range(8):
        h = words[1 + r*5]; T += h >> 3 & 2047; t = T; cells = []
        for i in range(7, -1, -1):
            c = words[2 + r*5 + i//2] >> 16*(i % 2) & 0xffff; cells.append((t, c & 255)); t -= c >> 8
        out.append((h & 7, h >> 16, cells[::-1]))
    return out

def wanted(events, end):
    """what each sensor's row must hold: the changes, and a repeat after every 255 silent ticks"""
    W = {}
    for t, s, v in events:
        L = W.setdefault(s, [])
        while L and t - L[-1][0] >= 255: L.append((L[-1][0] + 255, L[-1][1]))
        if not L or L[-1][1] != v: L.append((t, v))
    for L in W.values():
        while end - L[-1][0] >= 255: L.append((L[-1][0] + 255, L[-1][1]))
    return W

def compare(blocks, events, end, lost=0):
    """every row must equal the wanted one, in order; at most `lost` rows may be missing. -> readings checked"""
    W = {s: [L[i:i+8] for i in range(0, len(L) - 7, 8)] for s, L in wanted(events, end).items()}
    pos = dict.fromkeys(W, 0); last = {}; miss = 0
    for k, (num, words) in enumerate(blocks):
        if num != k + 1: raise SystemExit("FAIL: block %d came where %d was expected" % (num, k + 1))
        for r, (s, link, cells) in enumerate(rows_of(words)):
            while pos[s] < len(W[s]) and W[s][pos[s]] != cells: pos[s] += 1; miss += 1
            if pos[s] == len(W[s]) or miss > lost: raise SystemExit("FAIL: block %d row %d sensor %d is wrong: %r" % (num, r, s, cells))
            if link != last.get(s, 0): raise SystemExit("FAIL: block %d row %d has a wrong link" % (num, r))
            pos[s] += 1; last[s] = num << 3 | r
    left = sum(len(W[s]) - pos[s] for s in W)
    return len(blocks) * 64, miss, left

MASK = (7, 7, 15, 31, 63, 127, 255, 2047); BASE = (110, 4, 30, 70, 45, 20, 0, 90); SPREAD = (31, 15, 7, 15, 3, 3, 1, 7)
def own_sensors(end):
    """the readings the card's own sensors make, ticks 1 to end"""
    x = 0xACE1; E = []
    for t in range(1, end + 1):
        for s in range(8):
            if t & MASK[s] == 0:
                x ^= x << 7 & 0xffff; x ^= x >> 9; x ^= x << 8 & 0xffff; E.append((t, s, BASE[s] + (x & SPREAD[s]) & 255))
    return E

# ------------------------------------------------------------------ the test
def test(card, say):
    date, nblk = card.version(); say("card answers: XMEM2, built %s, %d blocks" % (date, nblk)); t0 = time.time()

    ev = [tuple(map(int, l.split())) for l in open(HERE + "/../tests/events_sim.txt")]
    if card.p.sim: ev = ev[:2000]
    card.ok(b"C"); got = []; T = 0; lot = []; rate = time.time()
    for t, s, v in ev:
        while T < t: n = min(255, t - T); lot.append(b"N" + bytes([n])); T += n
        lot.append(b"D" + bytes([s, v]))
        if len(lot) > 600: card.many(lot); lot = []; card.drain(got)
    card.many(lot); card.drain(got); st = card.status()
    if st != dict(now=T, waiting=0, lost=0, flags=0): raise SystemExit("FAIL: status after the replay %r" % st)
    n, miss, left = compare(got, ev, T)
    if left > 7: raise SystemExit("FAIL: %d rows never came" % left)
    say("1. simulator readings replayed: %d readings in %d blocks, 0 wrong (%.1f s)" % (n, len(got), time.time() - rate))

    card.ok(b"C"); ev = [(t, s, t*7 + s & 255) for t in range(300) for s in range(8)]; lot = []
    for i, (t, s, v) in enumerate(ev):
        if i and t != ev[i-1][0]: lot.append(b"N\x01")
        lot.append(b"D" + bytes([s, v]))
    card.many(lot); st = card.status(); full = 300 // 8 * 8 - nblk * 8
    if (st["waiting"], st["lost"], st["flags"]) != (nblk, full, 0): raise SystemExit("FAIL: full buffer, expected %d waiting and %d rows lost, got %r" % (nblk, full, st))
    a, b = card.peek(), card.peek()
    if a != b or card.done(a[0] + 1) or card.status()["waiting"] != nblk: raise SystemExit("FAIL: a block changed or was freed when it should not be")
    got = []; card.drain(got); n, miss, left = compare(got, ev, 299, full)
    say("2. buffer filled with nobody reading: %d blocks kept, %d rows dropped and counted, 0 wrong; a block can be read twice" % (nblk, full))

    for name, secs, pause in (("read all the time", 3 if card.p.sim else 20, 0), ("PC away for 2 s", 2, 2), ("PC away for 8 s", 2, 8)):
        card.ok(b"C"); got = []; card.ok(b"M\x02"); el = 0.0; first = time.time()
        while el < secs:
            card.p.sleep(0.05); el = el + 0.05 if card.p.sim else time.time() - first; card.drain(got)
        if pause: card.p.sleep(pause)
        held = card.status()["waiting"]; card.drain(got); card.p.sleep(1); card.drain(got)
        card.ok(b"M\x00"); card.drain(got); st = card.status()
        if st["flags"]: raise SystemExit("FAIL: overrun flags %d" % st["flags"])
        if (st["lost"] > 0) != (pause == 8): raise SystemExit("FAIL: %d rows lost" % st["lost"])
        n, miss, left = compare(got, own_sensors(st["now"]), st["now"], st["lost"])
        if left + miss - st["lost"] > 7: raise SystemExit("FAIL: rows unaccounted for")
        say("3. card's own sensors, %s: %d ms, %d readings, %d blocks held at most after the pause, %d rows lost, 0 wrong" % (name, st["now"], n, held, st["lost"]))
    say("RESULT: PASS (%.0f s)" % (time.time() - t0))

def last_port():
    P = sorted(glob.glob("/dev/ttyUSB*"), key=lambda p: int(re.sub(r"\D", "", p) or 0))
    if not P: raise SystemExit("no /dev/ttyUSB* found: is the Tang plugged in?")
    return P[-1]

def main():
    a = [x for x in sys.argv[1:] if x != "--sim"]; sim = "--sim" in sys.argv
    if not a or a[0] not in ("test", "watch", "record", "show"): raise SystemExit(__doc__)
    if a[0] == "show":
        raw = open(a[1], "rb").read(); L = []
        for i in range(0, len(raw) - 165, 166):
            q = raw[i:i+166]; L += [(t, s, v) for s, _, c in rows_of([int.from_bytes(q[2+4*j:6+4*j], "little") for j in range(WORDS)]) for t, v in c]
        for t, s, v in sorted(L):
            if len(a) < 3 or s == int(a[2]): print("%10.3f s  sensor %d  %3d" % (t / 1000, s, v))
        return
    dev = a[2 if a[0] == "record" else 1] if len(a) > (2 if a[0] == "record" else 1) else None
    card = Card(SimPort() if sim else SerialPort(dev or last_port()))
    if a[0] == "test":
        log = []
        def say(x): print(x, flush=True); log.append(x)
        say("# %s %s" % (datetime.datetime.now().isoformat(timespec="seconds"), "simulated card" if sim else "Tang Nano 20K"))
        try: test(card, say)
        except SystemExit as e: say(str(e)); raise SystemExit(1)
        finally: open(HERE + "/xmem_results.txt", "a").write("\n".join(log) + "\n")
        return
    f = open(a[1], "wb") if a[0] == "record" else None
    print("card answers: XMEM2, built %s, %d blocks. Ctrl-C stops." % card.version()); card.ok(b"C"); card.ok(b"M\x02"); n = 0
    try:
        while True:
            got = []; card.drain(got)
            for num, w in got:
                n += 1
                if f: f.write(num.to_bytes(2, "little") + b"".join(x.to_bytes(4, "little") for x in w)); f.flush()
                else:
                    for s, _, c in rows_of(w): print("block %-5d sensor %d  %9.3f to %9.3f s  %s" % (num, s, c[0][0]/1000, c[-1][0]/1000, " ".join("%3d" % v for _, v in c)))
            if f and got: st = card.status(); print("\r%d blocks, %d readings saved, %d rows lost " % (n, n*64, st["lost"]), end="", flush=True)
            time.sleep(0.05)
    except KeyboardInterrupt: print("\nstopped")

if __name__ == "__main__": main()
