# sp_core_v1.py (sensorpack): the mixer (many sensors at once on one simulated clock), frame words for the card, recorder, and the routing model.
# Word (32 bit, for route 1 through the host link): [31:28] channel id (16 ids), [27:25] protocol code (1 can, 2 modbus, 3 nmea), [24] 0, [23:0] counts as 24-bit two's complement (saturated, counted).
import json, random, heapq
import sp_protocols_v1 as P, sp_sensors_v1 as S
IDMAX = 16
def word(cid, proto_code, counts):
    sat = counts > 0x7FFFFF or counts < -0x800000; c = max(-0x800000, min(0x7FFFFF, counts)); return (cid << 28) | (proto_code << 25) | (c & 0xFFFFFF), sat
def unword(w): v = w & 0xFFFFFF; return (w >> 28) & 15, (w >> 25) & 7, v - 0x1000000 if v & 0x800000 else v
class Pack:
    def __init__(self, sensors, seed=1):
        self.sensors = list(sensors); self.rnd = random.Random(seed); self.proto = {}
        used = [i for s in self.sensors for i in s.ids]; assert len(used) == len(set(used)) and all(0 <= i < IDMAX for i in used), 'channel ids must be unique and 0..15: %s' % used
        self.names = [s.name for s in self.sensors]; assert len(set(self.names)) == len(self.names)
        for s in self.sensors: self.proto[s.name] = P.PROTOCOLS[s.proto](s.ids)
        self.seq = {s.name: 0 for s in self.sensors}
    def run(self, duration_ms, controller=None):
        """controller(t_ms, decoded) -> {sensor name: command} (feedback): called after every accepted frame batch; returns commands applied from then on. Returns the frames in time order."""
        ev = []
        for k, s in enumerate(self.sensors):
            for t in s.times(duration_ms): ev.append((t, k))
        ev.sort(); env = {}; frames = []
        for t, k in ev:
            s = self.sensors[k]; counts = s.sample(t, env)
            if counts is None: frames.append(dict(t=t, sensor=s.name, proto=s.proto, dropped=True)); continue
            wire = self.proto[s.name].encode(list(zip(s.ids, counts)), self.seq[s.name], t); self.seq[s.name] += 1; corrupted = False
            if s.ber and self.rnd.random() < s.ber:
                b = bytearray(wire); i = self.rnd.randrange(len(b) * 8); b[i // 8] ^= 1 << (i % 8); wire = bytes(b); corrupted = True
            dec = self.proto[s.name].decode(wire); words = []; sat = 0
            if dec is not None:
                for cid, c in dec: w, sa = word(cid, P.PROTOCOLS[s.proto].code, c); words.append(w); sat += sa
            frames.append(dict(t=t, sensor=s.name, proto=s.proto, wire=wire.hex(), truth=counts, corrupted=corrupted, accepted=dec is not None, words=words, saturated=sat))
            if controller is not None and dec is not None:
                for nm, v in (controller(t, {s.name: dec}) or {}).items(): self.sensors[self.names.index(nm)].command(v)
        return frames
def report(frames):
    by = {}
    for f in frames:
        d = by.setdefault(f['sensor'], dict(frames=0, dropped=0, corrupted=0, rejected=0, bytes=0, words=0, missed=0, saturated=0, proto=f['proto']))
        if f.get('dropped'): d['dropped'] += 1; continue
        d['frames'] += 1; d['bytes'] += len(f['wire']) // 2; d['words'] += len(f['words']); d['saturated'] += f['saturated']
        if f['corrupted']: d['corrupted'] += 1
        if not f['accepted']: d['rejected'] += 1
        if f['corrupted'] and f['accepted']: d['missed'] += 1
    return by
def words_of(frames): return [w for f in frames for w in f.get('words', [])]
def save(path, frames, header): 
    with open(path, 'w') as fh:
        fh.write(json.dumps(dict(header=header)) + '\n')
        for f in frames: fh.write(json.dumps(f) + '\n')
def load(path):
    with open(path) as fh: L = [json.loads(x) for x in fh]
    return L[0]['header'], L[1:]
def replay_rows(frames, sensor):
    """rows [(t, counts)] of one sensor from a recording (its true counts), for a Replay sensor"""
    return [(f['t'], f['truth']) for f in frames if f['sensor'] == sensor and not f.get('dropped')]
class Rules:
    """the routing the host writes at the sinks (step 6 style): id -> list of sink cells, used in turn per id (rotation, step 7). expected(words) -> [(word, sink cell)] is what the card must deliver. Ids without a rule go to 'default' (a sink, or None = not delivered)."""
    def __init__(self, table, default=None): self.table = {k: list(v) for k, v in table.items()}; self.default = default; self.n = {}
    def route(self, w):
        cid = (w >> 28) & 15; cells = self.table.get(cid)
        if not cells: return self.default
        i = self.n.get(cid, 0); self.n[cid] = i + 1; return cells[i % len(cells)]
    def expected(self, words): return [(w, self.route(w)) for w in words]
