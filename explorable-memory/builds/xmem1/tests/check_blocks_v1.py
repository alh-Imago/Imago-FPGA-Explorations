"""Decode the drained blocks using only the layout, then compare every reading with the
events that went in. This shares no code with the Verilog.
usage: check_blocks_v1.py events.txt out.hex end_time lost_rows"""
import sys
ev = [tuple(map(int, l.split())) for l in open(sys.argv[1])]
W = [int(x, 16) for x in open(sys.argv[2])]
end, lost = int(sys.argv[3]), int(sys.argv[4])
# what each sensor should hold: changes, plus a repeat after every 255 silent ticks
want = {}
for t, s, v in ev:
    L = want.setdefault(s, [])
    while L and t - L[-1][0] >= 255: L.append((L[-1][0] + 255, L[-1][1]))
    if not L or L[-1][1] != v: L.append((t, v))
for L in want.values():
    while end - L[-1][0] >= 255: L.append((L[-1][0] + 255, L[-1][1]))
assert len(W) % 41 == 0, "part block"
got, rows, prev_end, big = {}, {}, None, 0
for b in range(len(W) // 41):
    B = W[b*41:b*41+41]; T = B[0]
    for r in range(8):
        h = B[1+r*5]; s, gap, link = h & 7, h >> 3 & 2047, h >> 16
        assert h >> 14 & 3 == 0
        assert (r > 0 or gap == 0); T += gap; big = max(big, gap)
        cells = [(B[2+r*5+i//2] >> (16*(i % 2))) & 0xffff for i in range(8)]
        t, out = T, []
        for c in reversed(cells): out.append((t, c & 255)); t -= c >> 8     # walk back from the finish
        assert link == rows.get(s, 0), "link"
        rows[s] = ((b % 8191 + 1) << 3 | r)
        got.setdefault(s, []).append(out[::-1])
n = beats = 0
for s, L in want.items():
    G = got.get(s, []); full = [L[i:i+8] for i in range(0, len(L) - 7, 8)]
    i = 0
    for g in G:                                    # rows must match in order; only lost ones may be missing
        while full[i] != g: i += 1; lost -= 1
        i += 1; n += 8
    seq = [x for g in G for x in g]; beats += sum(a[1] == c[1] for a, c in zip(seq, seq[1:]))
    tail = len(full) - i; lost -= tail
unsealed = sum(len(L) // 8 for L in want.values()) - sum(map(len, got.values())) - int(sys.argv[4])
assert 0 <= unsealed < 8 and lost == -unsealed, ("rows unaccounted for", unsealed, lost)
print(f"PASS {n} readings in {len(W)//41} blocks, {beats} repeats, biggest row gap {big}, "
      f"{len(W)*32/n:.1f} bits per stored reading, {len(W)*32/(n-beats):.1f} per real change, plain list 43")
