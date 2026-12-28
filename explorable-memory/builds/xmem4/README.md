# Build xmem4: explorable memory with full-depth block RAM and write timing, Tang Nano 20K

xmem3 with the block RAMs used to their full 512 words (proven by xram1): **5 block RAMs instead of 35, and twice the buffer** (49 blocks, 3,136 readings, instead of 24). It also times every SD write, so that the buffer can be sized from real figures.

```
sh build/build_xmem_v3.sh               # BLOCKS=99 sh build/build_xmem_v3.sh  for a buffer of 99 blocks in 8 block RAMs
sh card/run_xmem_v3.sh                  # loads the card, then runs the test if the SD card is ready (about 3 minutes)
python3 card/xmem_host_v3.py speed 10   # log at full pace for 10 minutes and show how even the SD card is
```

An SD card made ready for xmem3 stays ready, and its runs can still be read; no new `erase`. The other commands (`card`, `log`, `stop`, `runs`, `at`, `show`) are those of xmem3.

Status: [`LEDGER.md`](LEDGER.md).
