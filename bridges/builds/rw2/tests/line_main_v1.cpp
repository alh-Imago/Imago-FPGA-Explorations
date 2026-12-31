// line_main_v1.cpp (build rw2): the ESP32 sketch, two RS-485 modules with the pair between them, and the Tang design together. Prints what the PC would get: "T <line>" from the Tang, "E <line>" from the ESP32; at the end "Z <clocks in which both ends drove the line>".
//   arguments: seconds; error of the ESP32's baud rate in 1/1000; line; fault
//   line: 0 = no modules, three wires crossed; 1, 2, 3 = modules, and while nobody talks the receivers show rest, the opposite, noise
//   fault: 0 none; 1 pair off; 2 A and B changed over at one end; 3 Tang's RTS wire off (module listens); 4 ESP32's RTS wire off; 5 Tang TX-O off; 6 Tang's RTS stuck high; 7 TX-O and RX-I changed over at the Tang; 8 ESP32 without power
//   A module: RTS high = it drives the pair and its receiver output is let go (the pull-up of the pin gives rest). RTS low = it listens.
#include "Vrw2_top_v1.h"
#include "verilated.h"
#include "Arduino.h"
#include <deque>
#include <string>
static Vrw2_top_v1 *d; static uint64_t clk = 0, both = 0; static double CPB; static int line = 1, fault = 0; SimUsb Serial; SimLine Serial2; static std::deque<uint8_t> out, in; static int baud = 0, prx = 0, ptx = 0, de = 0, deout = 0;
struct Rx { double cpb; int st = 0; double at = 0; int v = 0; std::deque<uint8_t> *q; void step(int w) { if (!st) { if (!w) { st = 1; at = clk + 1.5 * cpb; v = 0; } } else if (clk >= at) { if (st <= 8) { v |= w << (st - 1); st++; at += cpb; } else { if (w) q->push_back(v); st = 0; } } } };
static std::deque<uint8_t> usb; static Rx rl, ru; static int tb = 0, tv = 0; static double ta = 0; static int txw = 1, noise = 1; static uint32_t rnd = 12345; static std::string ul;
static void step() {
  if (!tb && !out.empty()) { tv = 0x200 | out.front() << 1; out.pop_front(); tb = 10; ta = clk; }
  if (tb && tb < 11 && clk >= ta) { txw = tv & 1; tv >>= 1; tb--; ta += CPB; if (!tb) tb = 11; } else if (tb == 11 && clk >= ta) tb = 0;
  if (clk % 540 == 0) { rnd = rnd * 1664525u + 1013904223u; if ((rnd >> 24) < 60) noise ^= 1; }       // a change about every 85 microseconds
  int tin, ein; bool off = fault == 8;
  if (line == 0) { tin = (fault == 1 || fault == 5 || off) ? 1 : txw; ein = fault == 1 ? 1 : d->LINE_OUT; }
  else {
    int rest = line == 1 ? 1 : line == 2 ? 0 : noise, tde = fault == 3 ? 0 : fault == 6 ? 1 : d->LINE_DE, ede = (fault == 4 || off) ? 0 : de && deout, tdi = fault == 7 ? 1 : d->LINE_OUT, edi = txw;
    int bt, be;                                                                                       // the pair as each end sees it
    if (fault == 1) { bt = tde ? tdi : rest; be = ede ? edi : rest; }
    else { int e2 = fault == 2 ? !edi : edi; int b = tde && ede ? (tdi & e2) : tde ? tdi : ede ? e2 : rest; both += tde && ede; bt = b; be = fault == 2 ? ((tde || ede) ? !b : rest) : b; }
    tin = (tde || fault == 5 || fault == 7) ? 1 : bt; ein = ede ? 1 : be;
  }
  d->LINE_IN = tin; d->BOARD_CLK = 1; d->eval(); d->BOARD_CLK = 0; d->eval(); clk++;
  rl.step(ein); ru.step(d->UART_TX);
  while (!usb.empty()) { char c = usb.front(); usb.pop_front(); if (c == '\n') { std::printf("T %s\n", ul.c_str()); ul.clear(); } else ul += c; }
}
uint32_t millis() { return clk / 27000; }
void delay(uint32_t ms) { uint64_t e = clk + 27000ull * ms; while (clk < e) step(); }
void delayMicroseconds(uint32_t us) { uint64_t e = clk + 27ull * us; while (clk < e) step(); }
void pinMode(int p, int m) { if (p == 21) deout = m; }
void digitalWrite(int p, int v) { if (p == 21) de = v; }
void SimUsb::printf(const char *f, ...) { va_list a; va_start(a, f); std::printf("E "); vprintf(f, a); va_end(a); }
void SimLine::begin(int b, int, int rx, int tx) { baud = b; prx = rx; ptx = tx; }
void SimLine::write(const uint8_t *p, size_t n) { while (n--) out.push_back(*p++); }
void SimLine::flush() { while (tb || !out.empty()) step(); }
int SimLine::available() { return in.size(); } int SimLine::read() { int v = in.front(); in.pop_front(); return v; }
void setup(); void loop();
int main(int c, char **v) {
  double secs = atof(v[1]); double err = atof(v[2]) / 1000; line = atoi(v[3]); fault = atoi(v[4]); d = new Vrw2_top_v1;
  CPB = 27e6 / 19200 * (1 + err); rl.cpb = CPB; rl.q = &in; ru.cpb = 27e6 / 115200; ru.q = &usb;
  setup(); if (baud != 19200 || prx != 16 || ptx != 17) { std::printf("wrong pins or speed\n"); return 1; }
  while (clk < secs * 27e6) { if (fault != 8) loop(); for (int i = 0; i < 27000; i++) step(); }       // the ESP32 gets its bytes about 1 ms late, as its UART hands them over in bunches
  std::printf("Z %llu\n", (unsigned long long)both); return 0; }
