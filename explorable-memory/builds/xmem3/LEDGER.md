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

### xmem3-2 (28 Dec): first run on the card: memory right, a fault in the PC program; fixed

Alan's build gave the same figures as here (4,581 LUT4, 35 block RAMs, 95.38 MHz). On the card (20:00): the 13,568 replayed readings and the full-buffer test 0 wrong. Then `card`, `erase` and `test` all stopped with a Python error (`'tuple' object has no attribute 'to_bytes'`) before anything was read from or written to the SD card. The SD card itself had answered as ready.

Cause, mine: `card/xmem_host_v2.py` used the name BASE twice, for the first disk sector and further down for the made-up sensors' values. The simulated runs did not show it because the program used a different first sector there (SIM_BASE), so the wrong value was never reached.

Fixed in place (the file had not passed on the card): the first sector is now DISK_BASE and is the same in simulation and on the card; the simulated SD card wraps sector numbers instead. Checked: the old program now fails in simulation with the same error; the new one passes the full test, the commands and the 40-minute look-up. New `tests/test_files_on_card_v1.py`: an SD card with a partition table on it is shown as such, and nothing is written without ERASE. The bitstream is unchanged, no new build needed.

### xmem3-3 (28 Dec): on the card with the SD card, PASS

Alan's run (20:09, `tests/RESULT_card_2026-12-28.txt`), a 63.9 GB SD card made ready with `erase`: 0 wrong in every part. 15.8 s logged with nobody reading the blocks, about four times what the 24 blocks alone can hold: 5,504 readings in 29 sectors, no row lost, sectors read back during the logging, no write tried again. 40 random moments looked up on the SD card, all 8 sensors right each time, 6.9 sector reads on average and 9 at most. Three runs found again from the SD card alone.

Timing: the slowest of the 29 writes took 4.4 ms, transfer included. If every write were that slow the card would take about 227 sectors or 43,600 readings a second, against about 350 a second from the made-up sensors. That is worked out, not measured, and 29 writes are few: SD cards can pause much longer now and then, so a long run is needed before the buffer is cut to fit.
