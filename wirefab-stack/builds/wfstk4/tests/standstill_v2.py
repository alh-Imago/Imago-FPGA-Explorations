#!/usr/bin/env python3
"""standstill_v2.py: standstill_v1.py (wfstk3) with a splitter at the entrance: can entrance, first wirefab and S-Core wait for each other for ever, now that an answer of the S-Core can come in as several words?
Every order of events of a small model, once with ONE queue at the entrance (with places kept for answers, as in wfstk3) and once with a queue of their own for the answers, from which the wirefab takes first, also while the S-Core has no room (answers and their copies never go to the S-Core; the generator refuses that).
Words are S (for the S-Core) or N (for any other out). The queues are smaller than in the chip, so that all orders can be gone through; the words of one queue keep their order."""
import sys
def look(own, keep, copies, cap=6, room=2, way=2):
    """state: queue of the entrance, queue of answers, number on their way (S), queue of the S-Core, words of the answer still to enter (0: no answer), job runs"""
    z0 = ("", 0, 0, 0, 0, False); seen = {z0}; todo = [z0]; stuck = set()
    while todo:
        e, a, f, q, w, job = z = todo.pop(); new = []; go = []
        if len(e) < cap - (0 if own else keep) and (own or not w): new += [(e + t, a, f, q, w, job) for t in "SN"]
        if own and a: go.append((e, a - 1, f, q, w, job))                         # an answer goes out, whatever the S-Core does
        if e and q < room and f < way: go.append((e[1:], a, f + (e[0] == "S"), q, w, job))      # the wirefab takes the first word; N leaves it at its out
        if f: go.append((e, a, f - 1, q + 1, w, job))
        if q and not w and not job: go.append((e, a, f, q - 1, w, True))
        if job: go.append((e, a, f, q, 1 + copies, False))
        if w and own and a < 2: go.append((e, a + 1, f, q, w - 1, job))
        if w and not own and len(e) < cap: go.append((e + "N", a, f, q, w - 1, job))
        if not go and z != z0: stuck.add(z)
        for y in new + go:
            if y not in seen: seen.add(y); todo.append(y)
    return len(seen), stuck
if __name__ == "__main__":
    bad = 0
    for own, keep, copies in [(False, k, c) for c in (0, 1, 2) for k in (2, 3, 4)] + [(True, 0, c) for c in (0, 1, 2, 3)]:
        n, S = look(own, keep, copies); print("%s, %d copies of an answer: %7d states, standstill %s" % ("answers in a queue of their own" if own else "one queue, %d places kept     " % keep, copies, n, "possible" if S else "never")); bad |= own and bool(S)
    print("STANDSTILL %s: with a queue of their own for answers there is none, however many copies" % ("FAIL" if bad else "PASS")); sys.exit(bad)
