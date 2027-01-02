// lines_main_v4.cpp (front): a servo that is there: it goes where its pulses say, 600 us of width in 0.1 s, and the potentiometer on its shaft is read at IO35; the stick rests 2.5 s at each place. Fault 8: the arm is held fast from 6 to 12 s, and the stick stays; 9: the potentiometer's wire off, reads 0, from 6 to 10 s; 10: nothing turns the potentiometer. Version 3: fault 7: a servo's motor shakes the wire from the end of each pulse until 5 ms after its start: edges that are seen, though the line is low again when looked at, and short spikes that are seen high. as version 2, and the ESP32 sees the servo pins (SERVO_A, SERVO_B in conf.h) with interrupts, and a stick that is moved (analogRead). Version 2: an ESP32 sketch that plays the devices, and a generated design, on plain wires. After both_main_v1.cpp (build rw4). Prints what the PC would get: "T <line>" from the board, "E <line>" from the ESP32.
//   arguments: seconds, error of the ESP32's baud rates in 1/1000, fault (0 none; 1 wire into line 0 off; 2 wire into line 1 off; 3 those two changed over; 4, 5 disturbances on the wire into line 0, 1; 6 wire into line 0 off from 6.2 to 9.3 s)
//   from the test, in conf.h: HZ (clock of the card), TOP, SET1 (line 1), USBCPB, OUT0, OUT1 (line 0, 1 asks), and what the sketch must open: the pins WANT0 "baud,rx,tx" and WANT1 (rx -1: a GPS)
#include "conf.h"
#include TOPH
#include "verilated.h"
#include "Arduino.h"
#include <deque>
#include <string>
static TOP *d; static uint64_t clk = 0; static double err = 0; static int fault = 0; SimUsb Serial; static std::deque<uint8_t> in[2], usb; static std::string ul; static const int WANT[2][3] = {{WANT0}, {WANT1}};
struct Tx { double cpb = 1; std::deque<uint8_t> o; int n = 0, v = 0, w = 1; double at = 0; void step() { if (!n && !o.empty()) { v = 0x200 | o.front() << 1; o.pop_front(); n = 10; at = clk; } if (n && n < 11 && clk >= at) { w = v & 1; v >>= 1; n--; at += cpb; if (!n) n = 11; } else if (n == 11 && clk >= at) n = 0; } bool idle() { return !n && o.empty(); } };
struct Rx { double cpb = 1; std::deque<uint8_t> *q = nullptr; int st = 0, v = 0; double at = 0; void step(int w) { if (!q) return; if (!st) { if (!w) { st = 1; at = clk + 1.5 * cpb; v = 0; } } else if (clk >= at) { if (st <= 8) { v |= w << (st - 1); st++; at += cpb; } else { if (w) q->push_back(v); st = 0; } } } };
static Tx t[2]; static Rx r[2], ru; static uint32_t rnd = 99; static int hit = 0; SimLine Serial1, Serial2; static int at[2] = {-1, -1};   // which line a serial port plays: Serial2, Serial1
static void (*isr[40])() = {}; static int lev[2]; static int spike = 0; static uint64_t up0 = 0; static int servo(int i) { return i ? (SERVO_B) : (SERVO_A) | spike; }
int digitalRead(int p) { return p == 27 ? servo(0) : p == 26 ? servo(1) : 0; } uint32_t micros() { return clk / (HZ / 1000000); } void attachInterrupt(int p, void (*f)(), int) { isr[p] = f; } static double place = 1900; static uint64_t rose = 0;
int analogRead(int p) { uint64_t t = clk / (HZ / 1000); static const int AT[] = {1842, 400, 3900, 1842, 2600, 1200}; if (p == 35) { if (fault == 9 && t > 6000 && t < 10000) return 0; int v = (place - 500) / 2000 * 4095 + (int)(t % 3); return v < 0 ? 0 : v > 4095 ? 4095 : v; } return AT[fault == 8 && t > 5000 && t < 12500 ? 2 : t / 2500 % 6] + (t % 3); }
static void step() {
  t[0].step(); t[1].step(); if (clk % (HZ / 10000) == 0) { rnd = rnd * 1664525u + 1013904223u; hit = !hit && (rnd >> 16) % 5000 == 0; }
  int a = t[0].w, b = t[1].w; if (fault == 1 || (fault == 6 && clk > 62ull * HZ / 10 && clk < 93ull * HZ / 10)) a = 1; if (fault == 2) b = 1; if (fault == 3) std::swap(a, b); if (fault == 4) a ^= hit; if (fault == 5) b ^= hit;
  d->LINE0_IN = a; SET1(b); d->BOARD_CLK = 1; d->eval(); d->BOARD_CLK = 0; d->eval(); clk++; r[0].step(OUT0); r[1].step(OUT1); ru.step(d->UART_TX);
  for (int i = 0; i < 2; i++) if (servo(i) != lev[i]) { lev[i] = servo(i); if (!i && !spike) { if (lev[0]) rose = clk; else if (rose) { double to = (double)(clk - rose) / (HZ / 1000000), go = to - place; if (fault != 10 && !(fault == 8 && clk > 6ull * HZ && clk < 12ull * HZ)) place += go > 120 ? 120 : go < -120 ? -120 : go; } } if (isr[27 - i]) isr[27 - i](); }
  if ((SERVO_A) && !spike) { static uint64_t was = 0; if (clk - was > 1) up0 = clk; was = clk; }
  if (fault == 7 && isr[27] && !(SERVO_A) && clk - up0 < HZ / 200 + (rnd >> 8) % (HZ / 2000)) { if (clk % (HZ / 7000) == 0) isr[27](); if (clk % (HZ / 900) == 0) { spike = 1; isr[27](); spike = 0; isr[27](); } }
  while (!usb.empty()) { char c = usb.front(); usb.pop_front(); if (c == '\n') { std::printf("T %s\n", ul.c_str()); ul.clear(); } else ul += c; }
}
uint32_t millis() { return clk / (HZ / 1000); }
void delay(uint32_t ms) { uint64_t e = clk + (uint64_t)(HZ / 1000) * ms; while (clk < e) step(); }
void delayMicroseconds(uint32_t us) { uint64_t e = clk + (uint64_t)(HZ / 1000000) * us; while (clk < e) step(); }
void pinMode(int, int) {} void digitalWrite(int, int) {}
void SimUsb::printf(const char *f, ...) { va_list a; va_start(a, f); std::printf("E "); vprintf(f, a); va_end(a); }
void SimLine::begin(int b, int, int rx, int tx) {
  int l = -1; for (int i = 0; i < 2; i++) if (WANT[i][0] == b && WANT[i][1] == rx && WANT[i][2] == tx) l = i;
  if (l < 0) { std::printf("wrong pins or speed: %d baud, rx %d, tx %d\n", b, rx, tx); exit(1); }
  at[this == &Serial1] = l; double c = (double)HZ / b * (1 + err); t[l].cpb = c; if (rx >= 0) { r[l].cpb = c; r[l].q = &in[l]; } }
#define L at[this == &Serial1]
void SimLine::write(const uint8_t *p, size_t n) { while (n--) t[L].o.push_back(*p++); }
void SimLine::flush() { while (!t[L].idle()) step(); }
int SimLine::available() { return in[L].size(); } int SimLine::read() { int v = in[L].front(); in[L].pop_front(); return v; }
void setup(); void loop();
int main(int c, char **v) { double secs = atof(v[1]); err = atof(v[2]) / 1000; fault = atoi(v[3]); d = new TOP; ru.cpb = USBCPB; ru.q = &usb; setup(); while (clk < secs * (double)HZ) { loop(); for (int i = 0; i < HZ / 1000; i++) step(); } return 0; }
