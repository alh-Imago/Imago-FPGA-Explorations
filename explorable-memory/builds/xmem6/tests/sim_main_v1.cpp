// SIMULATION ONLY: runs the chip and plays the JTAG cable. stdin: "s <chain> <width> <hex>" one scan, answers the bits read; "t <n>" n clocks, answers the led bits and clock count; "q"
#include "Vsimtop.h"
#include "verilated.h"
#include <cstdio>
#include <cstring>
#include <vector>
static int g_chain = 0, g_bits = 0, g_tdo = 0;
extern "C" int jt_get(int chain, int tdo) { if (chain == g_chain) { g_tdo = tdo & 1; return g_bits | 4; } return 0; }
static Vsimtop *t; static unsigned long long clocks = 0;
static void step(int n) { while (n--) { t->SYS_CLK = 1; t->eval(); t->SYS_CLK = 0; t->eval(); clocks++; } }
int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv); t = new Vsimtop; t->SYS_CLK = 0; t->eval(); static char line[1 << 16], hex[1 << 16]; char c;
    while (fgets(line, sizeof line, stdin)) {
        c = line[0];
        if (c == 'q') break;
        if (c == 't') { int n; sscanf(line + 1, "%d", &n); step(n); printf("%d %llu\n", (int)t->led, clocks); }
        if (c == 's') {
            int ch, w; sscanf(line + 1, "%d %d %s", &ch, &w, hex); int L = strlen(hex); std::vector<int> in(w), out(w);
            auto hv = [](char x) { return x <= '9' ? x - '0' : (x | 32) - 'a' + 10; };
            for (int i = 0; i < w; i++) { int d = L - 1 - i / 4; in[i] = d >= 0 ? (hv(hex[d]) >> (i % 4)) & 1 : 0; }
            g_chain = ch; g_bits = 0; step(6); g_bits = 1; step(6); g_bits = 0; step(8);                       // capture
            for (int i = 0; i < w; i++) { g_bits = 8 | (in[i] << 4); step(5); out[i] = g_tdo; g_bits |= 2; step(5); }   // read before the rising edge, then clock it in
            g_bits = 8; step(5); g_bits = 0; step(6); g_chain = 0; step(20);
            for (int d = (w + 3) / 4 - 1; d >= 0; d--) { int v = 0; for (int k = 0; k < 4; k++) if (4 * d + k < w) v |= out[4 * d + k] << k; putchar("0123456789abcdef"[v]); }
            putchar('\n');
        }
        fflush(stdout);
    }
    return 0;
}
