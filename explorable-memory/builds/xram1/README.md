# Build xram1: how deep can a 32-bit block RAM be on the Tang Nano 20K?

A test, not a design. xmem3 uses 35 of the 46 block RAMs because only one shape is known to read right on this card with this toolchain: 32 bits wide and 32 words deep, about 6 % of what one block RAM holds. This tries the same width at 64, 128, 256 and 512 words.

```
sh build/build_xram_v1.sh       # under a minute
sh card/run_xram_v1.sh          # loads the card (SRAM only) and tests, about 15 seconds
```

Two controls must pass (LUT RAM, and the 32-word shape), and one unit is broken on purpose (an address bit cut) and must be caught; otherwise the result says that nothing can be concluded. For a depth that fails, it names the address bits that have no effect.

Status: [`LEDGER.md`](LEDGER.md).
