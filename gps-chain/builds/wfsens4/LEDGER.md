# wfsens4 ledger

### wfsens4-1 (23 Dec): step 1 of the host-loaded id table: table, byte protocol and a chain 3 test build; simulation PASS; NOT built, NOT on the card

Alan (23 Dec 17:02): use the second channel or a new one for the table; it still has to reach the card and be stored there. Read of the host path and the proposal: `../wfsens3/SCOPE_IDTABLE_v1.md`. I chose a third JTAG user register (chain 3, IR 0x22) over the second channel (the grid link): that link's bridge forwards every byte, its commands carry binary data, so a table command would need an escape marker plus a delay buffer with a timeout flush.

Made: `rtl/wf_idtable_v1.v`, `rtl/wf_idtable_link_v1.v`, `build/wfk7_t3_top_v1.v` (BSCANE2 chain 3 + the core's jtag_link_v2 unchanged + the table; leds: heartbeat, link in use, bad byte counted), `build/run_vivado_wfk7_t3_v1.tcl` (same safety rule: .bit only if timing met and nothing unrouted), `card/wft3_test_v1.py`, `tests/tb_idtable_link_v1.v`.

Checks run: `tb_idtable_link_v1.v` (bytes as the link delivers them): reset values (16 id entries 0xC0000000, job words 0), write and read back of all 64 words with random data, both read ports, a stray byte and two bad indices counted (3) and ignored, a good write after them works: 0 errors; with the write path deliberately broken (data bytes mixed up) 96 errors, so the test can fail. The host script's selftest against a Python model of the protocol passes. The top compiles (iverilog with the BSCANE2 stub); no synthesis here.

Not shown: that chain 3 works on the card with the loader and cable in use (chains 1 and 2 are proven, chain 3 is not); size and timing (a small design; not measured). No word is routed by the table yet: the front end and the adapter still use their wfsens3 build-time tables.

Next: Alan builds and loads the small design and runs `wft3_test_v1.py`; if it passes, the front end and adapter read the table (step 2).
