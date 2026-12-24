# test_modbus_port_v1.py (build wfsens5): as test_modbus_rx_v1.py but through wf_modbus_port_v1 (parser + event queue): the byte stream the port sends to the link is decoded into events (F + 4 bytes, X + why) and must equal the model events; no event lost. Was test_modbus_rx_v1.py: random frames (good, bad CRC, bad function/count/address, truncated, noise, back to back, no gap after a bad frame) through the RTL (iverilog) and through the Python model: outputs and counters must be identical. MUT=1 runs a deliberately broken RTL copy (CRC high/low swapped) which must be caught.
import os, random, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(B, 'model'))
import modbus_rx_model_v1 as M, sp_protocols_v1 as P
def frame(addr, func, n, val, bad_crc=False):
    body = bytes([addr, func, n]) + (val & ((1 << (8 * n)) - 1)).to_bytes(n, 'big'); c = P.crc16_modbus(body)
    if bad_crc: c ^= random.choice([1, 0x100, 0x8000, 0x0101])
    return body + c.to_bytes(2, 'little')
def stimulus(rng, n=1500):
    items = []
    def add(bs, gap=True):
        items.extend(('b', x) for x in bs)
        if gap: items.append(('gap',))
    for _ in range(n):
        k = rng.random()
        if k < 0.45: add(frame(rng.randint(1, 16), rng.choice([3, 4]), rng.choice([2, 4]), rng.choice([rng.getrandbits(32), rng.randint(-5000, 5000), 0x7FFFFF, 0x800000, 0xFF800000, 0x01000000]) & 0xFFFFFFFF), gap=rng.random() < 0.5)
        elif k < 0.58: add(frame(rng.randint(1, 16), 3, rng.choice([2, 4]), rng.getrandbits(32), bad_crc=True), gap=rng.random() < 0.6)
        elif k < 0.66: add(frame(rng.randint(1, 16), rng.choice([1, 2, 5, 6, 0x83, 16]), 4, rng.getrandbits(32)), gap=True)
        elif k < 0.72: add(frame(rng.randint(1, 16), 3, rng.choice([0, 1, 3, 6, 255]), rng.getrandbits(32)), gap=True)
        elif k < 0.80: add(frame(rng.choice([0, 17, 100, 255]), 3, 4, rng.getrandbits(32)), gap=True)
        elif k < 0.90:
            f = frame(rng.randint(1, 16), 3, 4, rng.getrandbits(32)); add(f[:rng.randint(1, len(f) - 1)], gap=True)
        else: add(bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 12))), gap=True)
    return items
def write_stim(items, path, rng):
    with open(path, 'w') as f:
        for it in items:
            if it[0] == 'gap': f.write('G\n')
            else: f.write('B %02x %d\n' % (it[1], rng.randint(0, 3)))
def run_rtl(stim, rtl, tmp):
    exe = os.path.join(tmp, 'mb.vvp'); out = os.path.join(tmp, 'out.txt')
    subprocess.run(['iverilog', '-g2012', '-o', exe, os.path.join(HERE, 'tb_modbus_port_v1.v'), rtl, os.path.join(B, 'rtl', 'wf_modbus_rx_v1.v')], check=True)
    subprocess.run(['vvp', exe, '+stim=' + stim, '+out=' + out], check=True, capture_output=True)
    lines = open(out).read().split('\n'); by = []; cnt = None; lost = None
    for ln in lines:
        if ln.startswith('T '): by.append(int(ln[2:], 16))
        elif ln.startswith('LOST '): lost = int(ln[5:])
        elif ln.startswith('CNT '): cnt = {k: int(v) for k, v in (p.split('=') for p in ln[4:].split())}
    ev = []; i = 0
    while i < len(by):
        if by[i] == 0x46 and i + 5 <= len(by): ev.append(('ok', int.from_bytes(bytes(by[i + 1:i + 5]), 'little'))); i += 5
        elif by[i] == 0x58 and i + 2 <= len(by): ev.append(('bad', by[i + 1])); i += 2
        else: ev.append(('junk', by[i])); i += 1
    cnt['lost'] = lost
    return ev, cnt
def main():
    rng = random.Random(7); tmp = tempfile.mkdtemp(prefix='mb_'); rtl = os.path.join(B, 'rtl', 'wf_modbus_port_v1.v')
    if os.environ.get('MUT'):
        s = open(rtl).read().replace("8'h46", "8'h47"); rtl = os.path.join(tmp, 'mut.v'); open(rtl, 'w').write(s)
    items = stimulus(rng); stim = os.path.join(tmp, 'stim.txt'); write_stim(items, stim, rng)
    want_ev, want_cnt = M.run(items); got_ev, got_cnt = run_rtl(stim, rtl, tmp)
    nd = sum(1 for a, b in zip(want_ev, got_ev) if a != b) + abs(len(want_ev) - len(got_ev))
    kinds = {}
    for e in want_ev: kinds[e[0] if e[0] == 'ok' else 'bad%d' % e[1]] = kinds.get(e[0] if e[0] == 'ok' else 'bad%d' % e[1], 0) + 1
    print('items %d, events expected %d (%s), events from RTL %d, event differences %d' % (len(items), len(want_ev), ', '.join('%s %d' % kv for kv in sorted(kinds.items())), len(got_ev), nd))
    print('counters model', want_cnt); print('counters RTL  ', got_cnt)
    want_cnt['lost'] = 0; bad = nd + (0 if want_cnt == got_cnt else 1)
    print('RESULT', 'PASS' if not bad else 'FAIL (%d)' % bad); return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
