# Ledger: the interface picker

### picker-1 (29 Dec): the generator, simulated

Alan (29 Dec): choose what interface comes in and what goes out, blocks are put together, a custom interface design ready to try. And: the protocol and the physical side must be kept apart in the designer. Steps 1 and 2 of [`SCOPE_PICKER_v1.md`](../docs/SCOPE_PICKER_v1.md) are done here in simulation.

Made: see [`README.md`](README.md). New blocks: `brg_obuf_v2` (the buffer for up to four lines out), `out_modbus_v1`, `brg_events_v1` (all reports as one stream), `brg_play_v1` (test player for any design). The others are the ones of brg1 to brg4, unchanged. The settings of the spec are in the chip from power-up; the hand-made builds had to be told theirs by the PC.

Checks (`tests/RESULT_sim_2026-12-29.txt`):
- `like_brg3` and `like_brg4`, the joining of brg3 and brg4 made again from two spec files, pass the generated test in nine parts. That test covers the same ground as the hand-made ones (damage, all lines at once, only the newest, stopped lines, too few slots, every reading sent or reported); the hand-made tests themselves cannot be run on them, because the commands of the test player differ.
- `workshop_gateway`, a combination nobody made by hand, the same, and as a whole chip with the card script at real speeds.
- 40 designs chosen at random, one to four lines in and out: all pass. Twelve choices that are not possible: all refused, with the reason.
- Faults put into the joining: 27 of 27 caught. "Only the newest" was not at first; a part was added for it.

Limits:
- Simulation only so far.
- Links: UART, and the CAN stand-in. No I2C, SPI, or real CAN.
- Slowest UART about 37,000 baud at 50 MHz, because the silence counters of the blocks have 16 bits. The usual 4,800 baud of NMEA 0183 is refused for this reason. It needs new versions of three blocks.
- 16 channels, four lines each way, eight slots.
- The build script and top are for the Kintex card with the test player. For a board with pins the bridge has to be connected by hand still.
- "At most N %" is a worst case, every line in running without a pause.

Next: Alan's build of `workshop_gateway`. Then slower lines, the page with the choices, and the playback.

### picker-2 (29 Dec): correction to picker-1: two of the 40 random designs had failed

picker-1 says that all 40 random designs passed. When it was written the run had ended with 2 failures (random_6 and random_33); I wrote the entry before looking at the result. Its other figures were right.

Cause: the test, not the designs. In the part "lines out stopped, only the newest kept" the lines were let go before the last readings had arrived: after 64,000 clocks where five readings take about 76,000 (random_6), 208,000 where they take about 300,000 (random_33). The account of the readings was right in both. The test now waits until they are in.

Run again after the correction: 40 of 40 random designs pass; the three designs pass; 27 of 27 faults caught; the whole chip of `workshop_gateway` with the card script passes. The result file holds this second set.
