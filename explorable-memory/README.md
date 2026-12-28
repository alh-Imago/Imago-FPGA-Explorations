# Explorable memory

A memory for sensor readings that is searched by sensor, value or time instead of by plain address (Alan, 28 Dec 2026).
Licences: code MIT, hardware files CERN-OHL-P (`LICENSE`, `LICENSE-HARDWARE` at the root).

## How it works

1. Each sensor owns a **row** of 8 cells in fast memory. Only changes are stored. A cell holds the value and the time since that sensor's previous reading.
2. A **full row** is copied to the next memory layer as one unit. A busy sensor can have several rows there while a slow one has none (Alan's idea, 28 Dec).
3. Eight rows make a **block** of 64 readings: one full time, then each row's finish time as the difference from the row before it.
4. Blocks wait in block RAM until the slower link has taken them, so the block RAM is also the buffer that covers a slow or paused PC.
5. A sensor silent for 255 ticks has its value stored again. Gaps then always fit 8 bits, slow rows always fill, and a steady sensor can be told from a dead one.

Cost: 20.5 bits per stored reading, against 43 for a plain list (32-bit time, 3-bit sensor, 8-bit value).

The memory levels on a Tang Nano 20K: LUT RAM (rows), block RAM (blocks), the microSD card (sectors of three blocks, xmem3), and the USB link to the PC. The on-board SDRAM could go between block RAM and the SD card later.

## Builds

| build | what | state |
|---|---|---|
| [`builds/xmem1`](builds/xmem1/LEDGER.md) | live rows, row freezing, block store | simulation, 6 of 6 tests |
| [`builds/xmem2`](builds/xmem2/README.md) | the same on the Tang Nano 20K with a serial link and a PC program | on the card, PASS (12 % of the logic, 81 MHz) |
| [`builds/xmem3`](builds/xmem3/README.md) | xmem2 plus the microSD card as the disk: logging with the PC away, looking back from the card | on the card with a 64 GB SD card, PASS (22 % of the logic, 95 MHz) |
| [`builds/xram1`](builds/xram1/README.md) | a test: how deep a 32-bit block RAM reads right on the Tang | on the card: right to the full 512 words |
| [`builds/xmem4`](builds/xmem4/README.md) | xmem3 with full-depth block RAM (5 instead of 35), twice the buffer, SD write timing | on the card, PASS; 10 minutes at full pace, nothing lost |
| [`builds/xmem5`](builds/xmem5/README.md) | the memory behind the wirefab's 1-bit sinks: 16 channels, 24-bit values | simulation, 6 of 6 runs |
| [`builds/xmem6`](builds/xmem6/README.md) | the memory in the Kintex wirefab chip (wfsens4), read over JTAG | simulation of the whole chip; card pending |

`model/explorable_memory_table_v1.html` is the simulator page (open it in a browser). It shows the idea with searching and stepping, but it uses the earlier block format, not the one of the Verilog.

Inside a build: `rtl/` Verilog, `build/` top level, pins and build script, `card/` PC program and card test, `tests/` benches, checks and results. Besides the builds: `model/` with its own [`LEDGER.md`](model/LEDGER.md), and [`docs/`](docs/README.md), the index of the ledgers.

Part of [Imago-FPGA-Explorations](../README.md).
