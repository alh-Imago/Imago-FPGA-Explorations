# Ledger: build xmem1 (live rows, row freezing, block store)

### xmem1-1 (28 Dec): written and simulated, not on a card

Alan (28 Dec): a memory table addressed by sensor and position; time as differences from the last record; only full rows passed to the next layer, so a fast sensor can have several rows in one block, each row timed as the difference from the row before it.

Choices made to make that work:
- Each row is timed by when it **finished**, not when it started. A slow row can start long before the row ahead of it, so start times could go backwards; finish times cannot.
- A sensor silent for 255 ticks has its value stored again. A gap then always fits 8 bits, every row fills within 8 x 255 = 2,040 ticks, and the row difference always fits 11 bits.
- The shared time log of the simulator page is not used here: each cell carries its own gap, so the log would hold the same times twice.
- When all 24 blocks are waiting, new rows are dropped and counted; rows already held are kept. A drop can only happen at the start of a block, which carries a full time, so later times stay right.

Checks (iverilog, `tests/RESULT_sim_2026-12-28.txt`): six runs, every stored time, value and link equal to the events that went in, decoded by a separate Python program. Simulator sensors: 13,568 readings in 212 blocks, 37 repeats. Biggest row difference seen 2,040, the limit worked out. Two runs with the drain stalled: 112 and 260 rows dropped, counted exactly, everything after them right.

Limits: simulation only; nothing on a card. No searching or stepping in hardware. Up to 7 readings per sensor sit in the live rows and are lost if power fails.

**Block RAM shape, a reason not to build this for the Tang:** the block store has separate read and write addresses, which yosys maps to the DPX9B shape. The core repository's board tests (#1937, #1992) show only the 32-bit, 32-word, one-address shape reading correctly on the Tang Nano 20K with this toolchain. xmem2 uses that shape.
