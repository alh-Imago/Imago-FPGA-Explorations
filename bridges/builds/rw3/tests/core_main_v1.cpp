// core_main_v1.cpp (build rw3): bytes of a file through wf_gps_rx_v1, 100 clocks a byte. Prints G (good), X <why>, W <word>, each with the number of the byte.
#include "Vwf_gps_rx_v1.h"
#include "verilated.h"
#include <cstdio>
int main(int c, char **v) { auto *d = new Vwf_gps_rx_v1; FILE *f = fopen(v[1], "rb"); int ch; long n = 0; d->wr = 1; d->rst = 1; auto t = [&]() { d->clk = 1; d->eval(); d->clk = 0; d->eval(); if (d->rst) return; if (d->ev_ok) printf("%ld G\n", n); if (d->ev_bad) printf("%ld X %d\n", n, d->ev_why); if (d->wv) printf("%ld W %08X\n", n, d->word); }; t(); t(); d->rst = 0;
  while ((ch = fgetc(f)) != EOF) { n++; d->b = ch; d->bv = 1; t(); d->bv = 0; for (int i = 0; i < 99; i++) t(); } return 0; }
