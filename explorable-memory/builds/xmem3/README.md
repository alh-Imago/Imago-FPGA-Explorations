# Build xmem3: explorable memory with the SD card as its disk, Tang Nano 20K

xmem2 plus one more layer: rows in LUT RAM, blocks in block RAM, and now sectors on the microSD card in the Tang's slot. Logging goes on with the PC away, and past readings are looked up straight from the card.

## Run it (Linux, Tang on USB, SD card in, from this folder)

```
sh build/build_xmem_v2.sh               # about 5 minutes; if it does not route:  sh build/build_xmem_v2.sh 2
sh card/run_xmem_v2.sh                  # loads the card (SRAM only) and looks at the SD card
python3 card/xmem_host_v2.py erase      # once per SD card. ITS CONTENTS ARE LOST; it asks first
python3 card/xmem_host_v2.py test       # about 2 minutes, should end in RESULT: PASS
```

Use an SD card with nothing on it that matters: logging writes raw sectors from 32 MB in, with no file system. Nothing is written before `erase`.

## Use it

```
python3 card/xmem_host_v2.py log        # start logging and leave; the PC can be unplugged if the Tang keeps its power
python3 card/xmem_host_v2.py stop
python3 card/xmem_host_v2.py runs
python3 card/xmem_host_v2.py at 1 12.5  # what every sensor read 12.5 s into run 1
python3 card/xmem_host_v2.py show 1 0   # run 1, sensor 0
```

LEDs: 0 heartbeat, 1 logging, 2 rows lost, 3 SD card not ready (or an overrun).

## Files

- `rtl/xmem_sdlog_v1.v` the SD layer, with the sector layout at the top; `rtl/sd_spi_v1.v` the SD driver, a copy from the core repository (proven on this board, core #1036 addendum 8); the rest are copies from xmem2.
- `build/xmem_top_tang_v2.v` the top level, with the serial commands; `build/pins_xmem_v2.cst`; `build/build_xmem_v2.sh`.
- `card/xmem_host_v2.py` the PC program.
- `tests/` the simulated board and SD card, a 40-minute look-up test, a test of the commands, results.

Status: [`LEDGER.md`](LEDGER.md).
