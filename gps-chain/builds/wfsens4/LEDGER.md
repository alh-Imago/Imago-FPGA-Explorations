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
