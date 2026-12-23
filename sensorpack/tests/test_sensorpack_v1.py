#!/usr/bin/env python3
# test_sensorpack_v1.py: checks of sensorpack v1. Run: python3 tests/test_sensorpack_v1.py   (plain unittest, no extra packages)
import os, sys, random, unittest, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import sp_protocols_v1 as P, sp_sensors_v1 as S, sp_core_v1 as C
def mk(seed=1, ber=0.0, faults=()):
    return [S.Motor('motor', [0], 'modbus', 200, seed=seed, ber=ber, faults=faults), S.Temperature('temp', [1], 'can', 1000, seed=seed + 1, ber=ber), S.Pressure('press', [2], 'can', 500, seed=seed + 2, ber=ber),
            S.Switch('door', [3], 'nmea', 100, seed=seed + 3, ber=ber), S.GPS('gps', [4, 5], 'nmea', 1000, seed=seed + 4, ber=ber)]
class T(unittest.TestCase):
    def test_published_vectors(self):
        self.assertEqual(P.crc16_modbus(b'123456789'), 0x4B37)                                   # CRC-16/MODBUS check value
        self.assertEqual(P.crc16_modbus(bytes.fromhex('01030000000A')).to_bytes(2, 'little').hex(), 'c5cd')   # the well-known read-registers request
        self.assertEqual(P.nmea_sum('GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,'), 0x47)  # the textbook GGA sentence
    def test_can_crc_self_consistent(self):
        # no published vector used: check that the CRC of (bits + crc) leaves remainder 0 (property of a CRC) and that it is not trivial
        rr = random.Random(3); bits = [rr.randrange(2) for _ in range(60)]; c = P.crc15_can(bits); self.assertEqual(P.crc15_can(bits + [(c >> (14 - i)) & 1 for i in range(15)]), 0); self.assertNotEqual(c, 0)
    def test_roundtrip(self):
        r = random.Random(7)
        for cls, ids in ((P.CAN, (3,)), (P.Modbus, (9,)), (P.NMEA, (6,))):
            p = cls(ids)
            for v in [0, 1, -1, 0x7FFFFF, -0x800000, 2147483647, -2147483648 if cls is not P.NMEA else -5] + [r.randrange(-10**6, 10**6) for _ in range(300)]:
                self.assertEqual(p.decode(p.encode([(ids[0], v)], 5, 1000)), [(ids[0], v)], (cls.name, v))
    def test_gps_roundtrip_exact(self):
        p = P.NMEA((4, 5)); r = random.Random(11)
        for _ in range(2000):
            la, lo = r.randrange(-8900000, 8900000), r.randrange(-17900000, 17900000)
            self.assertEqual(p.decode(p.encode([(4, la), (5, lo)], 0, r.randrange(10**8))), [(4, la), (5, lo)], (la, lo))
    def test_every_single_bit_error_is_rejected(self):
        r = random.Random(5); n = 0
        for cls, ids in ((P.CAN, (3,)), (P.Modbus, (9,)), (P.NMEA, (6,)), (P.NMEA, (4, 5))):
            p = cls(ids)
            for _ in range(40):
                vals = [(i, r.randrange(-10**6, 10**6)) for i in ids]; fr = p.encode(vals, r.randrange(65536), r.randrange(10**7)); self.assertEqual(p.decode(fr), vals)
                for bit in range(len(fr) * 8):
                    b = bytearray(fr); b[bit // 8] ^= 1 << (bit % 8); n += 1
                    self.assertIsNone(p.decode(bytes(b)), '%s bit %d accepted' % (cls.name, bit))
        self.assertGreater(n, 10000)
    def test_wrong_id_rejected(self):
        self.assertIsNone(P.CAN((3,)).decode(P.CAN((2,)).encode([(2, 5)], 0, 0))); self.assertIsNone(P.Modbus((3,)).decode(P.Modbus((2,)).encode([(2, 5)], 0, 0)))
    def test_word(self):
        for cid in (0, 7, 15):
            for v in (0, 1, -1, 0x7FFFFF, -0x800000):
                w, sat = C.word(cid, 3, v); self.assertEqual(C.unword(w), (cid, 3, v)); self.assertFalse(sat); self.assertLess(w, 1 << 32)
        w, sat = C.word(1, 1, 0x800000); self.assertTrue(sat); self.assertEqual(C.unword(w)[2], 0x7FFFFF)
    def test_deterministic(self):
        a = C.Pack(mk(1, 0.05), seed=9).run(30000); b = C.Pack(mk(1, 0.05), seed=9).run(30000); self.assertEqual(a, b); self.assertNotEqual(a, C.Pack(mk(2, 0.05), seed=9).run(30000))
    def test_mixer_order_and_rates(self):
        f = C.Pack(mk()).run(10000); ts = [x['t'] for x in f]; self.assertEqual(ts, sorted(ts))
        rep = C.report(f); self.assertEqual((rep['motor']['frames'], rep['temp']['frames'], rep['press']['frames'], rep['door']['frames'], rep['gps']['frames']), (50, 10, 20, 100, 10)); self.assertEqual(rep['gps']['words'], 20)
    def test_unique_ids_enforced(self):
        with self.assertRaises(AssertionError): C.Pack([S.Motor('a', [0], 'can', 100), S.Motor('b', [0], 'can', 100)])
    def test_corrupted_frames_never_accepted(self):
        f = C.Pack(mk(1, 0.2), seed=3).run(60000); rep = C.report(f); cor = sum(v['corrupted'] for v in rep.values()); self.assertGreater(cor, 100)
        self.assertEqual(sum(v['missed'] for v in rep.values()), 0); self.assertEqual(sum(v['rejected'] for v in rep.values()), cor)
        for x in f:
            if x.get('accepted'): self.assertEqual([C.unword(w)[2] for w in x['words']], x['truth'])      # every accepted word equals the sensor's true counts
    def test_faults(self):
        fl = [dict(type='dropout', t0=2000, t1=4000), dict(type='stuck', t0=6000, t1=8000), dict(type='offset', t0=8000, t1=9000, amount=500.0)]
        f = [x for x in C.Pack(mk(1, faults=fl)).run(10000) if x['sensor'] == 'motor']
        self.assertTrue(all(x.get('dropped') for x in f if 2000 <= x['t'] < 4000)); self.assertEqual(sum(1 for x in f if x.get('dropped')), 10)
        st = [x['truth'] for x in f if 6000 <= x['t'] < 8000]; self.assertEqual(len({tuple(s) for s in st}), 1)
        off = [x['truth'][0] for x in f if 8000 <= x['t'] < 9000]; before = [x['truth'][0] for x in f if 7000 <= x['t'] < 7500 or 5000 <= x['t'] < 5500]; self.assertGreater(min(off), 10 * 500 * 0.9)
    def test_motor_settles_and_heats_temperature(self):
        f = C.Pack(mk()).run(300000); m = [x['truth'][0] for x in f if x['sensor'] == 'motor']; t = [x['truth'][0] for x in f if x['sensor'] == 'temp']
        self.assertAlmostEqual(sum(m[-50:]) / 50 / 10, 1500, delta=10); self.assertGreater(sum(t[-20:]) / 20 / 100, 30.0); self.assertLess(t[0] / 100, 21.0)       # starts at ambient, ends hotter than 30 degC with the motor at speed
    def test_feedback_controller_follows_setpoint(self):
        sn = mk(); sn[0].target = 0.0; p = C.Pack(sn); state = {'sp': 800.0, 'u': 0.0}
        def ctl(t, dec):
            if 'motor' not in dec: return None
            rpm = dec['motor'][0][1] / 10.0; state['u'] += 0.5 * (state['sp'] - rpm); state['u'] = max(0.0, min(3000.0, state['u'])); return {'motor': state['u']}
        f = p.run(120000, ctl); m = [x['truth'][0] / 10 for x in f if x['sensor'] == 'motor']; self.assertAlmostEqual(sum(m[-50:]) / 50, 800.0, delta=8.0)
    def test_replay_reproduces_recording(self):
        f = C.Pack(mk()).run(20000); rows = C.replay_rows(f, 'temp'); rp = S.Replay('temp', [1], 'modbus', rows, scales=(1,))
        g = [x for x in C.Pack([rp]).run(20000)]; self.assertEqual([x['truth'] for x in g], [r[1] for r in rows]); self.assertEqual([C.unword(x['words'][0])[2] for x in g], [r[1][0] for r in rows])
    def test_save_load(self):
        f = C.Pack(mk(1, 0.1)).run(10000); d = tempfile.mkdtemp(); p = os.path.join(d, 'r.jsonl'); C.save(p, f, {'seed': 1}); h, g = C.load(p); self.assertEqual((h, g), ({'seed': 1}, f))
    def test_rules_rotation(self):
        r = C.Rules({0: [100], 3: [101, 102]}, default=104); ws = [C.word(i, 1, 5)[0] for i in (0, 3, 3, 3, 9, 3)]; self.assertEqual([s for _, s in r.expected(ws)], [100, 101, 102, 101, 104, 102])
if __name__ == '__main__': unittest.main(verbosity=1)
