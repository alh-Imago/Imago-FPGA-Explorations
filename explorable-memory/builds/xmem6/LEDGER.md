# Ledger: build xmem6 (the memory in the Kintex wirefab chip)

### xmem6-1 (28 Dec): the memory behind the sinks of the wfsens4 chip, whole chip simulated

Alan (28 Dec): he will run the Vivado build; files and commands to be given.

Made: see [`README.md`](README.md). The wfsens4 files are used from their own folder, unchanged; `wfk7_fused_top_v17.v` and the Vivado script are copies with the memory added. `xmem_live_v5` and `xmem_store_v3` are v4 and v2 with a switch for the block RAM's clock edge: the falling edge is a Tang matter, the Kintex uses the normal one.

Found on the way: the first whole-chip run stored 80 words where 40 were delivered. The front end sends the slot number its table named to sink 127 ahead of each reading, and S-Core answers arrive at 127 too. By the word alone the two cannot be told apart, so the tap now also gives the source cell, and the slot numbers (from cell 9) are left out.

Checks here (`tests/RESULT_sim_2026-12-28.txt`): the whole chip with the real grid and S-Core, driven by the card script itself through a simulated JTAG cable. 120 words with table A, 60 with table B, 60 with the row from the word: every word right at its sink as in wfsens4, and every value, row, link and order right in the memory. The memory unit alone: seven copies broken on purpose, all caught.

Shortened in the simulation: the memory's tick (400 clocks, not 50,000) and the grid's internal serial speed (16 clocks a bit, not 434).

Size of the memory unit by yosys: about 1,500 LUTs, 870 flip-flops, 4 block RAMs. The chip was 53,688 LUTs (17.98 %) without it.

Not known yet: timing in Vivado, and anything on the card. The hold margin of wfsens4 was thin (+0.013 ns), so a run that misses timing and writes no bitstream is possible. The sensor data is the simulated sensorpack workshop. The time is that of the arrival at the memory.

Next: Alan's build and card test.

### xmem6-2 (28 Dec): Vivado build, timing met; not loaded yet

Alan's build: WNS +1.386 ns, WHS +0.049 ns, unrouted nets 0. wfsens4 without the memory had +2.587 and +0.013. The load failed: the README gave the plain `openFPGALoader`, and the system's version does not know the chip (IDCODE 0x23751093; core ledger #1190, #1535). My mistake in the README, corrected: the nix loader 1.1.1 is the one proven on this card. Size and card test to follow.
