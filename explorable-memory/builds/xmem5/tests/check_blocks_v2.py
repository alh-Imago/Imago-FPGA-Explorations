"""Decode the blocks from the layout alone and compare every reading with the words that were sent. No code shared with the Verilog.
usage: check_blocks_v2.py events.txt out.hex end_time short hurry"""
import sys
E = [l.split() for l in open(sys.argv[1])]; W = [int(x, 16) for x in open(sys.argv[2])]; end, short, hurry = map(int, sys.argv[3:6])
want = {}; cut = 0; sent = 0
for t, s, w, n in E:
    t, s, w = int(t), int(s), int(w, 16)
    if int(n) < 32: cut += 1; continue
    sent += 1; L = want.setdefault(s, []); v = w & 0xffffff; assert w >> 28 == s
    if not hurry:
        while L and t - L[-1][0] >= 255: L.append((L[-1][0] + 255, L[-1][1]))
    if not L or L[-1][1] != v: L.append((t, v))
if not hurry:
    for L in want.values():
        while end - L[-1][0] >= 255: L.append((L[-1][0] + 255, L[-1][1]))
assert short == cut, ("short words", short, cut); assert len(W) % 118 == 0 and W
got, last, big, late = {}, {}, 0, 0
for b in range(len(W) // 118):
    B = W[b*118:b*118+118]; T = B[0]
    for r in range(13):
        h = B[1 + 9*r]; s, gap, link = h & 15, h >> 4 & 2047, h >> 15; T += gap; big = max(big, gap); assert r or gap == 0
        t, out = T, []
        for c in reversed(B[2 + 9*r:10 + 9*r]): out.append((t, c & 0xffffff)); t -= c >> 24
        assert link == last.get(s, 0), "link"; last[s] = b % 8191 + 1 << 4 | r; got.setdefault(s, []).extend(out[::-1])
n = beats = 0
for s, G in got.items():
    if hurry:                                        # values and order exact; the time may be the tick after the one it was sent in
        k = [i for i in range(len(G)) if i == 0 or G[i][1] != G[i-1][1]]; beats += len(G) - len(k)
        for i, (t, v) in zip(k, want[s]): assert G[i][1] == v and 0 <= G[i][0] - t <= 1, (s, G[i], (t, v)); late += G[i][0] - t
    else: assert G == want[s][:len(G)], ("sensor", s); assert len(want[s]) - len(G) < 8 + 13*8; beats += sum(a[1] == c[1] for a, c in zip(G, G[1:]))
    n += len(G)
if not hurry: assert sum(len(L) // 8 for L in want.values()) - n // 8 < 13, "rows missing"
print("PASS %d words sent, %d readings in %d blocks (%d still-here), %d cut short and dropped, biggest row gap %d, %.1f bits a reading%s" % (sent, n, len(W)//118, beats, cut, big, len(W)*32/n, ", %d stored one tick late" % late if hurry else ""))
