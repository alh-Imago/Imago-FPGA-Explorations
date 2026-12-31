// rw3_fake_gps_v1.ino (bridges, build rw3): the ESP32 plays a NEO-6M GPS receiver, for trying the Tang before the real one is there.
// Board: "ESP32 Dev Module" (the ESP32-WROOM-32E kit), Arduino IDE.
//   IO17 -> Tang pin 72, 9600 baud 8N1      GND -- GND
// Once a second the eight sentences such a receiver sends. After switching on: 5 s without a fix (empty fields), then it walks to and fro across the line of zero longitude at Greenwich, so that west and east both come.
// Every 10th second one character of the position sentence is changed on its way: the Tang must refuse it.
// USB serial (115200): one line a second for people and for rw3_monitor_v1.py.
#include <Arduino.h>
#define PIN_TX 17
#define PIN_RX 16
static uint32_t sec = 0, sentences = 0, damaged = 0, nextAt = 0;
static char s[100];
static void send(bool hurt) {                          // s holds what stands between $ and *
  uint8_t x = 0; for (char *p = s; *p; p++) x ^= (uint8_t)*p;
  if (hurt) { s[20] ^= 1; damaged++; }
  char e[8]; snprintf(e, sizeof e, "*%02X\r\n", x);
  Serial2.write((const uint8_t *)"$", 1); Serial2.write((const uint8_t *)s, strlen(s)); Serial2.write((const uint8_t *)e, strlen(e)); sentences++;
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
  Serial.printf("ESP32 plays GPS: second %lu, %lu sentences, %lu damaged\n", (unsigned long)sec, (unsigned long)sentences, (unsigned long)damaged);
}
void setup() { Serial.begin(115200); Serial2.begin(9600, SERIAL_8N1, PIN_RX, PIN_TX); delay(200); nextAt = millis(); }
void loop() { if ((int32_t)(millis() - nextAt) >= 0) { nextAt += 1000; second_(); } }
