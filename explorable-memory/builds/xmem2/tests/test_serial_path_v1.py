"""Runs the PC program's real serial-port code and its record/show commands against the simulated card, through a
pseudo serial port (the --sim test bypasses that code)."""
import os, pty, select, signal, subprocess, sys, threading, time, tty
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../card")
import xmem_host_v1 as x
m, sl = pty.openpty(); tty.setraw(sl); name = os.ttyname(sl); sim = x.SimPort(); stop = False
def bridge():
    while not stop:
        if select.select([m], [], [], 0)[0]: sim.write(os.read(m, 60))
        b = sim._r(400, 30)
        if b: os.write(m, b)
th = threading.Thread(target=bridge); th.start(); F = "/tmp/xmem_test.xmb"
try:
    p = subprocess.Popen([sys.executable, H + "/../card/xmem_host_v1.py", "record", F, name], stdout=subprocess.PIPE, text=True)
    time.sleep(60); p.send_signal(signal.SIGINT); out = p.communicate(timeout=30)[0]; print(out.strip())
finally: stop = True; th.join(); sim.p.kill()
raw = open(F, "rb").read(); assert len(raw) >= 332 and len(raw) % 166 == 0, len(raw)
bl = [(int.from_bytes(raw[i:i+2], "little"), [int.from_bytes(raw[i+2+4*j:i+6+4*j], "little") for j in range(41)]) for i in range(0, len(raw), 166)]
end = max(c[-1][0] for _, w in bl for _, _, c in x.rows_of(w))
n, miss, left = x.compare(bl, x.own_sensors(end), end); assert miss == 0
shown = subprocess.check_output([sys.executable, H + "/../card/xmem_host_v1.py", "show", F], text=True).splitlines(); assert len(shown) == n
print("PASS: %d readings recorded through a serial port, all right, and listed again by show" % n); print(shown[0]); print(shown[-1])
