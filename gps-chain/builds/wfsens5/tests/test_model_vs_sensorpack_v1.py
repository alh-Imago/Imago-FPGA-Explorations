# test_model_vs_sensorpack_v1.py (build wfsens5): the byte model of the parser gives exactly the word sensorpack's own word() makes for the frames sensorpack's own Modbus encoder makes (2000 random frames incl. values that saturate).
import os, random, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, 'model')); sys.path.insert(0, os.path.join(B, '..', '..', '..', 'sensorpack'))
import modbus_rx_model_v1 as M, sp_protocols_v1 as P, sp_core_v1 as C
rng = random.Random(3); bad = 0; n = 0
for _ in range(2000):
    cid = rng.randint(0, 15); v = rng.choice([rng.randint(-2**31, 2**31 - 1), rng.randint(-9000, 9000), 0x7FFFFF, 0x800000, -0x800001])
    fr = P.Modbus([cid]).encode([(cid, v)], 0, 0); out, cnt = M.run([('b', x) for x in fr]); want, _ = C.word(cid, 2, v); n += 1
    if out != [('ok', want)]: bad += 1
print('model vs sensorpack word(): frames %d, differences %d' % (n, bad)); print('RESULT', 'PASS' if not bad else 'FAIL'); sys.exit(1 if bad else 0)
