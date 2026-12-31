// rw4_units_and_gps_v1.ino (bridges, build rw4): the ESP32 plays four Modbus units on one line and a GPS receiver on another, both at once.
// The two players are those of builds rw2 (rw2_modbus_units_v1) and rw3 (rw3_fake_gps_v1), unchanged but for the port the GPS uses.
// Board: "ESP32 Dev Module" (the ESP32-WROOM-32E kit), Arduino IDE.
//   IO17 -> Tang pin 72     IO16 <- Tang pin 86     IO4 -> Tang pin 71     GND -- GND      (IO21 is the talk line for an RS-485 module)
//   Modbus 19200 baud, GPS 9600 baud. Of every ten requests the 5th gets no answer, the 10th a damaged one; every 10th second one GPS sentence is damaged.
#include <Arduino.h>
#define PIN_TX 17
#define PIN_RX 16
#define PIN_DE 21
#define PIN_GPS 4
// ---- the Modbus units
static const uint32_t TURN_MS = 2, LEAD_MS = 3;      // rest before we take the line; time we hold it still before the first byte, so that the other side can throw away what it heard while nobody talked
static uint8_t w[8];                                 // the last 8 bytes heard: noise before a request does no harm
static uint32_t asked = 0, good = 0, damaged = 0, silent = 0, turn[4] = {0, 0, 0, 0};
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
// ---- the GPS
static uint32_t sec = 0, sentences = 0, spoiled = 0, nextAt = 0;
static char s[100];
static void send(bool hurt) {                          // s holds what stands between $ and *
  uint8_t x = 0; for (char *p = s; *p; p++) x ^= (uint8_t)*p;
  if (hurt) { s[20] ^= 1; spoiled++; }
  char e[8]; snprintf(e, sizeof e, "*%02X\r\n", x);
  Serial1.write((const uint8_t *)"$", 1); Serial1.write((const uint8_t *)s, strlen(s)); Serial1.write((const uint8_t *)e, strlen(e)); sentences++;
}
static void minutes(char *o, size_t n, int w, long e5) { // 1e-5 degree -> [d]ddmm.mmmmm
  long a = e5 < 0 ? -e5 : e5, d = a / 100000, m = (a % 100000) * 60; snprintf(o, n, "%0*ld%02ld.%05ld", w, d, m / 100000, m % 100000);
}
static void second_() {
  uint32_t t = sec++; bool fix = t >= 5; uint32_t day = 36000 + t; char hms[12], la[16], lo[16];
  snprintf(hms, sizeof hms, "%02lu%02lu%02lu.00", (unsigned long)(day / 3600 % 24), (unsigned long)(day / 60 % 60), (unsigned long)(day % 60));
  long k = t % 40, east = (k < 20 ? k : 40 - k) * 9 - 90; minutes(la, sizeof la, 2, 5147790 + (long)(t % 7)); minutes(lo, sizeof lo, 3, east); char ew = east < 0 ? 'W' : 'E';
  if (fix) {
    snprintf(s, sizeof s, "GPRMC,%s,A,%s,N,%s,%c,12.150,%s,311226,,,A", hms, la, lo, ew, k < 20 ? "90.00" : "270.00"); send(false);
    snprintf(s, sizeof s, "GPVTG,%s,T,,M,12.150,N,22.502,K,A", k < 20 ? "90.00" : "270.00"); send(false);
    snprintf(s, sizeof s, "GPGGA,%s,%s,N,%s,%c,1,%02lu,1.24,%ld.%lu,M,45.4,M,,", hms, la, lo, ew, (unsigned long)(6 + t % 4), (long)46, (unsigned long)(t % 10)); send(t % 10 == 9);
    snprintf(s, sizeof s, "GPGSA,A,3,05,07,13,15,20,28,30,,,,,,2.31,1.24,1.95"); send(false);
  } else {
    snprintf(s, sizeof s, "GPRMC,%s,V,,,,,,,,,,N", hms); send(false);
    snprintf(s, sizeof s, "GPVTG,,,,,,,,,N"); send(false);
    snprintf(s, sizeof s, "GPGGA,%s,,,,,0,00,99.99,,,,,,", hms); send(false);
    snprintf(s, sizeof s, "GPGSA,A,1,,,,,,,,,,,,,99.99,99.99,99.99"); send(false);
  }
  snprintf(s, sizeof s, "GPGSV,3,1,09,05,45,211,31,07,62,284,35,08,12,325,22,13,55,130,38"); send(false);
  snprintf(s, sizeof s, "GPGSV,3,2,09,15,28,176,33,20,17,058,27,28,38,094,34,30,71,265,36"); send(false);
  snprintf(s, sizeof s, "GPGSV,3,3,09,14,08,021,"); send(false);
  if (fix) snprintf(s, sizeof s, "GPGLL,%s,N,%s,%c,%s,A,A", la, lo, ew, hms); else snprintf(s, sizeof s, "GPGLL,,,,,%s,V,N", hms);
  send(false);
  Serial.printf("ESP32 plays GPS: second %lu, %lu sentences, %lu damaged\n", (unsigned long)sec, (unsigned long)sentences, (unsigned long)spoiled);
}
// ---- both
void setup() {
  digitalWrite(PIN_DE, LOW); pinMode(PIN_DE, OUTPUT); digitalWrite(PIN_DE, LOW); Serial.begin(115200);
  Serial2.begin(19200, SERIAL_8N1, PIN_RX, PIN_TX);
  Serial1.setTxBufferSize(1024); Serial1.begin(9600, SERIAL_8N1, -1, PIN_GPS);   // the room for a whole second of sentences: writing must not hold up the Modbus answers
  delay(200); nextAt = millis();
}
void loop() {
  while (Serial2.available()) take((uint8_t)Serial2.read());
  if ((int32_t)(millis() - nextAt) >= 0) {
    nextAt += 1000; second_();
    Serial.printf("ESP32 heard %lu requests; answered %lu, damaged %lu, kept silent %lu\n", (unsigned long)asked, (unsigned long)good, (unsigned long)damaged, (unsigned long)silent);
  }
}
