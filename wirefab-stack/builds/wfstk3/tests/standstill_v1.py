#!/usr/bin/env python3
"""standstill_v1.py: can entrance, first wirefab and S-Core wait for each other for ever? Goes through every order of events of a small model of the three, for 0, 1, 2 and 3 places at the entrance that only answers may use.
The worst case is taken: every word is for the S-Core and every answer goes back in. A queue holds 16 and says "room" below 15; the wirefab takes a word while the S-Core's queue says room, with at most one other still on its way (as seen in the simulated chip)."""
import sys
def look(keep, cap=15, room=15, way=2):
    """state: words at the entrance, on their way, in the queue of the S-Core, job (0 none, 1 running, 2 answer waiting)"""
    seen = {(0, 0, 0, 0)}; todo = [(0, 0, 0, 0)]; stuck = set(); most = 0
    while todo:
        e, f, q, j = z = todo.pop(); most = max(most, q); N = []; own = []
        if e < cap - keep and j != 2: N.append((e + 1, f, q, j))                  # a word of a line or the PC (answers go first)
        if e and f < way and q < room: own.append((e - 1, f + 1, q, j))           # the wirefab takes a word
        if f: own.append((e, f - 1, q + 1, j))                                    # it arrives
        if q and j == 0: own.append((e, f, q - 1, 1))                             # the S-Core takes it
        if j == 1: own.append((e, f, q, 2))                                       # the job ends
        if j == 2 and e < cap: own.append((e + 1, f, q, 0))                       # the answer enters
        if not own and z != (0, 0, 0, 0): stuck.add(z)
        for y in N + own:
            if y not in seen: seen.add(y); todo.append(y)
    return len(seen), stuck, most
if __name__ == "__main__":
    R = {}
    for k in range(4): n, S, m = look(k); R[k] = len(S); print("%d kept free: %6d states, S-Core's queue at most %d of 16, standstill %s" % (k, n, m, "in %s (entrance, on the way, queue, job)" % sorted(S)[:3] if S else "never"))
    ok = R[0] and R[1] and not R[2] and not R[3]; print("STANDSTILL %s: two places are needed and enough" % "PASS" if ok else "STANDSTILL FAIL"); sys.exit(not ok)
