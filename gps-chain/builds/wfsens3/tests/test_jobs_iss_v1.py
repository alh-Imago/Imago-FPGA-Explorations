#!/usr/bin/env python3
"""test_jobs_iss_v1.py (build wfsens3): the sensor jobs (sens_ema_v1.s, sens_peak_v1.s) under the S-Core reference interpreter (jobiss, RV32I) against the plain Python model, word by word with the state carried between jobs as the batch script does.
Words: sensorpack sensors (motor, temperature, pressure) over 120 s, with 2 % wire errors dropped, plus edge values (+-2**23, 0, -1). Run: python3 test_jobs_iss_v1.py   (CORE=... if the core repository is not at ~/Imago-Unicell-score)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, '..'); SP = os.path.join(B, '..', '..', '..', 'sensorpack')
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
for p in (CORE, os.path.join(B, 'model'), SP): sys.path.insert(0, p)
import jobio as J, jobiss, progs, sens_jobs_model_v1 as MD, sp_pack_v1 as PK, sp_core_v1 as SC, json
progs.register('sensema', os.path.join(B, 'jobs', 'sens_ema_v1.s'), expect='iss', out=3, imem=1024, dsh=256, check=False, replace=True)
progs.register('senspeak', os.path.join(B, 'jobs', 'sens_peak_v1.s'), expect='iss', out=3, imem=1024, dsh=256, check=False, replace=True)
def series():
    sc = json.load(open(os.path.join(SP, 'scenarios', 'workshop_v1.json'))); sc['duration_ms'] = 120000; f = PK.build(sc).run(120000); by = {}
    for x in f:
        for w in x.get('words', []): by.setdefault(w >> 28, []).append(w)
    return by
def run(kind, shift, ws, model):
    bad = 0; st = (0, 0); iss = [0, 0]
    for k, w in enumerate(ws):
        job = J.Job(0, kind, [w, iss[0] & J.M32, iss[1]], 3, arg=shift); lk = J.build_link([job], shared_words=256, code_words=1024)
        status, n, out, steps = jobiss.reference(lk, job); want, st = model(w, st, shift)
        ok = status == 1 and n == 3 and out[0] == want and out[1] == (st[0] & J.M32) and out[2] == 1
        if not ok:
            bad += 1
            if bad <= 3: print('  word %d %08x: iss status %d n %d out %s; model %08x state %s' % (k, w, status, n, ['%08x' % o for o in out], want, st))
        iss = [out[1], out[2]]
    return bad, len(ws)
by = series(); edge = [0x00000000, 0x007FFFFF, 0xFF800000 | 0x0F000000, 0x00FFFFFF, 0x01000001, 0x00800000]
tot = 0
for name, kind, model, ids, shift in (('peak on id 0 (motor)', 'senspeak', MD.peak, [0], 0), ('ema on id 1 (temperature), shift 2', 'sensema', MD.ema, [1], 2), ('ema on id 2 (pressure), shift 3', 'sensema', MD.ema, [2], 3), ('ema on edge values, shift 1', 'sensema', MD.ema, None, 1), ('peak on edge values', 'senspeak', MD.peak, None, 0)):
    ws = edge * 4 if ids is None else by[ids[0]][:120]; b, n = run(kind, shift, ws, model); tot += b; print('%-40s %3d words, %d differences' % (name, n, b))
print('JOBS ISS vs MODEL: %s' % ('PASS' if not tot else 'FAIL')); sys.exit(1 if tot else 0)
