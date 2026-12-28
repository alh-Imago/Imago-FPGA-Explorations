#!/usr/bin/env python3
"""xmem_host_v3.py - PC side of the explorable memory with the SD card, Tang Nano 20K (xmem_top_tang_v3)
  python3 xmem_host_v3.py card                    what the SD card is and what is on it (reads only)
  python3 xmem_host_v3.py erase                   make the SD card ready for logging. EVERYTHING ON IT IS LOST; it asks first
  python3 xmem_host_v3.py test                    the test, about 2 minutes; the SD part needs an erased card and adds 4 runs to it
  python3 xmem_host_v3.py speed [MINUTES]         how fast and how even the SD card is: logs at full pace (default 5 minutes, adds a run)
  python3 xmem_host_v3.py log                     start logging the card's own sensors and leave: the PC can go away
  python3 xmem_host_v3.py stop                    end logging
  python3 xmem_host_v3.py runs                    list the runs on the SD card
  python3 xmem_host_v3.py at RUN SECONDS          what every sensor read at that moment of a run
  python3 xmem_host_v3.py show RUN [SENSOR]       every reading of a run
  python3 xmem_host_v3.py test --sim              the test against the Verilog and a simulated SD card (Icarus Verilog)
Add --port /dev/ttyUSB1 to choose the port; otherwise the last /dev/ttyUSB* is used. Linux, no extra packages."""
import bisect, datetime, glob, os, re, select, subprocess, sys, time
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
        subprocess.check_call(["iverilog", "-g2005", "-Ptb_link_v3.MS=%d" % s.MS, "-Ptb_link_v3.CPB=8", "-s", "tb_link_v3", "-o", out, HERE + "/../tests/tb_link_v3.v", HERE + "/../tests/sd_card_model_v2.v", HERE + "/../build/xmem_top_tang_v3.v"]
            + [r + f for f in ("xmem_live_v3.v", "xmem_sdlog_v2.v", "sd_spi_v1.v", "xmem_store_v2.v", "board_uart_rx.v", "board_uart_tx.v")])
        s.p = subprocess.Popen(["vvp", "-n", out], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def write(s, b): s.p.stdin.write("".join("w %02x\n" % x for x in b)); s.p.stdin.flush()
    def refuse(s, n): s.p.stdin.write("f %d\n" % n); s.p.stdin.flush()
    def _r(s, n, us): s.p.stdin.write("r %d %d\n" % (n, us)); s.p.stdin.flush(); return bytes.fromhex(s.p.stdout.readline().strip())
    def read(s, n, timeout=2.0): return s._r(n, int(timeout * 20000))
    def sleep(s, t): s._r(0, 0); s._idle(t)
    def _idle(s, t):
        left = int(t * 1000 * s.MS / 27)
        s.pend = s._r(60000, left); assert not s.pend, "bytes nobody asked for: %r" % s.pend

class Card:
    def __init__(s, port): s.p = port; s.reads = 0
    def ask(s, b, n):
        s.p.write(b); r = s.p.read(n)
        if len(r) != n: raise SystemExit("FAIL: no full answer to %r: %d of %d bytes %r" % (b[:1], len(r), n, r[:20]))
        return r
    def version(s):
        for _ in range(3):                       # a freshly opened port can hold old bytes
            s.p.write(b"V"); r = s.p.read(14, 1.0)
            if len(r) == 14 and r[:6] == b"VXMEM4": return "%08x" % int.from_bytes(r[9:13], "little"), r[13]
            s.p.read(500, 0.5)
        raise SystemExit("FAIL: this is not the xmem4 design (answer %r). Is it loaded, and is this the right port?" % r)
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
    # ---- the SD card
    def sd(s):
        r = s.ask(b"Q", 14); g = lambda a, b: int.from_bytes(r[a:b], "little")
        return dict(ready=r[1] & 1, error=r[1] >> 1 & 1, logging=r[1] >> 2 & 1, gave_up=r[1] >> 3 & 1, code=r[2], cmd=r[3], rx=r[4], next=g(5, 9), slowest_ms=g(9, 13) / 27000, retries=r[13])
    def wake(s):
        """wait for an SD card that is still starting, and start one again that failed or was pushed back in -> its state"""
        for k in range(12):
            q = s.sd()
            if q["ready"] or q["logging"]: return q
            if q["error"]: s.p.write(b"R\0\0\0\0"); r = s.p.read(2, 5.0); r == b"R\x01" and s.p.read(512)   # a read starts the card up again
            else: s.p.sleep(0.25)
        return s.sd()
    def pace(s):
        r = s.ask(b"H", 20); return dict(writes=int.from_bytes(r[1:5], "little"), slower=[int.from_bytes(r[5+2*i:7+2*i], "little") for i in range(7)], most=r[19])
    def read_sector(s, n):
        s.reads += 1; s.p.write(b"R" + n.to_bytes(4, "little")); r = s.p.read(2, 5.0)
        if r != b"R\x01": raise SystemExit("FAIL: SD sector %d could not be read (%r, %r)" % (n, r, s.sd() if len(r) == 2 else ""))
        q = s.p.read(512)
        if len(q) != 512: raise SystemExit("FAIL: sector cut short, %d of 512 bytes" % len(q))
        return q
    def write_sector(s, n, q):
        s.many([b"P" + bytes([i]) + q[4*i:4*i+4] for i in range(128)])
        s.p.write(b"W" + n.to_bytes(4, "little") + b"OK"); r = s.p.read(1, 5.0)
        if r != b".": raise SystemExit("FAIL: SD sector %d could not be written (%r, %r)" % (n, r, s.sd()))
    def log_on(s, sector, fmt): s.ok(b"L" + sector.to_bytes(4, "little") + int(time.time()).to_bytes(4, "little") + fmt.to_bytes(2, "little"))
    def log_off(s):
        s.p.write(b"E"); r = s.p.read(1, 10.0)
        if r != b".": raise SystemExit("FAIL: logging did not end: %r" % r)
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
    """-> [(sensor, link, [(time, value) x 8]), ...], from the layout in rtl/xmem_live_v3.v"""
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

# ------------------------------------------------------------------ the SD card as a store of runs
DISK_BASE = 65536                                      # first sector used (32 MB in). Holds the format mark, runs follow
label = lambda n: (n - 1) % 8191 + 1               # the 13-bit number the card gives block n: 8191 is followed by 1, 0 means none
class Store:
    """Finds things on the SD card by reading as few sectors as it can. Sector layout: rtl/xmem_sdlog_v2.v"""
    def __init__(s, card):
        s.c = card; s.base = DISK_BASE; s.cache = {}; q = card.read_sector(s.base)
        s.fmt = int.from_bytes(q[12:14], "little") if q[:12] == b"XMEM-FORMAT1" else None
    def need(s):
        if s.fmt is None: raise SystemExit("This SD card has not been made ready. Look at it with 'card', then use 'erase'.")
        return s
    def erase(s):
        old = s.fmt or 0; new = old
        while new == old: new = int.from_bytes(os.urandom(2), "little") or 1
        s.c.write_sector(s.base, b"XMEM-FORMAT1" + new.to_bytes(2, "little") + b"\0" * 498); s.fmt = new; s.cache = {}
        q = s.c.read_sector(s.base)
        if q[:14] != b"XMEM-FORMAT1" + new.to_bytes(2, "little"): raise SystemExit("FAIL: the format mark did not read back")
    def get(s, n):
        """sector n -> dict, or None if it holds nothing from this format"""
        if n in s.cache: return s.cache[n]
        w = [int.from_bytes(b, "little") for b in (lambda q: [q[i:i+4] for i in range(0, 512, 4)])(s.c.read_sector(n))]
        if w[0] != (0x584D << 16 | s.fmt) or w[2] != n: return None
        k = w[4] >> 30; use = w[:4] + w[5:5 + 41*k]
        if k == 0 or sum((x >> 16) + (x & 0xffff) for x in use) & 0xffff != w[4] & 0xffff: raise SystemExit("FAIL: SD sector %d is damaged (its sum is wrong)" % n)
        first = 3 * (n - w[3]) + 1
        if label(first) != (w[4] >> 16 & 8191): raise SystemExit("FAIL: SD sector %d has block %d, expected %d" % (n, w[4] >> 16 & 8191, first))
        d = dict(n=n, unix=w[1], run=w[3], blocks=[(first + i, w[5 + 41*i:46 + 41*i]) for i in range(k)])
        if len(s.cache) > 200: s.cache.clear()
        s.cache[n] = d; return d
    def end(s):
        """first free sector: double the step, then halve the gap"""
        lo, step = s.base, 1
        while s.get(lo + step): lo += step; step *= 2
        hi = lo + step
        while hi - lo > 1:
            m = (lo + hi) // 2
            if s.get(m): lo = m
            else: hi = m
        return hi
    def runs(s):
        R = []; e = s.end()
        while e > s.base + 1: d = s.get(e - 1); R.append((d["run"], e, d["unix"])); e = d["run"]
        return R[::-1]
    def at(s, first, end, T):
        """the last reading at or before tick T of every sensor -> {sensor: (time, value)}"""
        fin = lambda n: rows_of(s.get(n)["blocks"][-1][1])[-1][2][-1][0]       # time of a sector's last row
        lo, hi = first, end                                                    # first sector that ends at T or later
        while lo < hi:
            m = (lo + hi) // 2
            if fin(m) >= T: hi = m
            else: lo = m + 1
        out = {}; done = set(); n = lo
        def last(cells): return max((c for c in cells if c[0] <= T), default=None)
        while n < end and len(done) < 8:                                       # forward: each sensor's first row that ends after T
            for num, w in s.get(n)["blocks"]:
                for sn, link, cells in rows_of(w):
                    if sn in done or cells[-1][0] < T: continue
                    done.add(sn); c = last(cells)
                    if c is None and link:                                     # T is before this row: follow its link back
                        b = num - (label(num) - (link >> 3)) % 8191; c = rows_of(s.get(first + (b - 1) // 3)["blocks"][(b - 1) % 3][1])[link & 7][2][-1]
                    if c: out[sn] = c
            n += 1
        s.tail = set(range(8)) - done                                          # nothing later stored: there may have been newer readings that were lost
        n = lo if lo < end else end - 1
        while n >= first and len(done) < 8:                                    # sensors with no later row: the newest one they have
            for num, w in reversed(s.get(n)["blocks"]):
                for sn, link, cells in reversed(rows_of(w)):
                    if sn not in done and last(cells): done.add(sn); out[sn] = last(cells)
            n -= 1
        return out

MASK = (7, 7, 15, 31, 63, 127, 255, 2047); BASE = (110, 4, 30, 70, 45, 20, 0, 90); SPREAD = (31, 15, 7, 15, 3, 3, 1, 7)
def own_sensors(end, fast=False):
    """the readings the card's own sensors make, ticks 1 to end (fast: all 8 at every tick)"""
    x = 0xACE1; E = []
    for t in range(1, end + 1):
        for s in range(8):
            if fast or t & MASK[s] == 0:
                x ^= x << 7 & 0xffff; x ^= x >> 9; x ^= x << 8 & 0xffff; E.append((t, s, BASE[s] + (x & SPREAD[s]) & 255))
    return E

# ------------------------------------------------------------------ the test
def pace_line(h, q):
    return "%d writes, slowest %.1f ms; " % (h["writes"], q["slowest_ms"]) + ", ".join("%d over %d ms" % (n, ms) for n, ms in zip(h["slower"], (2, 5, 10, 20, 50, 100, 250)))

def test(card, say):
    date, nblk = card.version(); say("card answers: XMEM4, built %s, %d blocks" % (date, nblk)); t0 = time.time()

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

    card.ok(b"C"); rows = (nblk + 13) * 8; ev = [(t, s, t*7 + s & 255) for t in range(rows) for s in range(8)]; lot = []
    for i, (t, s, v) in enumerate(ev):
        if i and t != ev[i-1][0]: lot.append(b"N\x01")
        lot.append(b"D" + bytes([s, v]))
    card.many(lot); st = card.status(); full = rows - nblk * 8
    if (st["waiting"], st["lost"], st["flags"]) != (nblk, full, 0): raise SystemExit("FAIL: full buffer, expected %d waiting and %d rows lost, got %r" % (nblk, full, st))
    a, b = card.peek(), card.peek()
    if a != b or card.done(a[0] + 1) or card.status()["waiting"] != nblk: raise SystemExit("FAIL: a block changed or was freed when it should not be")
    got = []; card.drain(got); n, miss, left = compare(got, ev, rows - 1, full)
    say("2. buffer filled with nobody reading: %d blocks kept, %d rows dropped and counted, 0 wrong; a block can be read twice" % (nblk, full))

    st = card.wake()
    if not st["ready"]: raise SystemExit("FAIL: the SD card does not answer (code %d, command %d, last byte %02x). Push it in again and retry. The memory itself passed." % (st["code"], st["cmd"], st["rx"]))
    sim = card.p.sim; store = Store(card)
    if sim: store.erase()
    store.need(); e = store.end(); say("3. SD card ready, %d sectors used so far" % (e - store.base - 1))

    card.ok(b"C"); card.log_on(e, store.fmt); card.ok(b"M\x02")
    if sim: card.p.refuse(1)
    card.p.sleep(3 if sim else 25)                                              # nobody reads anything for longer than the buffer lasts
    for k in range(3 if sim else 15): card.p.sleep(0.2); store.get(e + k % 3); store.cache.clear()   # read sectors back while it logs
    card.ok(b"M\x00"); card.log_off(); st = card.status(); q = card.sd()
    if q["gave_up"] or st["lost"] or st["flags"] or st["waiting"]: raise SystemExit("FAIL: logging: %r %r" % (st, q))
    if sim and q["retries"] != 1: raise SystemExit("FAIL: the refused write was not tried again: %r" % q)
    got = [b for n in range(e, q["next"]) for b in store.get(n)["blocks"]]
    ev = own_sensors(st["now"]); n, miss, left = compare(got, ev, st["now"])
    if left > 7: raise SystemExit("FAIL: %d rows never came" % left)
    if store.get(q["next"]) is not None: raise SystemExit("FAIL: something valid after the end of the run")
    say("4. logged with the PC away, old sectors read back meanwhile: %d ms, %d readings in %d sectors, 0 rows lost, 0 wrong; slowest write %.1f ms, %d write(s) tried again" % (st["now"], n, q["next"] - e, q["slowest_ms"], q["retries"]))

    on = {}
    for _, words in got:
        for sn, _, cells in rows_of(words): on.setdefault(sn, []).extend(cells)
    import random; rnd = random.Random(1); worst = total = 0; m = 6 if sim else 40
    for i in range(m):
        T = rnd.randrange(st["now"]); store.cache.clear(); r0 = card.reads; a = store.at(e, q["next"], T); used = card.reads - r0; worst = max(worst, used); total += used
        for sn, L in on.items():
            k = bisect.bisect_right(L, (T, 999)) - 1; true = L[k] if k >= 0 else None
            if a.get(sn) != true: raise SystemExit("FAIL: at %d ms sensor %d: got %r, should be %r" % (T, sn, a.get(sn), true))
    say("5. %d random moments looked up on the SD card: all 8 sensors right each time, %.1f sector reads on average, %d at most" % (m, total / m, worst))

    for k in (1, 2):                                                           # two short runs behind it
        e2 = store.end(); card.ok(b"C"); card.log_on(e2, store.fmt); card.ok(b"M\x02"); card.p.sleep(1.5); card.ok(b"M\x00"); card.log_off()
        if card.sd()["gave_up"] or card.sd()["next"] <= e2: raise SystemExit("FAIL: short run %d: %r" % (k, card.sd()))
    store.cache.clear(); R = store.runs()
    if [r[0] for r in R[-3:]] != [e, q["next"], R[-1][0]] or R[-1][1] != store.end(): raise SystemExit("FAIL: run list %r" % (R[-3:],))
    say("6. two more runs added behind it, and all found again from the card alone: %d run(s) on it" % len(R))
    e2 = store.end(); secs = 1.5 if sim else 20; card.ok(b"C"); card.log_on(e2, store.fmt); card.ok(b"M\x03"); card.p.sleep(secs); card.ok(b"M\x00"); card.log_off()
    st = card.status(); q = card.sd(); h = card.pace()
    if q["gave_up"] or st["flags"] or (st["lost"] > 0) != sim: raise SystemExit("FAIL: at full pace: %r %r %r" % (st, q, h))
    got = [b for n in range(e2, q["next"]) for b in store.get(n)["blocks"]]; n, miss, left = compare(got, own_sensors(st["now"], True), st["now"], st["lost"])   # the simulated millisecond is so short that rows must be lost there
    if not 0 <= left + miss - st["lost"] <= 7: raise SystemExit("FAIL: %d rows unaccounted for" % (left + miss - st["lost"]))
    say("7. full pace: %d readings in %.1f s (%.0f a second), %d rows lost, all read back, 0 wrong; at most %d of %d blocks waiting" % (n, st["now"] / 1000, n * 1000 / st["now"], st["lost"], h["most"], nblk))
    say("   " + pace_line(h, q))
    if sim:
        card.p.refuse(3); card.ok(b"C"); card.log_on(store.end(), store.fmt); card.ok(b"M\x02"); card.p.sleep(3); q = card.sd(); card.ok(b"M\x00")
        if not q["gave_up"] or q["logging"] or card.status()["waiting"] == 0: raise SystemExit("FAIL: a card that keeps refusing: %r" % q)
        say("8. (simulation only) a card that keeps refusing writes: logging stops, says so, and the blocks stay in memory")
    say("RESULT: PASS (%.0f s)" % (time.time() - t0))

def last_port():
    P = sorted(glob.glob("/dev/ttyUSB*"), key=lambda p: int(re.sub(r"\D", "", p) or 0))
    if not P: raise SystemExit("no /dev/ttyUSB* found: is the Tang plugged in?")
    return P[-1]

def main():
    a = sys.argv[1:]; sim = "--sim" in a; a = [x for x in a if x != "--sim"]; dev = None
    if "--port" in a: i = a.index("--port"); dev = a[i+1]; del a[i:i+2]
    if not a or a[0] not in ("card", "erase", "test", "speed", "log", "stop", "runs", "at", "show"): raise SystemExit(__doc__)
    card = Card(SimPort() if sim else SerialPort(dev or last_port()))
    if a[0] == "test":
        log = []
        def say(x): print(x, flush=True); log.append(x)
        say("# %s %s" % (datetime.datetime.now().isoformat(timespec="seconds"), "simulated card" if sim else "Tang Nano 20K"))
        try: test(card, say)
        except SystemExit as e: say(str(e)); raise SystemExit(1)
        finally: open(HERE + "/xmem_results.txt", "a").write("\n".join(log) + "\n")
        return
    card.version(); q = card.wake()
    if a[0] == "stop":
        if not q["logging"]: print("it was not logging" + (": it gave up on the SD card (code %d)" % q["code"] if q["gave_up"] else ""))
        card.ok(b"M\x00"); card.log_off(); st = card.status(); print("stopped after %.1f s; %d rows lost. The last few readings of each sensor that had not filled a block are not on the card." % (st["now"] / 1000, st["lost"])); return
    if q["logging"]: raise SystemExit("It is logging now (next sector %d). Use 'stop' first." % q["next"])
    if not q["ready"]: raise SystemExit("The SD card does not answer (code %d, command %d, last byte %02x). Push it in again and retry." % (q["code"], q["cmd"], q["rx"]))
    store = Store(card)
    if a[0] in ("card", "erase"):
        q0 = card.read_sector(0); used = q0[510:512] == b"\x55\xaa"
        print("The SD card answers. " + ("It is ready for logging." if store.fmt is not None else "It has not been made ready for logging."))
        if used:
            parts = [(q0[446+16*i+4], int.from_bytes(q0[446+16*i+8:446+16*i+12], "little"), int.from_bytes(q0[446+16*i+12:446+16*i+16], "little")) for i in range(4)]
            print("It has a partition table or a file system on it, so it may hold files:")
            for t, st, ln in parts:
                if t and ln: print("   type %02x, %.1f GB" % (t, ln * 512 / 1e9))
        if a[0] == "card": raise SystemExit(0 if store.fmt is not None else 3)
        print("\nLogging writes straight onto the card from 32 MB in. Files there would be destroyed, and earlier runs forgotten.")
        if input("Type ERASE to go ahead: ").strip() != "ERASE": raise SystemExit("Nothing was written.")
        store.erase(); print("Done. The card is ready for logging."); return
    store.need()
    if a[0] == "log":
        e = store.end(); card.ok(b"C"); card.log_on(e, store.fmt); card.ok(b"M\x02")
        print("Logging from sector %d. Leave the Tang powered; the PC is not needed. End it with 'stop'." % e); return
    if a[0] == "speed":
        mins = float(a[1]) if len(a) > 1 else 5; e = store.end(); card.ok(b"C"); card.log_on(e, store.fmt); card.ok(b"M\x03"); t0 = time.time(); el = 0
        try:
            while el < mins * 60:
                step = min(10, mins * 60 - el); card.p.sleep(step); el = el + step if sim else time.time() - t0; h = card.pace(); q = card.sd()
                print("%4.0f s  at most %d blocks waiting, %d rows lost;  %s" % (el, h["most"], card.status()["lost"], pace_line(h, q)), flush=True)
                if q["gave_up"]: raise SystemExit("It gave up on the SD card (code %d)." % q["code"])
        except KeyboardInterrupt: print()
        card.ok(b"M\x00"); card.log_off(); st = card.status(); q = card.sd(); h = card.pace()
        print("RESULT: %.0f s, %d rows lost, at most %d blocks waiting; %s" % (st["now"] / 1000, st["lost"], h["most"], pace_line(h, q))); return
    R = store.runs()
    if a[0] == "runs":
        print("run  started              sectors  readings  length")
        for i, (f, e, u) in enumerate(R):
            n = 64 * (3 * (e - 1 - f) + len(store.get(e - 1)["blocks"])); T = rows_of(store.get(e - 1)["blocks"][-1][1])[-1][2][-1][0]
            print("%3d  %s  %7d  %8d  %.1f s" % (i + 1, datetime.datetime.fromtimestamp(u).strftime("%Y-%m-%d %H:%M:%S"), e - f, n, T / 1000))
        return
    i = int(a[1]) if len(a) > 1 else 0
    if not 1 <= i <= len(R): raise SystemExit("there are runs 1 to %d" % len(R))
    f, e, u = R[i - 1]
    if a[0] == "at":
        r0 = card.reads; t0 = time.time(); T = round(float(a[2]) * 1000)
        found = store.at(f, e, T)
        for s in range(8):
            if s in found: print("sensor %d  %3d   since %.3f s%s" % (s, found[s][1], found[s][0] / 1000, "   (the last one stored in this run)" if s in store.tail else ""))
            else: print("sensor %d   nothing stored by then" % s)
        print("(%d sectors read, %.2f s)" % (card.reads - r0, time.time() - t0)); return
    for n in range(f, e):
        for num, w in store.get(n)["blocks"]:
            for s, _, c in rows_of(w):
                if len(a) < 3 or s == int(a[2]): print("sensor %d  %9.3f to %9.3f s  %s" % (s, c[0][0]/1000, c[-1][0]/1000, " ".join("%3d" % v for _, v in c)))

if __name__ == "__main__": main()
