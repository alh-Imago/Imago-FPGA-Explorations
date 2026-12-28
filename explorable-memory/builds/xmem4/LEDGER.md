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
