# Imago FPGA Explorations

Speculative applications of the Imago systems on FPGA hardware, kept apart from the core architecture.

The core work (UniCell, the S-Core, the wirefab and their numbered ledger) lives in
[alh-Imago/Imago-Unicell](https://github.com/alh-Imago/Imago-Unicell), branch `S-Core_go`.
That repository stays the source of truth for the ledger, the shared tools (assemblers, simulators, card host code)
and the Vivado and card routines. This repository holds the applications built on top of it.

## Latest experiments

28 December 2026 to 1 January 2027, newest first. All were run on real hardware unless it says otherwise.

| what | in short | state |
|---|---|---|
| [**From a form to your own page**](front/README.md) | choose the card and the lines on a page; it builds, loads and tests, and gives every value by name to an HTML page of your own | **board PASS** (ESP32 plays the devices) |
| [**Two lines at once**](bridges/builds/rw4/README.md) | the Tang Nano 20K asks Modbus units and listens to a GPS at the same time; one stream of readings | **board PASS** (ESP32 plays both) |
| [**A real GPS receiver**](bridges/builds/rw3/README.md) | the Tang Nano 20K reads an ordinary GPS module; an ESP32 can play it | PASS with the ESP32 as GPS; real module pending |
| [**The Tang asks, over RS-485**](bridges/builds/rw2/README.md) | the Tang Nano 20K asks four Modbus units on a two-wire line; an ESP32 plays them | PASS without the modules; RS-485 pair pending |
| [**First real wires**](bridges/builds/rw1/README.md) | an ESP32 sends Modbus on a wire, the Tang Nano 20K sends the readings back as text on another | **board PASS** |
| [**One reading to several places**](wirefab-stack/builds/wfstk4/README.md) | a splitter at the entrance of the wirefabs, with a table that can be changed while the chip runs | passed on the Kintex card |
| [**S-Core and explorable memory in joined wirefabs**](wirefab-stack/builds/wfstk3/README.md) | readings take a detour through the S-Core and go on to their line; a memory hears everything that passes | passed on the Kintex card |
| [**Live page and one-command build**](wirefab-stack/builds/wfstk2/README.md#one-command-and-the-live-page) | from description to running design; loads only if timing is met; a picture shows messages crossing the wirefabs | simulated, card pending |
| [**Protocols through joined wirefabs**](wirefab-stack/builds/wfstk2/README.md) | Modbus, GPS-style text and CAN frames in, through two wirefabs, and out in other protocols | passed on the Kintex card |
| [**Joined wirefabs**](wirefab-stack/builds/wfstk1/README.md) | one wirefab with others behind it, 256 names, and words that enter by themselves instead of as an uploaded list | passed on the Kintex card with two wirefabs; five (76 outs) simulated |
| [**Live view**](bridges/picker/README.md#live-view-send-and-receive) | a page that sends messages into a running design and shows what comes out, byte by byte; a scale and unit for each channel; and the history of all of it, searchable | simulated, card pending |
| [**Library of protocols**](bridges/picker/README.md#your-own-protocol) | choose a known protocol, or describe your own by answering standard questions; each part keeps notes of what it has passed and failed | passed on the Kintex card |
| [**Interface picker**](bridges/picker/README.md) | a small file with choices (protocol and wire kept apart) becomes a bridge made of proven blocks, with its own test | a generated design passed on the Kintex card |
| [**Several ins, one out**](bridges/builds/brg4/README.md) | Modbus, CAN frames and NMEA text at the same time, merged into one buffered serial line | passed on the Kintex card |
| [**One in, several outs**](bridges/builds/brg3/README.md) | a Modbus reading to up to four CAN units on two buses, kept once in a buffer until all have it | passed on the Kintex card |
| [**First bridges**](bridges/README.md) | Modbus to Modbus, and Modbus to NMEA text, through the 32-bit word of the wirefab | passed on the Kintex card |
| [**Explorable memory in the wirefab chip**](explorable-memory/builds/xmem6/README.md) | wirefab, S-Core and a memory searched by sensor, value or time, in one chip | passed on the Kintex card |
| [**Explorable memory with an SD card**](explorable-memory/builds/xmem4/README.md) | 6,590 readings a second logged for ten minutes, none lost | passed on the Tang Nano 20K |

**From a description to a board:** [`front/`](front/README.md) is a page on your own PC: choose the card, say what is on its one or two lines (Modbus, GPS), and it writes the folder from Verilog to wiring, builds, loads and tests. `python3 front/page_v1.py`. **Run from end to end on the Tang, 1 January:** built, loaded and tested from the page, with live values on a page of its own. Page 2, `python3 front/use_v1.py`, says what the values mean, keeps the log and gives them by name to HTML pages of your own; page 3 lists those pages and checks each against its design and the card. Blocks can be put inside the card (units, joins; run on the board), and values can leave it as NMEA text on a wire of their own (run on the board), or turn a servo (**a real one follows a joystick through the Tang**, 2 January). Which interfaces come next, each with its test: [`SCOPE_INTERFACES_v1.md`](bridges/docs/SCOPE_INTERFACES_v1.md).

**What is where on a board?** [`man/`](man/README.md) holds the boards, modules and wirings: `python3 man/man_v1.py wires rw4` says how to wire a build and what to look out for. Another card? `python3 man/add_v1.py` puts it in. `python3 man/kit_v1.py CARD` writes the whole card on one page, with a first project that builds for it; 275 more cards, gathered from open collections, are in [`man/cards/`](man/cards/README.md).

**Does it fit?** `python3 man/costs_v1.py` has the size of every building block on the Tang and the Kintex; `python3 man/costs_v1.py fit tang modbus_in gps_in 2xuart_rx monitor_rw4` adds up a list.

**Which board is on which port?** `python3 tools/ports_v1.py` names everything plugged in; `watch` behind it says what comes and goes.

In the tests on the Kintex card the PC plays the outside lines over JTAG. Real wires so far: between the Tang and an ESP32 (rw1 to rw4). The bridges are joined to the wirefab, also on the card: [the plan](bridges/docs/PLAN_JOIN_v1.md).

## Layout

One folder per design. Inside each design: `builds/` (one folder per build, holding the exact files that build used: `rtl/` Verilog, `jobs/` S-Core programs, `build/` top level and Vivado script, `card/` card tests, `tests/`), `model/` and `docs/`.
The root stays this README, the two licence files, `.gitmodules` and `external/`.

Licences: MIT for code (`LICENSE`), CERN-OHL-P for hardware files (`LICENSE-HARDWARE`), the same as the core repository, so it stays open.

## Status

Dates are 2026. "Started" is the first ledger entry of that item, "Updated" the last. Stage: **Python** = model only; **bench** = Verilog bench or reference interpreter; **sim** = whole chip in simulation; **built** = Vivado build with timing met; **card** = run on the Kintex-7 card.

| design / build | started | updated | stage | versions | result |
|---|---|---|---|---|---|
| [`gps-chain/model`](gps-chain/model/LEDGER.md) | 22 Dec | 22 Dec | Python | models v1 to v9 | real bicycle data: output rms 1 to 3 m with up to 20 % bad fixes; time-gap weakness found and fixed in v9 |
| [`gps-chain/builds/stage1_bench_only`](gps-chain/builds/stage1_bench_only/LEDGER.md) | 22 Dec | 22 Dec | bench | front end v1, job v1 | 300 and 1,500 fixes equal to the model; 1,800 jobs equal on the interpreter |
| [`gps-chain/builds/wfgps`](gps-chain/builds/wfgps/LEDGER.md) | 22 Dec | 22 Dec | **card** | front end v2, job v2, top v10, card test v20 | 16.30 % of the card, timing met; 120 of 120 answers equal to the model |
| [`gps-chain/builds/wfgps3`](gps-chain/builds/wfgps3/LEDGER.md) | 22 Dec | 22 Dec | **card** | front end v3 (time codes), job v3, top v11, card test v21 | 16.31 % of the card, timing met; 120 of 120 answers equal to the model; 4.0 m rms away from gaps |
| [`gps-chain/builds/wfgps6`](gps-chain/builds/wfgps6/LEDGER.md) | 22 Dec | 23 Dec | on the card (Kintex), PASS 120/120 | front end v3 (keyed by the real class) in the simulation of step 6; front end v4 (rotating groups), job v3, top v12, card test v22 for the card | built 23 Dec: 48,586 LUT (16.27 %), WNS +2.296, WHS +0.016, timing met; card test 120 of 120 fixes at the right sink and S-Core answers equal to the model, suspect and garbage groups used in turn; routing test, not a cleaning test |
| [`gps-chain/builds/wfsens1`](gps-chain/builds/wfsens1/LEDGER.md) | 23 Dec | 23 Dec | on the card (Kintex), PASS 120/120 | id-keyed front end wf_id_front_v1, top v13, card test v1, sensorpack words | built 23 Dec: 48,927 LUT (16.39 %), WNS +1.988, WHS +0.046, timing met; card test 120 of 120 sensorpack words at the sink of their channel id (all 16 ids), none via the S-Core; one sink per id |
| [`gps-chain/builds/wfsens2`](gps-chain/builds/wfsens2/LEDGER.md) | 23 Dec | 23 Dec | on the card (Kintex), PASS 120/120 | 32 stored routes (gen_grid_v54 --rsel 5), front end wf_id_front_v2: two sinks per id (or 4 sinks for 8 ids), card test v2 | built 23 Dec: 50,527 LUT (16.92 %), WNS +2.583, WHS +0.032, timing met; card test 120 of 120 words at the sink their id and member name, all 32 sinks, busy ids split evenly (round robin); MB 2 simulated only |
| [`gps-chain/builds/wfsens3`](gps-chain/builds/wfsens3/LEDGER.md) | 23 Dec | 23 Dec | on the card (Kintex), PASS 120/120 | a job per id: adapter wf_sc_adapter_v4 (id to job table), front end wf_id_front_v3, peak-hold and low-pass sensor jobs | simulation PASS (9 words, 4 jobs, state carried, answers equal the Python model); built 23 Dec: 51,310 LUT (17.18 %), WNS +2.440, WHS +0.055, timing met; card test 120 of 120 (86 job words equal to the model, 34 plain words at their sinks), job words 10,685 to 11,822 clocks |
| [`gps-chain/builds/wfsens4`](gps-chain/builds/wfsens4/LEDGER.md) | 23 Dec | 24 Dec | on the card (Kintex), PASS | host-loaded id table over JTAG user register 3: the front end and S-Core adapter route by it; two tables on one bitstream tested | step 2: 53,688 LUT (17.98 %), WNS +2.587, WHS +0.013; table A 120/120, table B (fresh load) 120/120; table written and read back 0 differences |
| [`gps-chain/builds/wfsens5`](gps-chain/builds/wfsens5/LEDGER.md) | 24 Dec | 24 Dec | on the card (Kintex), PASS | UART side, step 1: Modbus RTU parser (one protocol per port) with a card test over JTAG user register 4, no wiring | 987 LUT, WNS +12.494, WHS +0.059; card 0 wrong on good, bad, edge and 100 sensorpack frames; not a UART yet (no pin); ESP32 serial bridge written, simulated, not yet run |
| [`sensorpack`](sensorpack/LEDGER.md) | 23 Dec | 23 Dec | python (tests PASS); its words ran on the card in wfsens1 | sensorpack v1: CAN, Modbus RTU, NMEA; motor, temperature, pressure, switch, GPS, replay; mixer, recorder, feedback hook | 17 tests PASS; every single-bit wire error rejected (over 10,000 flips); a 60 s scenario gives 691 words; needs an id-keyed front end before the card can route them |
| [`gps-chain/builds/wfgrp7`](gps-chain/builds/wfgrp7/LEDGER.md) | 22 Dec | 22 Dec | sim | no new hardware (grid of the Hex-N detector sim) | step 7, same ID on two sinks: all words reach one sink (the lower-numbered cell in all 6 different pairs tried) and the route memory keeps it, so the group does not spread the load; scope written; a group of 4 sinks per class by rotating the member in the key works in simulation with no grid change (16 of 16 words at the right member); not on the card |
| [`explorable-memory/model`](explorable-memory/model/LEDGER.md) | 28 Dec | 28 Dec | simulator page | page v1 | a memory searched by sensor, value or time instead of by address; earlier block format than the Verilog |
| [`explorable-memory/builds/xmem1`](explorable-memory/builds/xmem1/LEDGER.md) | 28 Dec | 28 Dec | sim | memory v1 | live sensor rows, full rows frozen into blocks of 64 readings; 20.5 bits per reading against 43 for a plain list; 6 of 6 tests; not for the Tang (block RAM shape) |
| [`explorable-memory/builds/xmem2`](explorable-memory/builds/xmem2/LEDGER.md) | 28 Dec | 28 Dec | on the card (Tang Nano 20K), PASS | memory v2, top v1, PC program v1 | serial link to the PC; card test 0 wrong (13,568 readings replayed, full buffer, PC away for 8 s); 2,545 LUT4 (12 %), 31 of 46 block RAMs, 81.3 MHz against 27, no hold violations |
| [`explorable-memory/builds/xmem3`](explorable-memory/builds/xmem3/LEDGER.md) | 28 Dec | 28 Dec | on the card (Tang Nano 20K) with a 64 GB SD card, PASS | SD layer v1, top v2, PC program v2, SD driver from the core repository | logs to the microSD card with the PC away and looks up any past moment from it; card test 0 wrong: 15.8 s logged with no row lost, 40 moments looked up, slowest write 4.4 ms; 4,581 LUT4 (22 %), 35 of 46 block RAMs, 95.4 MHz against 27 |
| [`explorable-memory/builds/xram1`](explorable-memory/builds/xram1/LEDGER.md) | 28 Dec | 28 Dec | on the card (Tang Nano 20K), PASS | test v1 | 32-bit block RAM reads right at 64, 128, 256 and 512 words deep, 8 to 10 million reads each, 0 wrong (only 32 words was proven before) |
| [`explorable-memory/builds/xmem4`](explorable-memory/builds/xmem4/LEDGER.md) | 28 Dec | 28 Dec | on the card (Tang Nano 20K), PASS | store v2, SD layer v2, top v3, PC program v3 | xmem3 with full-depth block RAM: 5 of 46 block RAMs instead of 35 and twice the buffer; 4,509 LUT4 (21 %), 104 MHz against 27; 10 minutes at 6,590 readings a second to the SD card with nothing lost, slowest of 20,607 writes 30.6 ms |
| [`explorable-memory/builds/xmem5`](explorable-memory/builds/xmem5/LEDGER.md) | 28 Dec | 28 Dec | sim (with real wirefab sinks, no grid) | sink adapter v1, memory v4 | the memory behind the wirefab: 16 channels, 24-bit values, a double buffer per 1-bit sink, row chosen by the sink's ID; sensorpack words 0 wrong; 36.3 bits a reading against 60; about 2,200 LUTs on the Kintex (estimate) |
| [`explorable-memory/builds/xmem6`](explorable-memory/builds/xmem6/LEDGER.md) | 28 Dec | 28 Dec | on the card (Kintex), PASS | wfsens4 chip + memory unit v1, memory v5 | the memory listening at the sinks of the Kintex wirefab chip, blocks read over a fourth JTAG register; WNS +1.386, WHS +0.049; card test 120 of 120 words right at the sinks and in the memory, grid no slower; whole chip 55,940 LUT (18.73 %), 2,252 more than wfsens4 |
| [`wirefab-stack/builds/wfstk1`](wirefab-stack/builds/wfstk1/LEDGER.md) | 29 Dec | 29 Dec | `wfstk1` on the card (Kintex), PASS; `wfstk4` sim | live way in v1, joint v1, front end v5 on the grid of wfsens4 | 5 wirefabs, 76 outs, 256 names 0 wrong; 1,866 to 1,885 clocks a word, as before |
| [`wirefab-stack/builds/wfstk2`](wirefab-stack/builds/wfstk2/LEDGER.md) | 29 Dec | 30 Dec | on the card (Kintex), PASS | wfstk1 with the lines of the picker (generator v3), merge v2 | three lines in, three out, two wirefabs: 13 parts 0 wrong, WNS +4.591, WHS +0.024 |
| [`wirefab-stack/builds/wfstk3`](wirefab-stack/builds/wfstk3/LEDGER.md) | 30 Dec | 30 Dec | on the card (Kintex), PASS | wfstk2 with an S-Core and an explorable memory | 16 parts 0 wrong, a rush of 120 words among them, WNS +2.908, WHS +0.051; two places at the entrance kept for answers |
| [`wirefab-stack/builds/wfstk4`](wirefab-stack/builds/wfstk4/LEDGER.md) | 30 Dec | 30 Dec | on the card (Kintex), PASS | wfstk3 with a splitter and a queue of their own for answers | 17 parts 0 wrong; 73,374 LUTs (24.57 %) |
| [`bridges/builds/rw4`](bridges/builds/rw4/LEDGER.md) | 31 Dec | 31 Dec | **board PASS** (Tang Nano 20K, ESP32 plays both) | Modbus and GPS at once, one stream | 20 % of the Tang; 463 readings in 30 s, 0 wrong |
| [`bridges/builds/rw3`](bridges/builds/rw3/LEDGER.md) | 31 Dec | 31 Dec | PASS with the ESP32 as GPS; real module pending (Tang Nano 20K, NEO-6M) | reads a GPS receiver | 16 % of the Tang; 57,793 recorded sentences read right in simulation |
| [`bridges/builds/rw2`](bridges/builds/rw2/LEDGER.md) | 31 Dec | 31 Dec | PASS on the boards without modules; RS-485 pair pending (Tang Nano 20K, ESP32, two SP3485) | Modbus master on RS-485 | 10 % of the Tang; 300 requests, 0 wrong; with a noisy idle line in simulation only |
| [`bridges/builds/rw1`](bridges/builds/rw1/LEDGER.md) | 31 Dec | 31 Dec | **board PASS** (Tang Nano 20K, ESP32) | Modbus in, text out, on real wires | 11 % of the Tang; 301 frames, 271 good, 30 damaged refused, 0 wrong; 1.11 to 1.19 µs to translate |
| [`bridges`](bridges/LEDGER.md) | 28 Dec | 29 Dec | scopes and plans; builds below | none | translation bridges: strip an outside protocol to the 32-bit word on the way in, rebuild one on the way out |
| [`bridges/builds/brg1`](bridges/builds/brg1/LEDGER.md) | 28 Dec | 28 Dec | on the card (Kintex), PASS | IN half v2, OUT half v1 | Modbus in, 32-bit word, Modbus out, no wirefab yet: good frames byte for byte the same, damaged ones refused and reported; WNS +12.410, WHS +0.056; about 150 and 120 LUTs (estimate) |
| [`bridges/builds/brg2`](bridges/builds/brg2/LEDGER.md) | 28 Dec | 28 Dec | on the card (Kintex), PASS | NMEA OUT half v1, copying stage v1 | Modbus in, NMEA text and Modbus out on three lines, each reading to up to four places; 0 wrong |
| [`bridges/builds/brg3`](bridges/builds/brg3/LEDGER.md) | 28 Dec | 28 Dec | on the card (Kintex), PASS | CAN OUT half v1, out buffer v1 | Modbus in, CAN frames out on two buses; a reading is kept once with a mark for each out; every reading sent or reported, also with a stopped bus and overload; slots needed measured; WNS +10.345, WHS +0.029 |
| [`bridges/builds/brg4`](bridges/builds/brg4/LEDGER.md) | 29 Dec | 29 Dec | on the card (Kintex), PASS | IN blocks Modbus, CAN, NMEA v1, merge v1, OUT NMEA v1, UART | three different lines in at the same time, merged into one buffered serial line of text; every reading sent or reported; blocks with fixed plugs for a later design tool; WNS +8.946, WHS +0.054 |
| [`bridges/picker`](bridges/picker/LEDGER.md) | 29 Dec | 29 Dec | **generator v1**: on the card (Kintex), PASS; **library, generator v2**: on the card (Kintex), PASS; **live page v3, builder v1**: sim, card pending | generator v1 and v2, library v1, blocks of brg1 to brg4, buffer v2, described-protocol blocks v1 | v1: `workshop_gateway`, three lines in and three out, WNS +9.669, WHS +0.026, 0 wrong; v2: `tank_yard` WNS +10.505, WHS +0.056, 0 wrong; described protocols equal to the hand-made ones that ran on the card, 60 invented protocols and 24 random designs 0 wrong |

Design pages: [`gps-chain/`](gps-chain/), [`explorable-memory/`](explorable-memory/), [`bridges/`](bridges/). The core repository is pinned as a submodule in `external/imago-unicell` (branch `S-Core_go`). Not yet done: recorded real fixes through the card, tracks longer than the 14-bit range.

Files are copied as completed and are never edited in place: a new version is a new file, as in the core repository.

## Related repositories

| repository | what it is | how it relates |
|---|---|---|
| [Imago-Unicell](https://github.com/alh-Imago/Imago-Unicell) (branch `S-Core_go`) | the cell families, the S-Core, the wirefab and the Kintex-7 and Tang Nano 20K work | the core: every build here uses its RTL, grid generator and card scripts; pinned in `external/imago-unicell`; one-line pointers to each entry here are in its ledger |
| [Onion](https://github.com/alh-Imago/Onion) | the archive and compression tool | prior art is checked there before a new construction |
| [Aether](https://github.com/alh-Imago/Aether) | event-driven cells influenced by the path history of data | a related line of cells, not used by the builds here |
