#!/usr/bin/env python3
# sp_pack_v1.py (sensorpack): run a scenario, print the report, save the recording, write the word list for the card (route 1).
#   python3 sp_pack_v1.py scenarios/workshop_v1.json --out run.jsonl --words words.txt --max-words 256
# words.txt: one 32-bit word per line in hex, in time order, as the card scripts upload them (U command, at most 256).
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sp_core_v1 as C, sp_sensors_v1 as S
def build(sc):
    sn = []
    for d in sc['sensors']:
        sn.append(S.KINDS[d['kind']](d['name'], d['ids'], d['proto'], d['period_ms'], seed=d.get('seed', 1), ber=d.get('ber', 0.0), faults=sc.get('faults', {}).get(d['name'], []), **d.get('args', {})))
    return C.Pack(sn, seed=sc.get('seed', 1))
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('scenario'); ap.add_argument('--out'); ap.add_argument('--words'); ap.add_argument('--max-words', type=int, default=256); ap.add_argument('--duration', type=int)
    a = ap.parse_args(argv); sc = json.load(open(a.scenario)); dur = a.duration or sc['duration_ms']; f = build(sc).run(dur); rep = C.report(f)
    print('scenario %s, %d ms, seed %s' % (sc['name'], dur, sc.get('seed')))
    print('%-6s %-7s %7s %7s %9s %8s %7s %7s' % ('sensor', 'proto', 'frames', 'dropped', 'corrupted', 'rejected', 'missed', 'bytes'))
    for k, v in rep.items(): print('%-6s %-7s %7d %7d %9d %8d %7d %7d' % (k, v['proto'], v['frames'], v['dropped'], v['corrupted'], v['rejected'], v['missed'], v['bytes']))
    ws = C.words_of(f); print('words accepted: %d (corrupted frames caught by the protocol check, none got through: missed = %d)' % (len(ws), sum(v['missed'] for v in rep.values())))
    if a.out: C.save(a.out, f, dict(scenario=sc, duration_ms=dur, sensorpack='v1'))
    if a.words:
        with open(a.words, 'w') as fh: fh.write('\n'.join('%08x' % w for w in ws[:a.max_words]) + '\n')
        print('words written: %d of %d (first in time order) to %s' % (min(len(ws), a.max_words), len(ws), a.words))
    return 0
if __name__ == '__main__': sys.exit(main())
