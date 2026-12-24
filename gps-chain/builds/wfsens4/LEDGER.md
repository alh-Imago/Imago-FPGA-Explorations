# wfsens4 ledger

### wfsens4-1 (23 Dec): step 1 of the host-loaded id table: table, byte protocol and a chain 3 test build; simulation PASS; NOT built, NOT on the card

Alan (23 Dec 17:02): use the second channel or a new one for the table; it still has to reach the card and be stored there. Read of the host path and the proposal: `../wfsens3/SCOPE_IDTABLE_v1.md`. I chose a third JTAG user register (chain 3, IR 0x22) over the second channel (the grid link): that link's bridge forwards every byte, its commands carry binary data, so a table command would need an escape marker plus a delay buffer with a timeout flush.

Made: `rtl/wf_idtable_v1.v`, `rtl/wf_idtable_link_v1.v`, `build/wfk7_t3_top_v1.v` (BSCANE2 chain 3 + the core's jtag_link_v2 unchanged + the table; leds: heartbeat, link in use, bad byte counted), `build/run_vivado_wfk7_t3_v1.tcl` (same safety rule: .bit only if timing met and nothing unrouted), `card/wft3_test_v1.py`, `tests/tb_idtable_link_v1.v`.

Checks run: `tb_idtable_link_v1.v` (bytes as the link delivers them): reset values (16 id entries 0xC0000000, job words 0), write and read back of all 64 words with random data, both read ports, a stray byte and two bad indices counted (3) and ignored, a good write after them works: 0 errors; with the write path deliberately broken (data bytes mixed up) 96 errors, so the test can fail. The host script's selftest against a Python model of the protocol passes. The top compiles (iverilog with the BSCANE2 stub); no synthesis here.

Not shown: that chain 3 works on the card with the loader and cable in use (chains 1 and 2 are proven, chain 3 is not); size and timing (a small design; not measured). No word is routed by the table yet: the front end and the adapter still use their wfsens3 build-time tables.

Next: Alan builds and loads the small design and runs `wft3_test_v1.py`; if it passes, the front end and adapter read the table (step 2).

### wfsens4-2 (23 Dec): step 1 built (small test design) and run on the card: PASS

Alan ran the Vivado script (17:10): LUT as logic 1,477 (0.49 %), slice registers 3,403 (0.57 %), WNS +10.581 ns, WHS +0.057 ns, 0 failing endpoints of 10,325, unrouted nets 0; bitstream written by the script's rule, loaded to SRAM only.

First card runs failed twice, both on the host script, not the card: (1) `JtagSerial.read` takes one argument and I passed two (fixed); (2) the reply to a read came one read late. The new `--raw` mode (log of every scan) showed that the card's outbox already held a reply for table word 1 before any command of that run, left by the first run that stopped early without collecting it; every later reply then came one behind (the values and index bytes were correct). The script now drains leftover replies at the start and skips a reply whose index is not the one it asked for. The table and its protocol were not changed.

Result (`tests/RESULT_card_2026-12-23.txt`): after loading, the 16 id entries read 0xC0000000 (drop) and the 48 job words 0; 64 random words written and read back, 0 differences (0.10 s); the wfsens3 table (ids 0 to 3 = S-Core jobs 0 to 3, the job addresses of wfsens3) written and read back, 0 differences; two bad bytes and a bad index sent, then word 0 read: the card still answers and the value is intact. **ID TABLE LINK TEST PASS.**

What it shows: JTAG user register 3 carries the byte link on this card (chains 1 and 2 were the proven ones), the table keeps and returns what the host writes, and an unloaded table holds "drop". What it does not: any word routed by the table (the front end and the adapter in wfsens3 still use their build-time tables), the table inside the full design (size and timing of the whole chip with a third link are not known), the bad-byte counter (not read back by this script), repeated loads or long runs. One run on one card.

Next (step 2): front end v4 and adapter v5 read the table; the question to settle first is what the front end does for a "drop" word (the grid waits for an answer, so a word that gets none could hang the loop).

### wfsens4-3 (23 Dec): step 2 written and simulated: the front end and the adapter read the host-loaded table (not yet built in Vivado, not on the card)

What was made (all in `gps-chain/builds/wfsens4/`): `rtl/wf_idtable_v2.v` (table v1 plus a second read port for the adapter), `rtl/wf_id_front_v4.v` (the key of a word comes from the table entry of its id), `rtl/wf_sc_adapter_v5.v` (the job of a word and its three addresses come from the table), `build/sc_top_k7_fused_v6.v`, `build/wfk7_fused_top_v16.v` (table link on JTAG user register 3 next to the two proven links), `build/run_vivado_wfk7_fused_v16.tcl` (same safety rule: the .bit is written only if WNS >= 0, WHS >= 0 and no unrouted nets), `card/wffsens_card_v4.py`. The grid is the wfsens3 grid, unchanged (`build/GRID_COMMAND.txt`).

Entry layout (32 bits): [31:30] kind (0 sink group, 1 S-Core job, 2 function node = reserved, treated like 3, 3 catch-all), [29:26] job, [25:24] mb (2**mb sinks used in turn), [23:21] protocol code, [20:16] key slot, [15] protocol check on, [14:0] reserved.

Drop decision: the grid waits for a result for every word and raises its error flag on a time-out, so a word may not simply vanish. A "drop" word therefore goes to a catch-all sink (the key slot named in its entry, whose sink the host sets up) and is counted in `n_drop`. A protocol mismatch is only counted (`n_prot`); the word is still routed as its entry says.

Checks run here (iverilog, real S-Core where stated):
- Front end: `tests/tb_front_v4_v1.v`, v4 with the wfsens3 table equals wf_id_front_v3 at every clock over 400 random words (118,838 clocks), 0 differences; with a second table (mb 2) equals wf_id_front_v2 MB 2 over 400 words, 0 differences; catch-all key, `n_drop` and `n_prot` counts correct, 0 errors. Mutation (member shift changed): 1,074 and 10,768 differences, so the test sees a fault.
- Adapter: `tests/tb_adapter_v5_v1.v`, v5 with the table loaded equals adapter v4 (compared on the addresses while they are used) over 24 words, 0 differences; a second table (id i to job 3 - i) gives the right window and script for all 24 words, 0 errors. Mutation (job bits read from the wrong place): 5,227 differences and 82 errors.
- Whole chip, real S-Core, grid 16 x 8, the table written through the real byte parser (`tests/wfsens4_sim_v1.py`, results in `tests/RESULT_sim_2026-12-23.txt`): table A (wfsens3 behaviour), 5 words, all answers and sinks correct, job words 10,686 to 11,829 clocks and plain 1,864 clocks, the same numbers as wfsens3 in simulation; table B (a different table, same chip, no rebuild: id 4 is job 0 peak hold, id 0 a plain sink group on slot 1, id 5 a catch-all on slot 9), 6 words, all correct, `n_drop` 1, `n_prot` 0, 0 bad bytes. Only 5 and 6 words: a whole-chip simulation runs about 78 clocks per second.
- Card script `--selftest` (model of the routing, both tables, 120 words): PASS. This checks the script, not the card.

Known limits, stated plainly:
- A card with an unloaded table has every id entry at 0xC0000000 = catch-all, key slot 0. Slot 0 is the route to the S-Core input, so words sent before the table is loaded go there (and would run job 0 with zero addresses). The host must load the table first; `wffsens_card_v4.py` does, and reads all 64 words back before any word is sent. A safer power-up value is a later change.
- Not yet known: the size and timing of the whole chip with the third link and the table (the Vivado build has not been run); the card behaviour of the table in the full chip.
- The function-node kind is reserved only. One job at a time in the serial loop, as before. The protocol code is a label that is counted; nothing is parsed by it yet.

Next: Alan builds `wfk7_fused_top_v16` (grid = the wfsens3 grid), loads it only if timing is met, and runs `wffsens_card_v4.py --table A` and `--table B`.

### wfsens4-4 (24 Dec): step 2 built and on the card: PASS with two different tables, no rebuild between them

Alan ran the Vivado script (grid = the wfsens3 grid): LUT as logic 53,688 (17.98 %), slice registers 31,040, WNS +2.587 ns, WHS +0.013 ns, 83,311 endpoints, unrouted nets 0; bitstream written by the script's rule, loaded to SRAM only. That is 2,378 LUT more than wfsens3 (51,310); not split between the table, the third link and the new front end and adapter. The hold margin is thin (+0.013 against +0.055 in wfsens3); it is met.

Card (`tests/RESULT_card_2026-12-24.txt`): table A (the wfsens3 table) loaded over chain 3 and read back with 0 differences: 120 of 120 correct, 86 job words, job clocks 10,690 to 11,822. Table B (id 4 job 0 peak hold, id 0 a plain sink group on slot 1 (cells 51 and 67), id 5 catch-all on slot 9 (cell 82), the other ids as before): first run straight after table A reported 8 failures, all of them the first-arrival flag only (value and sink were right); my reading, that the grid's learned routes from the table A run were still in place, was tested by reloading the bitstream and running table B first: 120 of 120 correct (51 job words), first arrivals 11 = key slots used 11, job clocks 10,686 to 11,827. So the failure was the test script's assumption (its reset clears the S-Core job state, not the grid's routes), not the routing. The script is not changed; for a table change on a loaded card, reload first, or accept that the first-arrival flag only counts new routes.

What this shows: the host sets which ids are S-Core jobs, which are plain sink groups and which are the catch-all, over JTAG user register 3 and without a rebuild, on the card, for two tables on one bitstream (A and B were tested on different loads of the same bitstream, not switched on one load with routes cleared). What it does not: the drop counter and the protocol counter read-back (not exposed to the host), the protocol check on the card, mb 2, more than one job in flight, real sensors; the unloaded-table power-up value (slot 0) is unchanged and still the host's duty.
