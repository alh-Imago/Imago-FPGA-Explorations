#!/usr/bin/env python3
"""wfmb_bridge_v1.py (build wfsens5, step 2a): a REAL serial line into the Modbus parser on the Kintex card.
The ESP32 (modbus_fake_sensor_v1.ino) sends Modbus RTU frames out of its USB serial port; this script reads them from the PC's serial port and writes each received frame into the card's JTAG user register 4 (the parser built in wfsens5-1, chip wfk7_t4_top_v1, already loaded), reads the events back, and compares every event with the Python model run on the SAME bytes.
Run (Alan's machine, the card chip must be loaded, Arduino Serial Monitor closed):
  cd ~/Imago-Unicell-score/s-core; nix shell nixpkgs#openocd -c python3 $HOME/Imago-FPGA-Explorations/gps-chain/builds/wfsens5/card/wfmb_bridge_v1.py --port /dev/serial/by-id/<the CP2102 name> --seconds 30
--selftest runs the whole thing with no hardware: a pseudo serial port fed by a Python copy of the ESP32, and a model of the card.
Honest scope: the bytes are real, the frame boundary is the host's (a pause of 5 ms or more on the serial port ends a frame; USB serial timing is far too coarse for real 3.5-character RTU timing), and the card sees each frame followed by a long quiet, as in wfsens5-2. It is not yet a UART on a pin."""
import os, sys, time, select, termios, fcntl, tty, threading
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import wfmb_card_v1 as K
import sp_protocols_v1 as P
def esp_frame(n):
    """the frame rule of modbus_fake_sensor_v1.ino (frame number n)"""
    idn = n % 4; t = n // 4; v = ((t * 37 + idn * 1111) % 4001) - 2000
    if idn == 3: f = bytes([idn + 1, 4, 2]) + (v & 0xFFFF).to_bytes(2, 'big')
    else: f = bytes([idn + 1, 3, 4]) + (v & 0xFFFFFFFF).to_bytes(4, 'big')
    c = P.crc16_modbus(f)
    if n % 10 == 9: c ^= 1
    return f + c.to_bytes(2, 'little')
class SerialIn:
    """read-only serial port with termios only (no pyserial needed)"""
    def __init__(self, path, baud=115200):
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK); tty.setraw(self.fd)
        a = termios.tcgetattr(self.fd); sp = getattr(termios, 'B%d' % baud); a[4] = a[5] = sp; a[2] |= termios.CLOCAL | termios.CREAD; termios.tcsetattr(self.fd, termios.TCSANOW, a)
    def read_chunk(self, timeout):
        r, _, _ = select.select([self.fd], [], [], timeout)
        return os.read(self.fd, 4096) if r else b''
    def close(self): os.close(self.fd)
def run_bridge(src, card, seconds, quiet=0.005):
    """collect frames from src (pause >= quiet ends a frame), send each to the card, compare with the model"""
    t_end = time.time() + seconds; buf = b''; last = time.time(); st = dict(frames=0, bytes=0, good=0, bad={1: 0, 2: 0, 3: 0, 4: 0}, wrong=0, last={}, words=[])
    def flush():
        nonlocal buf
        for i in range(0, len(buf), 27):
            piece = buf[i:i + 27]; ok, got, want = K.send(card, piece); st['frames'] += 1; st['bytes'] += len(piece)
            if not ok: st['wrong'] += 1; print('   MISMATCH bytes %s card %s model %s' % (piece.hex(), got.hex(), want.hex()))
            j = 0
            while j < len(got):
                if got[j:j + 1] == b'F': w = int.from_bytes(got[j + 1:j + 5], 'little'); st['good'] += 1; st['last'][w >> 28] = ((w & 0xFFFFFF) ^ 0x800000) - 0x800000; st['words'].append(w); j += 5
                elif got[j:j + 1] == b'X': st['bad'][got[j + 1]] = st['bad'].get(got[j + 1], 0) + 1; j += 2
                else: j += 1
        buf = b''
    while time.time() < t_end:
        c = src.read_chunk(0.01)
        if c: buf += c; last = time.time()
        elif buf and time.time() - last >= quiet: flush()
    time.sleep(quiet); c = src.read_chunk(0.0)
    if c: buf += c
    if buf: flush()
    return st
def main():
    selftest = '--selftest' in sys.argv; args = sys.argv[1:]
    def opt(name, default): return args[args.index(name) + 1] if name in args else default
    secs = float(opt('--seconds', '8' if selftest else '30'))
    if selftest:
        import pty; m, sl = pty.openpty(); path = os.ttyname(sl); card = K.ModelSerial(); stop = [False]; sent = [0]
        def esp():
            n = 0
            t0 = time.time()
            while not stop[0] and time.time() - t0 < secs - 0.5: os.write(m, esp_frame(n)); n += 1; sent[0] = n; time.sleep(0.06)
        src = SerialIn(path); th = threading.Thread(target=esp); th.start()
    else:
        card = K.open_link(); [card.reset_input_buffer() for _ in range(3)]; src = SerialIn(opt('--port', ''), int(opt('--baud', '115200')))
    K.say('== Modbus bytes from a real serial line (%s) into the card parser, %s, %.0f s ==' % ('SELFTEST: pseudo port + model' if selftest else opt('--port', ''), time.strftime('%Y-%m-%d %H:%M'), secs))
    st = run_bridge(src, card, secs)
    if selftest: stop[0] = True; th.join()
    K.say('frames read %d (%d bytes); good words %d; bad frames reported: CRC %d, format %d, address %d, truncated %d' % (st['frames'], st['bytes'], st['good'], st['bad'].get(1, 0), st['bad'].get(2, 0), st['bad'].get(3, 0), st['bad'].get(4, 0)))
    K.say('latest value per id: ' + ', '.join('id %d = %d' % (i, v) for i, v in sorted(st['last'].items())))
    fail = st['wrong']
    if selftest:
        exp_bad = sum(1 for n in range(sent[0]) if n % 10 == 9)
        K.say('selftest: ESP copy sent %d frames, of which %d have a damaged CRC' % (sent[0], exp_bad))
        if st['frames'] != sent[0] or st['bad'].get(1, 0) != exp_bad or st['good'] != sent[0] - exp_bad: fail += 1; K.say('   selftest count mismatch')
    K.say('card events against the model on the same bytes: %d frames wrong' % st['wrong']); K.say('SERIAL BRIDGE TEST %s' % ('PASS' if not fail else 'FAIL'))
    return 1 if fail else 0
if __name__ == '__main__': sys.exit(main())
