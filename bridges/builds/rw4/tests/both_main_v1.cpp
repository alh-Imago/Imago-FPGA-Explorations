// both_main_v1.cpp (build rw4): the ESP32 sketch that plays both, and the Tang design, on plain wires. Prints what the PC would get: "T <line>" from the Tang, "E <line>" from the ESP32.
//   arguments: seconds, error of the ESP32's baud rates in 1/1000, fault (0 none; 1 Modbus answer wire off; 2 GPS wire off; 3 the two wires to the Tang changed over; 4 disturbances on the GPS wire; 5 disturbances on the Modbus answer wire; 6 Modbus answer wire off from 6.2 to 9.3 s)
#include "Vrw4_top_v1.h"
#include "verilated.h"
#include "Arduino.h"
#include <deque>
#include <string>
static Vrw4_top_v1 *d; static uint64_t clk = 0; static double err = 0; static int fault = 0; SimUsb Serial; static std::deque<uint8_t> in, usb; static std::string ul;
struct Tx { double cpb; std::deque<uint8_t> o; int n = 0, v = 0, w = 1; double at = 0; void step() { if (!n && !o.empty()) { v = 0x200 | o.front() << 1; o.pop_front(); n = 10; at = clk; } if (n && n < 11 && clk >= at) { w = v & 1; v >>= 1; n--; at += cpb; if (!n) n = 11; } else if (n == 11 && clk >= at) n = 0; } bool idle() { return !n && o.empty(); } };
struct Rx { double cpb; std::deque<uint8_t> *q; int st = 0, v = 0; double at = 0; void step(int w) { if (!st) { if (!w) { st = 1; at = clk + 1.5 * cpb; v = 0; } } else if (clk >= at) { if (st <= 8) { v |= w << (st - 1); st++; at += cpb; } else { if (w) q->push_back(v); st = 0; } } } };
static Tx tm, tg; static Rx rm, ru; static uint32_t rnd = 99; static int hit = 0; SimLine Serial1, Serial2;
static void step() {
  tm.step(); tg.step(); if (clk % 2700 == 0) { rnd = rnd * 1664525u + 1013904223u; hit = !hit && (rnd >> 16) % 5000 == 0; }
  int m = tm.w, g = tg.w; if (fault == 1 || (fault == 6 && clk > 167400000ull && clk < 251100000ull)) m = 1; if (fault == 2) g = 1; if (fault == 3) std::swap(m, g); if (fault == 4) g ^= hit; if (fault == 5) m ^= hit;
  d->LINE_IN = m; d->GPS_IN = g; d->BOARD_CLK = 1; d->eval(); d->BOARD_CLK = 0; d->eval(); clk++; rm.step(d->LINE_OUT); ru.step(d->UART_TX);
  while (!usb.empty()) { char c = usb.front(); usb.pop_front(); if (c == '\n') { std::printf("T %s\n", ul.c_str()); ul.clear(); } else ul += c; }
}
uint32_t millis() { return clk / 27000; }
void delay(uint32_t ms) { uint64_t e = clk + 27000ull * ms; while (clk < e) step(); }
void delayMicroseconds(uint32_t us) { uint64_t e = clk + 27ull * us; while (clk < e) step(); }
void pinMode(int, int) {} void digitalWrite(int, int) {}
void SimUsb::printf(const char *f, ...) { va_list a; va_start(a, f); std::printf("E "); vprintf(f, a); va_end(a); }
void SimLine::begin(int b, int, int rx, int tx) { bool two = this == &Serial2; if (two ? (b != 19200 || rx != 16 || tx != 17) : (b != 9600 || tx != 4)) { std::printf("wrong pins or speed\n"); exit(1); } double c = 27e6 / b * (1 + err); if (two) { tm.cpb = c; rm.cpb = c; rm.q = &in; } else tg.cpb = c; }
void SimLine::write(const uint8_t *p, size_t n) { while (n--) (this == &Serial2 ? tm : tg).o.push_back(*p++); }
void SimLine::flush() { while (!(this == &Serial2 ? tm : tg).idle()) step(); }
int SimLine::available() { return in.size(); } int SimLine::read() { int v = in.front(); in.pop_front(); return v; }
void setup(); void loop();
int main(int c, char **v) { double secs = atof(v[1]); err = atof(v[2]) / 1000; fault = atoi(v[3]); d = new Vrw4_top_v1; ru.cpb = 27e6 / 115200; ru.q = &usb; setup(); while (clk < secs * 27e6) { loop(); for (int i = 0; i < 27000; i++) step(); } return 0; }
