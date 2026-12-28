# Ledger: build xmem4 (full-depth block RAM, SD write timing)

### xmem4-1 (28 Dec): written, simulated and built; not yet on the card

Alan (28 Dec): use the timing figures of the SD build to adjust the buffers, block RAM and LUT RAM. The figures: 32-bit block RAM is right to 512 words (xram1-2); the slowest of 29 SD writes took 4.4 ms (xmem3-3).

Made:
- `rtl/xmem_store_v2.v`: block RAMs of 512 words, any number of them. Block store: 49 blocks in 4 block RAMs (was 24 in 31). Sector buffer: 1 (was 4). `BLOCKS=99` builds a larger one in 8 (not built here).
- `rtl/xmem_sdlog_v2.v`: counts the SD writes, those slower than 2, 5, 10, 20, 50, 100 and 250 ms, and the most blocks ever waiting.
- Mode 3: all 8 of the card's own sensors at every tick, about 7,000 changes a second, 20 times the usual pace. At that pace 49 blocks cover an SD pause of about 0.4 s (worked out).
- `card/xmem_host_v3.py`: a full-pace part in the test, and `speed MINUTES`.

LUT RAM: left as it is. The live rows need 8 columns read at once, which block RAM would not make smaller, and they take 7 % of the LUT RAM.

Build here (seed 1): 4,509 LUT4 (21 %; xmem3 4,581), 1,620 flip-flops, **5 of 46 block RAMs (10 %; xmem3 35)**, 104 MHz against 27, no hold violations.

Checks here (`tests/RESULT_sim_2026-12-28.txt`): the full test against the whole chip and a simulated SD card, 0 wrong. The simulated millisecond is shortened, so at full pace rows are lost there; they are counted exactly and the rest is right. A separate run with a true millisecond loses nothing. Two broken copies caught.

Limits: not on a card. The rest as xmem3-1.

### xmem4-2 (28 Dec): on the card, PASS; SD write times over 10 minutes

Alan's build and run (`tests/RESULT_card_2026-12-28.txt`): the test 0 wrong in every part, including 131,840 readings logged at full pace (6,590 a second) and all read back. So block RAMs of 512 words also work in a real design here, not only in the test of xram1.

`speed 10`: 600 s at full pace, 20,607 sectors (about 3.96 million readings), no row lost. 95.7 % of the writes took less than 2 ms; 54 took more than 5 ms, 9 more than 10 ms, 3 more than 20 ms, none more than 50 ms; the slowest 30.6 ms. Nearly all of the slow ones (48 of 54) came together, between 140 and 160 s. For the first 140 s nothing was slower than 3.9 ms, so a short test would have missed them. At most 3 blocks were ever waiting.

What that means for the buffer (worked out from these figures): at 103 blocks a second the slowest write lets about 3 blocks collect, so 12 blocks, which fit one block RAM, would have been enough in this run. An SD card may take up to 250 ms by its standard, which is about 26 blocks at this pace. 49 blocks in 4 block RAMs cover that nearly twice over. Left at 49.

Scope: one SD card, 10 minutes, made-up sensors.
