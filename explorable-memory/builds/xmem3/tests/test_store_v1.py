"""The look-back code (Store in card/xmem_host_v2.py) on a long run: 40 minutes of the card's own sensors, past the point where
the 13-bit block numbers start again. The sectors are made here in Python, in the layout of rtl/xmem_sdlog_v1.v; no Verilog."""
import bisect, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/../card")
import xmem_host_v2 as x
END = 2400000; FMT = 77; RUN = 40; lab = lambda n: (n - 1) % 8191 + 1
W = x.wanted(x.own_sensors(END), END); print("readings made", sum(map(len, W.values())))
rows = sorted(((L[i+7][0], s, i) for s, L in W.items() for i in range(0, len(L) - 7, 8)))
last, blocks = {}, []
for b in range(len(rows) // 8):
    w = [rows[b*8][0]]; prev = w[0]
    for r in range(8):
        t, s, i = rows[b*8 + r]; L = W[s]; w.append(last.get(s, 0) << 16 | (t - prev) << 3 | s); prev = t; last[s] = lab(b + 1) << 3 | r
        c = [((L[k][0] - L[k-1][0] if k else 0) << 8 | L[k][1]) for k in range(i, i + 8)]; w += [c[k] | c[k+1] << 16 for k in (0, 2, 4, 6)]
    blocks.append(w)
class Card:
    class p: sim = True
    reads = 0; S = {x.SIM_BASE: b"XMEM-FORMAT1" + FMT.to_bytes(2, "little") + b"\0" * 498}
    def read_sector(s, n): s.reads += 1; return s.S.get(n, b"\0" * 512)
card = Card(); x.SIM_BASE = x.SIM_BASE; f = x.SIM_BASE + 1
for i in range(0, len(blocks), 3):
    g = blocks[i:i+3]; n = f + i // 3; h = [0x584D << 16 | FMT, 1, n, f]; d = [v for b in g for v in b]
    h.append(len(g) << 30 | lab(i + 1) << 16 | sum((v >> 16) + (v & 0xffff) for v in h + d) & 0xffff)
    card.S[n] = b"".join(v.to_bytes(4, "little") for v in (h + d + [0] * 128)[:128])
st = x.Store(card); r0 = card.reads; R = st.runs(); assert R == [(f, f + (len(blocks) + 2) // 3, 1)], R
print("%d blocks in %d sectors; the run found with %d sector reads" % (len(blocks), R[0][1] - f, card.reads - r0)); assert len(blocks) > 8191
rnd = random.Random(2); tot = worst = 0; on = {s: L[:sum(1 for t, q, i in rows[:len(blocks)*8] if q == s) * 8] for s, L in W.items()}
Ts = [rnd.randrange(END) for _ in range(1500)] + [blocks[8190][0] + d for d in range(-1500, 1500, 10)] + [0, 1, 7, 8, 2047, 2048, END - 1]
for T in Ts:
    st.cache.clear(); r0 = card.reads; a = st.at(f, R[0][1], T); u = card.reads - r0; tot += u; worst = max(worst, u)
    for s, L in on.items():
        k = bisect.bisect_right(L, (T, 999)) - 1; assert a.get(s) == (L[k] if k >= 0 else None), (T, s, a.get(s), L[k] if k >= 0 else None)
print("PASS: %d moments looked up, all 8 sensors right; %.1f sector reads on average, %d at most" % (len(Ts), tot / len(Ts), worst))
