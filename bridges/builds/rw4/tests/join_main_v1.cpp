// join_main_v1.cpp (build rw4): both sides of wf_two_in_v1 rush at random; every word has a running number. A keeps to 16 waiting words except in the last part, where it does not and the losses must be counted.
#include "Vwf_two_in_v1.h"
#include "verilated.h"
#include <cstdio>
#include <deque>
int main() { auto *d = new Vwf_two_in_v1; uint32_t r = 5; auto rnd = [&](int n) { r = r * 1664525u + 1013904223u; return (r >> 12) % n; }; long bad = 0, out = 0, both = 0, lost = 0; uint32_t na = 0, nb = 0, ea = 0, eb = 0; std::deque<uint32_t> wait; bool bv = false;
  d->rst = 1; for (int i = 0; i < 2; i++) { d->clk = 0; d->eval(); d->clk = 1; d->eval(); } d->rst = 0;
  for (long t = 0; t < 4000000; t++) { bool flood = t > 3000000; int pa = 2 + (t >> 14) % 9, pb = 2 + (t >> 16) % 7, pq = 1 + (t >> 15) % 6; bool av = rnd(pa) == 0 && (flood || wait.size() < 16); bool full = wait.size() == 16; if (!bv && rnd(pb) == 0) bv = true;
    d->clk = 0; d->a_v = av; d->a = 0x80000000u | (na & 0xFFFFFFF); d->b_v = bv; d->b = nb & 0xFFFFFFF; d->q_r = rnd(pq) == 0; d->eval(); both += av && bv; bool br = d->b_r, take = d->q_v && d->q_r;
    if (d->q_v != !wait.empty()) bad++; if (take) { if (wait.empty() || wait.front() != d->q) bad++; if (!wait.empty()) wait.pop_front(); out++; }
    if (br != (bv && !av && !full)) bad++; if (av) { if (!full) wait.push_back(0x80000000u | (na & 0xFFFFFFF)); else lost++; na++; } if (br) { wait.push_back(nb & 0xFFFFFFF); nb++; bv = false; }
    d->clk = 1; d->eval(); if (!flood && d->n_lost) bad++; }
  if (d->n_lost != (lost & 0xFFFF)) bad++; std::printf("%ld words out, %ld times both at once, %ld lost in the flood and counted, %ld wrong\n", out, both, lost, bad); return bad != 0; }
