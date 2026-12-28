# Ledger: build xmem3 (the SD card as the disk)

### xmem3-1 (28 Dec): written, simulated and built; not yet on the card

Alan (28 Dec, after xmem2 passed on the card): "now the tang has an sd card for full hdd sim".

Made:
- `rtl/xmem_sdlog_v1.v`: three blocks (3 x 41 words) and a 5-word label fill one 512-byte sector exactly. 192 readings a sector, 21.3 bits a reading. The label has the format number, the run's start time, the sector's own number, the run's first sector, and a sum. Sectors are written raw, one after the other, with the PC away. A failed write or read is tried 3 times, starting the SD card again each time; then logging stops and says so, and blocks stay in the block RAM.
- The SD driver is `sd_spi_v1.v` of the core repository, unchanged, with the pins, pull-ups and clock settings of the October unit (#1036 addendum 8).
- The PC borrows the same sector buffer to read any sector, also while logging.
- `card/xmem_host_v2.py`: card, erase, test, log, stop, runs, at, show. No index is kept anywhere: sectors are in time order, so the end of the log, the runs and any moment are found by halving, and the row links lead back to a sensor's previous row.

Safety: nothing is written before `erase`, which shows what is on the SD card and wants the word ERASE. The guard is in the PC program, not in the chip.

Checks here (`tests/RESULT_sim_2026-12-28.txt`): the PC program against the whole chip and a simulated SD card, 0 wrong: 7 sectors logged with a write refused once and tried again, old sectors read during logging, 6 random moments, 3 runs found again, and a card that keeps refusing. The commands were typed one by one against a running simulated board. Four broken copies were each caught.

A bug found before it reached the card: block numbers have 13 bits and start again after 8,191 blocks (about 25 minutes of the card's own sensors). The first look-back code followed links wrongly after that. Fixed; `tests/test_store_v1.py` fails on the old code and passes on the new: 40 minutes, 844,401 readings, 1,807 moments looked up, all right, 13.4 sector reads on average and 16 at most out of 4,398.

Build here (seed 1): 4,581 LUT4 (22 %), 1,468 flip-flops, 35 of 46 block RAMs (76 %), 95.4 MHz against 27, no hold violations.

Limits: not on a card. Write times of the real SD card are unknown (the test prints the slowest). At `stop`, readings not yet in a full block are not saved, up to 7 a sensor plus a part-filled block, and all that is in memory is lost at a power cut. Time in a run is 32 bits of milliseconds, 49 days. The end of the SD card is not checked; a write past it would fail and stop the logging. Only the card's own made-up sensors are logged by the `log` command.

Next: Alan builds it, erases the SD card if nothing on it matters, and runs the test.
