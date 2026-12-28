# Build xmem2: explorable memory on the Tang Nano 20K, read by the PC

The design of xmem1 with a block store the Tang can use, a serial link and a PC program.

## Run it (Linux, Tang on USB, from this folder)

```
sh build/build_xmem_v1.sh         # about 5 minutes; if it does not route:  sh build/build_xmem_v1.sh 2
sh card/run_xmem_v1.sh            # loads the card (SRAM only, never flash) and runs the test, about a minute
```

It should end in `RESULT: PASS`. It uses the last `/dev/ttyUSB*`; give another as `sh card/run_xmem_v1.sh /dev/ttyUSB1`.

Then, with the card still loaded:

```
python3 card/xmem_host_v1.py watch                 # readings from the card's own sensors as blocks arrive
python3 card/xmem_host_v1.py record run1.xmb       # save blocks to disk; Ctrl-C stops
python3 card/xmem_host_v1.py show run1.xmb 0       # list sensor 0 from the file
```

LEDs: 0 heartbeat, 1 blocks waiting, 2 rows lost (expected to light during the last test), 3 overrun (should stay off).

## Files

- `rtl/xmem_live_v2.v` the memory; `rtl/xmem_store_v1.v` the block RAM; the other three are copies from the core repository.
- `build/xmem_top_tang_v1.v` the top level, with the list of serial commands; `build/build_xmem_v1.sh`; `build/pins_xmem_v1.cst` (copy of `pins_wfmult_v1.cst`).
- `card/xmem_host_v1.py` the PC program. `test --sim` runs the same test against the Verilog, with no card.
- `tests/` the simulated serial line, the serial-port test, results.

Status: [`LEDGER.md`](LEDGER.md).
