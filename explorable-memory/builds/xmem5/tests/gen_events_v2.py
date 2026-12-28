"""Event files: workshop = the sensorpack scenario of this repository (its own words, 60 s, one tick = 10 ms); busy = all 16 sinks with random values."""
import json, os, random, sys
H = os.path.dirname(os.path.abspath(__file__)); S = H + "/../../../../sensorpack"; sys.path.insert(0, S)
import sp_pack_v1 as K, sp_core_v1 as C
r = K.build(json.load(open(S + "/scenarios/workshop_v1.json"))); pack = r[0] if isinstance(r, tuple) else r; fr = pack.run(60000)
open(H + "/events_workshop.txt", "w").write("".join("%d %d %08x 32\n" % (f["t"] // 10, w >> 28, w) for f in fr for w in f.get("words", [])))
R = random.Random(3); E = []
for t in range(300):
    for s in range(16):
        for _ in range(R.choice((0, 1, 1, 2, 3))):
            w = s << 28 | R.randrange(8) << 25 | R.randrange(1 << 24); E.append("%d %d %08x %d\n" % (t, s, w, 32 if R.random() > .01 else R.randrange(1, 32)))
open(H + "/events_busy.txt", "w").write("".join(E))
