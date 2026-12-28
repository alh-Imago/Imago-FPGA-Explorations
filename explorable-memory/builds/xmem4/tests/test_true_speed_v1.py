"""Full pace with a simulated millisecond of the real length (27,000 clocks), 0.15 s of card time: nothing may be lost, and the
write times the card reports must be right for the simulated SD card (busy for 300 bytes after each write)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/../card")
import xmem_host_v3 as x
x.SimPort.MS = 27000; c = x.Card(x.SimPort()); print(c.version()); assert c.wake()["ready"]; s = x.Store(c); s.erase(); e = s.end()
c.ok(b"C"); c.log_on(e, s.fmt); c.ok(b"M\x03"); c.p._idle(0.15 * 27000 / 27000); c.ok(b"M\x00"); c.log_off(); st, q, h = c.status(), c.sd(), c.pace(); print(st, q, h)
assert st["lost"] == 0 and st["flags"] == 0 and h["writes"] == q["next"] - e and h["slower"] == [0] * 7 and 0.9 < q["slowest_ms"] < 1.4
got = [b for n in range(e, q["next"]) for b in s.get(n)["blocks"]]; n, miss, left = x.compare(got, x.own_sensors(st["now"], True), st["now"]); assert left <= 7
print("PASS: %d readings in %d ms, %.0f a second, 0 lost, at most %d blocks waiting, %s" % (n, st["now"], n * 1000 / st["now"], h["most"], x.pace_line(h, q))); c.p.p.kill()
