#!/usr/bin/env python3
"""xram_host_v1.py - which depths of 32-bit block RAM read right on the Tang Nano 20K? (xram_top_v1)
  python3 xram_host_v1.py [--port /dev/ttyUSB1]     about 15 seconds; Linux, no extra packages
  python3 xram_host_v1.py --sim                     the same against the Verilog (Icarus Verilog)"""
import datetime, glob, os, re, select, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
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
class SimPort:
    sim = True
    def __init__(s):
        o = "/tmp/xram_%d.vvp" % os.getpid(); B = HERE + "/.."
        subprocess.check_call(["iverilog", "-g2005", "-o", o, B + "/tests/tb_xram_v1.v", B + "/build/xram_top_v1.v", B + "/rtl/xram_shapes_v1.v", B + "/rtl/board_uart_rx.v", B + "/rtl/board_uart_tx.v"])
        s.p = subprocess.Popen(["vvp", "-n", o], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def write(s, b): s.p.stdin.write("".join("w %02x\n" % x for x in b)); s.p.stdin.flush()
    def read(s, n, timeout=2.0): s.p.stdin.write("r %d %d\n" % (n, timeout * 20000)); s.p.stdin.flush(); return bytes.fromhex(s.p.stdout.readline().strip())
UNITS = [(0, 64, "LUT RAM (control)"), (1, 32, "block RAM, the depth used so far (control)"), (2, 64, "block RAM"), (3, 128, "block RAM"), (4, 256, "block RAM"), (5, 512, "block RAM, a whole one")]
le = lambda b: int.from_bytes(b, "little")
def ask(p, b, n, t=2.0):
    p.write(b); r = p.read(n, t)
    if len(r) != n: raise SystemExit("FAIL: no full answer to %r: %r" % (b[:1], r))
    return r
def march(p, u, k): r = ask(p, b"T" + bytes([u]) + k.to_bytes(2, "little"), 15, 30.0); return le(r[1:5]), le(r[5:7]), le(r[7:11]), le(r[11:15])
def dead_bits(p, u, words):
    """address bits that do not reach the memory: write word 0, then the word that differs in one bit, and see if word 0 changed"""
    out = []; W = lambda a, d: ask(p, b"W" + bytes([u]) + a.to_bytes(2, "little") + d.to_bytes(4, "little"), 1); R = lambda a: le(ask(p, b"R" + bytes([u]) + a.to_bytes(2, "little"), 5)[1:])
    b = 0
    while 1 << b < words:
        W(0, 0x12345678); W(1 << b, 0xCAFE0000 | b)
        if R(0) != 0x12345678 or R(1 << b) != 0xCAFE0000 | b: out.append(b)
        b += 1
    return out
def main():
    a = sys.argv[1:]; dev = a[a.index("--port") + 1] if "--port" in a else None
    if "--sim" in a: p = SimPort()
    else:
        P = sorted(glob.glob("/dev/ttyUSB*"), key=lambda x: int(re.sub(r"\D", "", x) or 0))
        if not (dev or P): raise SystemExit("no /dev/ttyUSB* found: is the Tang plugged in?")
        p = SerialPort(dev or P[-1])
    log = []
    def say(x): print(x, flush=True); log.append(x)
    say("# %s xram1, %s" % (datetime.datetime.now().isoformat(timespec="seconds"), "simulated" if p.sim else "Tang Nano 20K"))
    for k in range(3):
        p.write(b"V"); v = p.read(9, 1.0)
        if v == b"VXRAM1   ": break
        p.read(500, 0.5)
    else: raise SystemExit("FAIL: this is not the xram1 design (answer %r). Is it loaded, and is this the right port?" % v)
    good = {}
    for u, words, name in UNITS:
        k = 6 if p.sim else min(65535, 30000000 // (6 * words)); e, ad, g, x = march(p, u, k); dead = dead_bits(p, u, words); good[u] = not e and not dead
        say("%-4s %4d words x 32  %-44s %9d reads, %d wrong%s" % ("ok" if good[u] else "BAD", words, name, 2 * k * words, e, "" if good[u] else "; first at word %d: %08x, should be %08x; address bits with no effect: %s" % (ad, g, x, dead or "none")))
    e = march(p, 7, 5)[0]; dead = dead_bits(p, 7, 32); seen = e > 0 and dead == [3]
    say("%-4s the broken-on-purpose one is caught (%d wrong, address bit %s)" % ("ok" if seen else "BAD", e, dead))
    if not (good[0] and good[1] and seen): say("RESULT: the controls did not behave, so nothing can be concluded")
    else:
        d = max([w for u, w, _ in UNITS if u and good[u]]); allok = all(good.values())
        say("RESULT: block RAM is right up to %d words deep%s" % (d, "" if allok else ", but not every depth: see BAD above"))
    open(HERE + "/xram_results.txt", "a").write("\n".join(log) + "\n")
if __name__ == "__main__": main()
