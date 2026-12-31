// rw1_modbus_box_v1.ino (bridges, build rw1): the ESP32 plays four Modbus sensors on a real wire and checks what the Tang sends back.
// Board: "ESP32 Dev Module" (the ESP32-WROOM-32E kit), Arduino IDE.
//   IO17 -> Tang pin 72    Modbus RTU response frames, 19200 baud, 8N1       (the frame rule of modbus_fake_sensor_v1, build wfsens5)
//   IO16 <- Tang pin 86    the same readings as text, $PSNS,<channel>,<value>*HH, 19200 baud, 8N1
//   GND  -- GND
// Ten frames a second. Unit n%4+1: units 1 to 3 function 3 with 4 bytes, unit 4 function 4 with 2 bytes. Every 10th frame has a damaged check sum on purpose: it must NOT come back.
// USB serial (115200): one line a second for people and for rw1_monitor_v1.py. Every good frame must come back within 300 ms, in order, with the right channel, value and check sum.
#include <Arduino.h>
#ifndef PIN_TX
#define PIN_TX 17
#define PIN_RX 16
#endif
static const uint32_t EVERY = 100, WAIT = 300;
struct Due { uint8_t ch; int32_t v; uint32_t at; };
static Due due[8]; static uint8_t nd = 0;
static uint32_t frameno = 0, good = 0, damaged = 0, back = 0, wrong = 0, missing = 0, nextFrame = 0, nextLine = 1000;
static char line[40]; static uint8_t ln = 0;
static uint16_t crc16(const uint8_t *p, size_t n) {
  uint16_t c = 0xFFFF;
  for (size_t i = 0; i < n; i++) { c ^= p[i]; for (int k = 0; k < 8; k++) c = (c & 1) ? (uint16_t)((c >> 1) ^ 0xA001) : (uint16_t)(c >> 1); }
  return c;
}
static void dropFirst() { for (uint8_t i = 1; i < nd; i++) due[i - 1] = due[i]; nd--; }
static void sendFrame(uint32_t now) {
  uint32_t n = frameno++, t = n / 4; uint8_t id = n % 4, f[16]; size_t len = 0;
  int32_t v = (int32_t)((t * 37u + id * 1111u) % 4001u) - 2000;
  f[len++] = id + 1; f[len++] = id == 3 ? 4 : 3; f[len++] = id == 3 ? 2 : 4;
  for (int s = id == 3 ? 8 : 24; s >= 0; s -= 8) f[len++] = (uint8_t)((uint32_t)v >> s);
  uint16_t c = crc16(f, len); bool bad = n % 10 == 9; if (bad) c ^= 0x0001;
  f[len++] = c & 0xFF; f[len++] = c >> 8;
  Serial2.write(f, len);
  if (bad) damaged++;
  else { good++; if (nd == 8) { missing++; dropFirst(); } due[nd].ch = id; due[nd].v = v; due[nd].at = now; nd++; }
}
static bool readLine(uint8_t *ch, int32_t *v) {   // $PSNS,<channel>,<value>*HH, exactly
  line[ln] = 0; char *star = strchr(line, '*'); if (!star || strncmp(line, "$PSNS,", 6)) return false;
  uint8_t x = 0; for (char *p = line + 1; p < star; p++) x ^= (uint8_t)*p;
  char want[40]; char *e; long a = strtol(line + 6, &e, 10); if (*e != ',') return false; long b = strtol(e + 1, &e, 10); if (e != star || a < 0 || a > 15) return false;
  snprintf(want, sizeof want, "$PSNS,%ld,%ld*%02X", a, b, x); if (strcmp(want, line)) return false;
  *ch = a; *v = b; return true;
}
static void take(char c) {
  if (c == '\r') return;
  if (c != '\n') { if (ln < sizeof line - 1) line[ln++] = c; return; }
  uint8_t ch; int32_t v; bool ok = readLine(&ch, &v); ln = 0;
  uint8_t at = 0; while (ok && at < nd && !(due[at].ch == ch && due[at].v == v)) at++;
  if (!ok || at == nd) { wrong++; return; }
  while (at--) { missing++; dropFirst(); }        // those before it never came
  dropFirst(); back++;
}
void setup() { Serial.begin(115200); Serial2.begin(19200, SERIAL_8N1, PIN_RX, PIN_TX); delay(200); nextFrame = millis(); nextLine = millis() + 1000; }
void loop() {
  while (Serial2.available()) take((char)Serial2.read());
  uint32_t now = millis();
  while (nd && now - due[0].at > WAIT) { missing++; dropFirst(); }
  if ((int32_t)(now - nextFrame) >= 0) { nextFrame += EVERY; sendFrame(now); }
  if ((int32_t)(now - nextLine) >= 0) {
    nextLine += 1000;
    Serial.printf("ESP32 sent %lu good and %lu damaged; back %lu right, %lu wrong, %lu missing\n", (unsigned long)good, (unsigned long)damaged, (unsigned long)back, (unsigned long)wrong, (unsigned long)missing);
  }
}
