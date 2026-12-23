# sp_protocols_v1.py (sensorpack): protocol plug-ins. Each turns (channel id, counts) values into the BYTES a real device would put on its wire, and back.
# encode(values, seq, t_ms) -> bytes ; decode(bytes) -> [(id, counts), ...] or None when the frame is rejected (bad check, bad format).
# Honest scope: CRC-16 (Modbus) and the NMEA checksum are the real ones (checked against published vectors in tests). The CAN frame is a LOGICAL frame:
# real field layout and real CRC-15 over the unstuffed bit stream, but no bit stuffing, no ACK/EOF and no bus timing. Nothing here has run on a physical bus.
def crc16_modbus(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8): crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc
def crc15_can(bits):
    crc = 0
    for b in bits:
        nxt = b ^ ((crc >> 14) & 1); crc = (crc << 1) & 0x7FFF
        if nxt: crc ^= 0x4599
    return crc
def _bits(v, n): return [(v >> (n - 1 - i)) & 1 for i in range(n)]
def _s32(v): return v - (1 << 32) if v & 0x80000000 else v
class Protocol:
    name = '?'; code = 0; max_ch = 1
    def __init__(self, ids, **kw): self.ids = tuple(ids); assert 1 <= len(self.ids) <= self.max_ch, '%s carries at most %d channel(s)' % (self.name, self.max_ch)
class CAN(Protocol):
    """classic CAN data frame, 11-bit identifier 0x100 + channel id, 6 data bytes: int32 counts (big endian) + 16-bit sequence counter. Bytes: id hi, id lo, dlc, data, crc15 hi, crc15 lo."""
    name = 'can'; code = 1
    def encode(self, values, seq, t_ms):
        (cid, v), = values; ident = 0x100 + cid; data = (v & 0xFFFFFFFF).to_bytes(4, 'big') + (seq & 0xFFFF).to_bytes(2, 'big')
        bits = [0] + _bits(ident, 11) + [0, 0, 0] + _bits(len(data), 4) + [b for x in data for b in _bits(x, 8)]; crc = crc15_can(bits)
        return bytes([ident >> 8, ident & 255, len(data)]) + data + crc.to_bytes(2, 'big')
    def decode(self, fr):
        if len(fr) < 5 or fr[2] != len(fr) - 5 or fr[2] != 6 or fr[0] > 7: return None
        ident = (fr[0] << 8) | fr[1]; data = fr[3:3 + fr[2]]
        bits = [0] + _bits(ident, 11) + [0, 0, 0] + _bits(len(data), 4) + [b for x in data for b in _bits(x, 8)]
        if crc15_can(bits) != int.from_bytes(fr[-2:], 'big'): return None
        cid = ident - 0x100
        if cid not in self.ids: return None
        return [(cid, _s32(int.from_bytes(data[0:4], 'big')))]
class Modbus(Protocol):
    """Modbus RTU response to function 3 (read holding registers), slave address = channel id + 1, two registers = int32 counts. Frame: addr, 3, bytecount 4, 4 data bytes, CRC-16 low, high."""
    name = 'modbus'; code = 2
    def encode(self, values, seq, t_ms):
        (cid, v), = values; body = bytes([cid + 1, 3, 4]) + (v & 0xFFFFFFFF).to_bytes(4, 'big'); return body + crc16_modbus(body).to_bytes(2, 'little')
    def decode(self, fr):
        if len(fr) != 9 or fr[1] != 3 or fr[2] != 4: return None
        if crc16_modbus(fr[:-2]) != int.from_bytes(fr[-2:], 'little'): return None
        cid = fr[0] - 1
        if cid not in self.ids: return None
        return [(cid, _s32(int.from_bytes(fr[3:7], 'big')))]
def nmea_sum(s): 
    c = 0
    for ch in s.encode('ascii'): c ^= ch
    return c
class NMEA(Protocol):
    """ASCII text. One channel: $PSNS,<id>,<counts>*HH<CR><LF> (own sentence). Two channels: $GPGLL,ddmm.mmmmm,N,dddmm.mmmmm,E,hhmmss.ss,A*HH (position, counts of 1e-5 degree: first id = latitude, second = longitude). Checksum = XOR of the characters between $ and *, two UPPER-case hex digits."""
    name = 'nmea'; code = 3; max_ch = 2
    @staticmethod
    def _dm(counts, w):
        a = abs(counts) / 1e5; d = int(a); m = (a - d) * 60.0; return '%0*d%08.5f' % (w, d, m)
    @staticmethod
    def _undm(txt, w): d = int(txt[:w]); m = float(txt[w:]); return d + m / 60.0
    def encode(self, values, seq, t_ms):
        if len(values) == 1: (cid, v), = values; body = 'PSNS,%d,%d' % (cid, v)
        else:
            (_, la), (_, lo) = values; s = int(t_ms // 1000); body = 'GPGLL,%s,%s,%s,%s,%02d%02d%02d.%02d,A' % (self._dm(la, 2), 'N' if la >= 0 else 'S', self._dm(lo, 3), 'E' if lo >= 0 else 'W', (s // 3600) % 24, (s // 60) % 60, s % 60, int(t_ms % 1000) // 10)
        return ('$%s*%02X\r\n' % (body, nmea_sum(body))).encode('ascii')
    def decode(self, fr):
        try: t = fr.decode('ascii')
        except UnicodeDecodeError: return None
        if not (t.startswith('$') and t.endswith('\r\n') and len(t) > 8 and t[-5] == '*'): return None
        body, cs = t[1:-5], t[-4:-2]
        if cs != cs.upper() or any(c not in '0123456789ABCDEF' for c in cs) or int(cs, 16) != nmea_sum(body): return None
        try:
            f = body.split(',')
            if f[0] == 'PSNS' and len(f) == 3 and len(self.ids) == 1:
                if int(f[1]) != self.ids[0]: return None
                return [(self.ids[0], int(f[2]))]
            if f[0] == 'GPGLL' and len(f) == 7 and len(self.ids) == 2 and f[6] == 'A':
                la = self._undm(f[1], 2) * (1 if f[2] == 'N' else -1); lo = self._undm(f[3], 3) * (1 if f[4] == 'E' else -1)
                return [(self.ids[0], int(round(la * 1e5))), (self.ids[1], int(round(lo * 1e5)))]
        except ValueError: return None
        return None
PROTOCOLS = {c.name: c for c in (CAN, Modbus, NMEA)}
