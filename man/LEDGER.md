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
