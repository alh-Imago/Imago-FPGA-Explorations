# Log of the MAN files

### man-1 (31 Dec 2026): boards, modules and wirings in one place; pin files for three makers from one design

Alan's proposal (31 Dec): the MAN files of the core project held sizes, pins and clocks in one place and made the builds independent of the card (Tang, Kintex, Arria); make that database one of the next projects here, for the builds to draw from.

- **What the core's files lacked for this:** where a pin sits and how to count to it, controllers and modules, wiring. The Tang's file lists its edge pins as not mapped. On 31 Dec wires were fitted a place off for that reason, and once not fitted at all.
- **Five boards, two modules, seven plans.** All 40 places of the Tang were read from the maker's picture; the names of the 34 signal pins agree with the chip's own table, but for one: pin 31 is IOB29A in the picture and IOB18A in the table. The table is used.
- **Seven pins of the Tang are free of anything else on the board:** 71, 72, 86, 76, 75, 74, 73. The talk line of rw2 (53) is shared with the HDMI socket; fine as long as nothing is plugged in there.
- **Checked** (`RESULT_2026-12-31.txt`): the pin files of rw1 to rw4, and that of all wirefab builds on the Kintex card, come out line for line; the ESP32's sketches use the pins of the plans; sizes, clocks and lights agree with the core's files. Sixteen bad wirings are refused.
- **One design, four boards:** `demo/blink_v1.v` takes clock and polarity from a header and its pins from the pin file, both written by the tool. Compiled and simulated for each; placed and routed for the Tang. Not run on any board; Vivado and Quartus not tried.

Not in it yet: how much each building block takes on each chip (the front end needs that to say what fits), the PCIe pins, the DDR3 pins, the RS-485 end resistor in figures. The builds rw1 to rw4 keep their own pin files; the next build is to draw from here.

### man-2 (31 Dec 2026): written by a generator, chip facts read from the chip; ESP32 variants

Alan sent the core project's generators and pointed out that ESP32 boards come in variants.

- **The files are now written by `gen/gen_man_v1.py`**, after the pattern of `gen_tang_nano_20k_man_v2.py` and `gen_kintex7_ypcb00338_man_v1.py`. In man-1 they had been typed. Sizes of the Tang and name, bank and special use of its pins are read from the chip table; `--check` finds a stale file.
- **A slip of man-1:** its check of the names used the table of the GW2A-18C; the chip on the board is a GW2AR-18C, as the core's generator has it. The two tables are the same for this package, so nothing was wrong by it. Pin 31 still differs from the maker's picture.
- **Taken over from the core's generators:** the two buttons decide how the chip loads and must be released; the SD slot; the three clocks of the MS5351; pins 73 to 76 as the proposed fast link to the ESP32; the Kintex card's measured clock (49.9989 MHz), colours of its lights, chip number, the reset pin never used.
- **ESP32:** family and variant are apart. The file is named after Alan's board and says how to tell it. New: the kit's extension board, which has no terminals for IO16 and IO17.
- **The printed wiring** fits a terminal now, and each warning names its board. The first form, as Alan's paste showed, was hard to read.

Test: `RESULT_2026-12-31.txt`, PASS, with the same pin files as before, line for line.

### man-3 (31 Dec 2026): how much each building block takes; does a list of them fit

Alan: "measuring block sizes and then the generator", with bridge units, pairs, the split, wirefabs from 4 x 4 to 32 x 32, larger S-Cores and function cells. First step of `bridges/docs/SCOPE_FRONT_END_v1.md`.

