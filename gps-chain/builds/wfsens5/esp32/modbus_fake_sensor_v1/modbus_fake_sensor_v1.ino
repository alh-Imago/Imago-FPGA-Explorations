// modbus_fake_sensor_v1.ino (build wfsens5): the ESP32 plays a Modbus RTU sensor box and sends response frames out of its USB serial port (the CP2102), so the PC can feed real bytes to the Kintex parser. Board: ESP32 Dev Module (the ESP32-WROOM-32E kit), Arduino IDE, Serial Monitor NOT open while the bridge runs.
// Serial: 115200 baud, 8N1. NOTHING else is ever printed on the port (every byte there is a "wire" byte). Note: the ESP32's boot ROM prints a few lines at reset; the bridge copes (the parser counts them as bad frames).
// One frame every 100 ms, frame number n = 0, 1, 2 ...: slave address = n%4 + 1 (so ids 0..3); t = n/4; value = ((t*37 + id*1111) % 4001) - 2000; ids 0..2: function 3, byte count 4, int32 big-endian; id 3: function 4, byte count 2, int16 big-endian; CRC-16 (0xA001, init 0xFFFF, low byte first). Every 10th frame (n%10 == 9) has its CRC deliberately damaged (CRC low byte xor 0x01): the parser must report it as a CRC error.
#include <Arduino.h>
static uint16_t crc16(const uint8_t *p, size_t n) {
  uint16_t c = 0xFFFF;
  for (size_t i = 0; i < n; i++) { c ^= p[i]; for (int k = 0; k < 8; k++) c = (c & 1) ? (uint16_t)((c >> 1) ^ 0xA001) : (uint16_t)(c >> 1); }
  return c;
}
static uint32_t frameno = 0;
void setup() { Serial.begin(115200); }
void loop() {
  uint32_t n = frameno++;
  uint8_t id = n % 4; uint32_t t = n / 4;
  int32_t v = (int32_t)((t * 37u + id * 1111u) % 4001u) - 2000;
  uint8_t f[16]; size_t len = 0;
  f[len++] = id + 1;
  if (id == 3) { f[len++] = 4; f[len++] = 2; f[len++] = (uint8_t)((v >> 8) & 0xFF); f[len++] = (uint8_t)(v & 0xFF); }
  else { f[len++] = 3; f[len++] = 4; f[len++] = (uint8_t)((v >> 24) & 0xFF); f[len++] = (uint8_t)((v >> 16) & 0xFF); f[len++] = (uint8_t)((v >> 8) & 0xFF); f[len++] = (uint8_t)(v & 0xFF); }
  uint16_t c = crc16(f, len);
  if (n % 10 == 9) c ^= 0x0001;
  f[len++] = c & 0xFF; f[len++] = c >> 8;
  Serial.write(f, len); Serial.flush();
  delay(100);
}
