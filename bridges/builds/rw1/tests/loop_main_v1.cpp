// loop_main_v1.cpp (build rw1): the ESP32 sketch and the Tang design together: the sketch's Serial2 on two simulated wires. Prints what the PC would get: "T <line>" from the Tang, "E <line>" from the ESP32.
//   arguments: seconds, error of the ESP32's baud rate in 1/1000, wires (bit 0: IO17 to 72 there, bit 1: 86 to IO16 there), second at which the wires get so (before it both are there)
#include "Vrw1_top_v1.h"
#include "verilated.h"
#include "Arduino.h"
#include <deque>
#include <string>
static Vrw1_top_v1 *d; static uint64_t clk = 0; static double CPB; static int wires = 3; static uint64_t from = 0; SimUsb Serial; SimLine Serial2;
static std::deque<uint8_t> out, in; static int baud = 0, prx = 0, ptx = 0;
struct Rx { double cpb; int st = 0; double at = 0; int v = 0; std::deque<uint8_t> *q; void step(int w) { if (!st) { if (!w) { st = 1; at = clk + 1.5 * cpb; v = 0; } } else if (clk >= at) { if (st <= 8) { v |= w << (st - 1); st++; at += cpb; } else { if (w) q->push_back(v); st = 0; } } } };
static std::deque<uint8_t> usb; static Rx rl, ru; static int tb = 0, tv = 0; static double ta = 0; static int txw = 1; static std::string ul;
static void step() {
  if (!tb && !out.empty()) { tv = 0x200 | out.front() << 1; out.pop_front(); tb = 10; ta = clk; }
  if (tb && tb < 11 && clk >= ta) { txw = tv & 1; tv >>= 1; tb--; ta += CPB; if (!tb) { tb = 11; } } else if (tb == 11 && clk >= ta) { tb = 0; }
  int w = clk < from ? 3 : wires; d->LINE_IN = (w & 1) ? txw : 1;
  d->BOARD_CLK = 1; d->eval(); d->BOARD_CLK = 0; d->eval(); clk++;
  rl.step((w & 2) ? d->LINE_OUT : 1); ru.step(d->UART_TX);
  while (!usb.empty()) { char c = usb.front(); usb.pop_front(); if (c == '\n') { std::printf("T %s\n", ul.c_str()); ul.clear(); } else ul += c; }
}
uint32_t millis() { return clk / 27000; }
void delay(uint32_t ms) { uint64_t e = clk + 27000ull * ms; while (clk < e) step(); }
void SimUsb::printf(const char *f, ...) { va_list a; va_start(a, f); std::printf("E "); vprintf(f, a); va_end(a); }
void SimLine::begin(int b, int, int rx, int tx) { baud = b; prx = rx; ptx = tx; }
void SimLine::write(const uint8_t *p, size_t n) { while (n--) out.push_back(*p++); }
int SimLine::available() { return in.size(); } int SimLine::read() { int v = in.front(); in.pop_front(); return v; }
void setup(); void loop();
int main(int c, char **v) {
  double secs = atof(v[1]); double err = atof(v[2]) / 1000; wires = atoi(v[3]); from = (uint64_t)(atof(v[4]) * 27e6); d = new Vrw1_top_v1;
  CPB = 27e6 / 19200 * (1 + err); rl.cpb = CPB; rl.q = &in; ru.cpb = 27e6 / 115200; ru.q = &usb;
  setup(); if (baud != 19200 || prx != 16 || ptx != 17) { std::printf("wrong pins or speed\n"); return 1; }
  while (clk < secs * 27e6) { loop(); for (int i = 0; i < 2700; i++) step(); } return 0; }
