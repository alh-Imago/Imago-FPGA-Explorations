# Ledger: build xmem2 (Tang Nano 20K, PC link)

### xmem2-1 (28 Dec): written, simulated with the PC program, built; not yet on the card

Alan (28 Dec): save the design here, then do the JTAG side, to run when he is back.

**The link is the serial port on the Tang's USB cable, not JTAG.** Every Tang build in the core repository that talks to the PC does so over the UART (pins 69 and 70, 115200 baud); JTAG on that cable only loads the bitstream there, and the JTAG data link in the core repository is the Kintex one (BSCANE2). The block read-out is separate from the link, so a Kintex JTAG version would change the top level only.

Made:
- `rtl/xmem_live_v2.v`: xmem1 with a one-address block store (the shape proven on the Tang, core #1937 and #1992; 31 of the 46 block RAMs) and a read-out that keeps a block until the PC confirms it by number. A read that breaks off loses nothing, and a repeated confirmation frees nothing twice.
- `build/xmem_top_tang_v1.v`: serial commands (listed at the top of the file), 1 ms time or time stepped by the PC, and eight made-up sensors on the card so that it runs with the PC away.
- `card/xmem_host_v1.py`: test, watch, record, show.

Checks here (`tests/RESULT_sim_2026-12-28.txt`): the PC program ran against the whole chip in simulation, over the simulated serial line: 0 wrong in all five parts, including a full buffer (24 blocks kept, 104 rows dropped and counted exactly) and the PC away for 8 s. The real serial-port code was run through a pseudo serial port: 1,984 readings recorded, all right. Five broken copies of the memory were each caught.

Build here (yosys 0.33, nextpnr 0.11.1, Apycula 0.32, seed 1, the versions noted for the OptiPlex): 2,545 LUT4 (12 %), 800 flip-flops, 49 small LUT RAMs, 31 block RAMs (67 %), 81.3 MHz against 27, no hold violations, bitstream packed.

A fault found by the build: the first version stopped on 120 hold violations at the block RAM address pins, the same thing as core #2076. `rtl/xmem_store_v1.v` now hands the RAM its address and data on the falling clock edge. That is new on this card, so if the card test shows wrong words, look there first.

Limits: not on a card. The simulated runs use a shortened millisecond, a faster serial line and only the first 2,000 of the 13,588 replay readings; the card test uses all of them. The serial line carries 11,520 bytes a second, about 67 blocks or 4,300 readings a second at best, less the time the PC takes to answer (not measured). The card's own sensors fill about 5 or 6 blocks a second, so the 24 blocks cover a PC pause of about 4 s. No searching on the card yet.

Next: Alan builds and runs `card/run_xmem_v1.sh`.

### xmem2-2 (28 Dec): on the card, PASS

Alan built xmem2 on the OptiPlex, loaded it to SRAM and ran the card test (`tests/RESULT_card_2026-12-28.txt`): 0 wrong in all five parts. The full replay of the simulator readings (13,568 readings in 212 blocks) took 11.8 s over the serial line. Full buffer: 24 blocks kept, 104 rows dropped and counted. PC away for 2 s: nothing lost. PC away for 8 s: 163 rows lost, counted exactly, everything after them right.

This also proves on this card the point left open in xmem2-1: a block RAM fed with its address and data on the falling clock edge (`rtl/xmem_store_v1.v`) reads and writes correctly.

A first try to load failed; Alan put it down to a power-only USB cable and changed it. Not a fault of the design.