- **`gen/measure_blocks_v1.py`** puts each of 49 blocks alone through the open synthesis (yosys 0.33) for the Tang and the 7 series: lines, bridges in and out, joins of 2 to 8 lines, queues, splitter, tables, monitors, 12 wirefabs of 4 x 4 to 16 x 16. **`gen/score_costs_v1.py`** takes the S-Core's sizes from 20 Vivado builds of the core project. **`costs_v1.py`** adds up a list and says whether it fits.
- **The first figures were wrong and did not match the board builds** (rw4: 3,460 against 4,292). Two causes. yosys, when it writes the file for the placer, uses no block RAM on its own; my run let it, so the monitor's queue went there. And the placer counts carry cells and small RAMs higher than I did. With both put right rw1 to rw4 come within 3 %, registers exactly.
- **32 x 32 is not possible as one wirefab** (a cell's number is one byte: 256 cells). Four joined 16 x 16 would take 62 % of the Kintex card, 90 % of the QMTECH 325T. Never built.
- **The rule for wirefabs foretold the 16 x 16 before it was measured:** 45,291 against 46,055 on the Kintex.
- **A sentence of the scope was wrong:** that the smallest useful wirefab does not fit on the Tang beside the lines. By size it does (8 x 4: 49 %, all of rw4: 21 %). Not placed, not run.
- **Small RAM is dear on the Tang:** the table of names 7,706 against 2,400 on the Kintex, a line-out buffer of 16 places 5,208 against 3,223. The generator should pick the smallest that will do.

Not covered: timing; placing of anything but rw1 to rw4; the Arria; "choices in the working" (how a block does its job), which is the step after the generator. Test: `test_costs_v1.py`, PASS.

### man-4 (31 Dec 2026): the original MAN files brought across

Alan: the original files in the core project's `docs/man` need to be ported into this repository, then a task to expand them. They are in `original/`, unchanged, with their generators; `test_original_v1.py` compares fingerprints and runs all three generators, which write the same files again (three lines name where yosys is installed). The core project keeps its copy, its assembler reads it there.

**Next task: expand.** What the originals hold and `boards/` does not yet: the cost of each flex cell on the Tang; the DSP primitives an assembler may use; places of block RAM, DSP and clock blocks on the chip; the SDRAM inside the Tang; the Kintex card's DDR3 pins; the Arria's PCIe pins; how each card is built, as data. What neither holds: HDMI, LCD, sound and colour light of the Tang pin by pin; block RAM and registers of the Kintex from a source instead of worked out from percentages; anything measured on the Arria.

**A way in for the expansion (Alan, 31 Dec): the pin file of an empty project.** The maker's own tool, run on an empty design for the chip, writes a file with every pin; it can be read into the database instead of typing. That helped before: `original/docs/man/mustang-f100-a10-v3.pin.txt` is such a file, from Quartus. To be written: a reader for each maker's form (Quartus `.pin`, Vivado's pin report), so that a new board begins with a chip whose pins are all there, and only what the board does with them has to be added.

*Corrected the same day (man-5): that file is an excerpt; the supply and ground pins were left out of it, as it says itself. It can not serve as the whole pin file.*

### man-5 (31 Dec 2026): the expansion, first part: chips pin by pin, and cards a user puts in

Alan: the pin file of a blank project is a common feature of the makers' tools; and a user can not be expected to wait for us to gather every card, so let users make their own and store them.

- **Chips are now files of their own** (`chips/`): every signal pin with bank, what it can do, its pair. Tang from the open tools' table; both Kintex chips from the open Kintex tools' database (openXC7/prjxray-db, CC0), so nothing had to be run or typed. A board points to its chip.
- **What a card joins to its chip** (`nets/`): the Kintex card's 328 signals out of the maker's board file and memory files, which had been in the core project unread as a whole. 106 of its 400 signal pins are in none of our files. That is not the same as free.
- **They bear each other out.** All 25 address and 16 data lines of the flash sit on the chip's pins for just that address and bit; every pair on a pair; the 18 memory strobes on strobe pins; two forms of the memory files agree on 234 signals. The rows of the QMTECH header, typed from a drawing this morning, are 21 pairs of the chip side by side. Registers and block RAM of the Kintex, until now worked out from percentages, are read, and are the same.
- **New to know:** the Kintex card has a temperature sensor (LM73) on two wires, and its maker's file brings two slow wires (I2C) to the PCIe edge. Those are the only signals besides PCIe that lead out of it, as far as the files say. Not tried; what lies between is not known.
- **`add_v1.py`**: chip from the open tables, or from a blank project, or from a pin file; then the card from the constraint file that comes with it. Kept in `own/`, checked against the chip before it is taken. Tried over the net with two Artix-7; a GW1NR-9 from the installed table.
- **A slip caught:** the first form of the reader left out the 45 flash pins without a word, because the maker's file writes them with a space more. It now refuses a file with a pin it can not read.

Tests: `test_chips_v1.py`, `test_add_v1.py`, PASS. **Not tried: the blank projects with the real Vivado and Quartus**, which are not here; stand-ins write what they would. Next parts: the Arria's whole pin file; a form for all this (page 1); the remaining items of man-4.

*Later that day:* on Alan's PC the program did not find Vivado, which is on another drive and not in the path. The search that `bridges/picker/builder_v1.py` has had since 30 Dec was missing here; now it is the same, and `settings64.sh` is read first.

### man-6 (31 Dec 2026): the blank project with the real Vivado, PASS

`add_v1.py blank xc7k480tffg1156-1` on Alan's PC, Vivado 2026.2: 1,156 pins in its file, as many as the package has (FFG1156); 562 in the database; **0 differ**. Only in Vivado's file: 359 ground, 218 supply, 12 config, 4 analog, 1 transceiver, which the open tools' table leaves out. So two things are shown at once: the way for a user with Vivado works, and the pins taken from the open tools are the maker's own. The card was not touched. Not tried yet: Quartus.

### man-7 (31 Dec 2026): Lattice and Gowin too; the whole card on one page, with a first project

Alan: it should be the same for Gowin and the iCEBreaker; and the database should hold not just a pin file but a full description of the unit, enough for a user to build for their card: a useful tool in itself.

- **`opentables_v1.py`**: pins out of the open tools' tables for four families. All 40 pin tables of the iCE40 chips are here (icestorm, ISC licence), so they need no net; ECP5 and AMD 7 series are fetched; Gowin from the installed Apicula.
- **The iCEBreaker is one of our cards now** (core project: "already in hand"). Its clock comes in on one of the chip's clock pins, and all 39 signal pins are named by the card's own file.
- **`kit_v1.py`**: a page with all that is known of a card, and a folder that builds for it.
- **Found on the way:** the iCEBreaker and the Tang show the same USB number (0403:6010). `tools/ports_v1.py` and the front end's program now tell them apart by the name USB gives ("iCEBreaker", general knowledge, not seen here). One printed Gowin name can stand for two versions of a chip, whose designs do not load into each other; the program asks which. On Lattice and Gowin chips a clock may come in on an ordinary pin, so there it is a remark, no refusal.

Tests: `test_add_v1.py` builds and places the first project for the Tang, the iCEBreaker, an HX8K and a GW1NR-9 with the real open tools. **No kit has been loaded into a card yet**, and those for Vivado and Quartus have not been run. The older sizes page is unchanged: blocks are measured for the Tang and the 7 series only, so the iCEBreaker's page has no "what fits".

### man-8 (31 Dec 2026): the first kit in a card, PASS; 275 cards gathered from the net

**The Kintex kit runs.** Alan built and loaded `kits/kintex7-ypcb00338`: Vivado, WNS 17.211 ns of 20, WHS 0.194 ns, nothing unrouted, loaded into SRAM, `done 1`, and the three lights count. So the way from the database over pin file, Vivado and loader to lights on a card is proved, and with it clock, light pins and polarity of that card once more.

Alan: now that there is a page for a card, fill the database from what is free on the net.

- **`cards/`: 275 cards** out of two open collections, LiteX-Boards and Amaranth-Boards (both BSD-2; `cards/LICENCES.md`). Kept apart from `boards/`, which are the ones we have. Each names its source and its authors and says that we have not tried it.
- **How far to trust them:** four of ours are in LiteX-Boards as well. Kintex card: all 328 signals the same. Tang, iCEBreaker, QMTECH: clock, lights, buttons, serial pins the same. (The Kintex files there may go back to the same maker's file as ours.)
- **Each pin was looked up in the chip's own table** where there is an open one; 40-odd cards have pins that are not in it, and say which.
- **The sweep** (`gen/gather/sweep_v1.py`, `cards/SWEEP.md`): 58 first projects built and placed with the open tools, 103 written for Vivado or Quartus, 114 cards a description only. Its first run found five faults, all in this repository's tools (single lights on Gowin, a level that is not known, capitals in names, loading pins of the GW5A, cards without a pin file form).
- **Sizes of chips** (`gen/sources/sizes.json`): AMD's product guide and Lattice's page. For the 7-series chips that the open database counts itself, both agree.
- **Ours gained too:** flash, SD, HDMI of the Tang and memory and flash of the QMTECH board, from LiteX-Boards, marked not tried.
- **A slip:** the first version said of cards with one source that "the second source says the same". Corrected before anything was kept.

Test: `test_cards_v1.py`, PASS. Not there: Efinix cards (their file needs the maker's tool), pin file forms for Lattice Nexus and MachXO, Cologne Chip, Microchip, Anlogic, Spartan-6 (ISE); clocks that come as a pair.
