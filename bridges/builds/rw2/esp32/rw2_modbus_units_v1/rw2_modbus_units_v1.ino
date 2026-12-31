// rw2_modbus_units_v1.ino (bridges, build rw2): the ESP32 plays four Modbus units on one RS-485 line. It speaks only when asked.
// Board: "ESP32 Dev Module" (the ESP32-WROOM-32E kit), Arduino IDE.
//   IO17 -> module RX-I     IO16 <- module TX-O     IO21 -> module RTS (high = talk)     3V3, GND: the module's supply.  Without modules: IO17 -> Tang 72, IO16 <- Tang 86, GND.
// Units 1 to 3: function 3, registers 0 and 1, a 32-bit value. Unit 4: function 4, register 0, a 16-bit value. 19200 baud, 8N1.
// On purpose, of every ten requests: the 5th gets no answer, the 10th an answer with a damaged check sum.
// USB serial (115200): one line a second for people and for rw2_monitor_v1.py.
#include <Arduino.h>
#define PIN_TX 17
#define PIN_RX 16
#define PIN_DE 21
static const uint32_t TURN_MS = 2, LEAD_MS = 3;      // rest before we take the line; time we hold it still before the first byte, so that the other side can throw away what it heard while nobody talked
static uint8_t w[8];                                 // the last 8 bytes heard: noise before a request does no harm
static uint32_t asked = 0, good = 0, damaged = 0, silent = 0, turn[4] = {0, 0, 0, 0}, nextLine = 1000;
static uint16_t crc16(const uint8_t *p, size_t n) {
  uint16_t c = 0xFFFF;
  for (size_t i = 0; i < n; i++) { c ^= p[i]; for (int k = 0; k < 8; k++) c = (c & 1) ? (uint16_t)((c >> 1) ^ 0xA001) : (uint16_t)(c >> 1); }
  return c;
}
static void answer(uint8_t id) {                     // id 0 to 3 = unit 1 to 4
  uint32_t n = asked++, t = turn[id]++; uint8_t f[16]; size_t len = 0;
  if (n % 10 == 4) { silent++; return; }
  int32_t v = (int32_t)((t * 37u + id * 1111u) % 4001u) - 2000;
  f[len++] = id + 1; f[len++] = id == 3 ? 4 : 3; f[len++] = id == 3 ? 2 : 4;
  for (int s = id == 3 ? 8 : 24; s >= 0; s -= 8) f[len++] = (uint8_t)((uint32_t)v >> s);
  uint16_t c = crc16(f, len); bool bad = n % 10 == 9; if (bad) c ^= 0x0001;
  f[len++] = c & 0xFF; f[len++] = c >> 8;
  delay(TURN_MS); digitalWrite(PIN_DE, HIGH); delay(LEAD_MS);
  Serial2.write(f, len); Serial2.flush();            // flush waits until the last byte has gone out
  delayMicroseconds(100); digitalWrite(PIN_DE, LOW);
  if (bad) damaged++; else good++;
}
static void take(uint8_t b) {
  memmove(w, w + 1, 7); w[7] = b;
  if (w[0] < 1 || w[0] > 4 || w[1] != (w[0] == 4 ? 4 : 3) || w[2] || w[3] || w[4] || w[5] != (w[0] == 4 ? 1 : 2)) return;
  if (crc16(w, 6) != (uint16_t)(w[6] | w[7] << 8)) return;
  uint8_t id = w[0] - 1; memset(w, 0, 8); answer(id);
}
void setup() { digitalWrite(PIN_DE, LOW); pinMode(PIN_DE, OUTPUT); digitalWrite(PIN_DE, LOW); Serial.begin(115200); Serial2.begin(19200, SERIAL_8N1, PIN_RX, PIN_TX); nextLine = millis() + 1000; }
void loop() {
  while (Serial2.available()) take((uint8_t)Serial2.read());
  uint32_t now = millis();
  if ((int32_t)(now - nextLine) >= 0) {
    nextLine += 1000;
    Serial.printf("ESP32 heard %lu requests; answered %lu, damaged %lu, kept silent %lu\n", (unsigned long)asked, (unsigned long)good, (unsigned long)damaged, (unsigned long)silent);
  }
}
