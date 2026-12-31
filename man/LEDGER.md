# Log of the MAN files

### man-1 (31 Dec 2026): boards, modules and wirings in one place; pin files for three makers from one design

Alan's proposal (31 Dec): the MAN files of the core project held sizes, pins and clocks in one place and made the builds independent of the card (Tang, Kintex, Arria); make that database one of the next projects here, for the builds to draw from.

- **What the core's files lacked for this:** where a pin sits and how to count to it, controllers and modules, wiring. The Tang's file lists its edge pins as not mapped. On 31 Dec wires were fitted a place off for that reason, and once not fitted at all.
- **Five boards, two modules, seven plans.** All 40 places of the Tang were read from the maker's picture; the names of the 34 signal pins agree with the chip's own table, but for one: pin 31 is IOB29A in the picture and IOB18A in the table. The table is used.
- **Seven pins of the Tang are free of anything else on the board:** 71, 72, 86, 76, 75, 74, 73. The talk line of rw2 (53) is shared with the HDMI socket; fine as long as nothing is plugged in there.
- **Checked** (`RESULT_2026-12-31.txt`): the pin files of rw1 to rw4, and that of all wirefab builds on the Kintex card, come out line for line; the ESP32's sketches use the pins of the plans; sizes, clocks and lights agree with the core's files. Sixteen bad wirings are refused.
- **One design, four boards:** `demo/blink_v1.v` takes clock and polarity from a header and its pins from the pin file, both written by the tool. Compiled and simulated for each; placed and routed for the Tang. Not run on any board; Vivado and Quartus not tried.

Not in it yet: how much each building block takes on each chip (the front end needs that to say what fits), the PCIe pins, the DDR3 pins, the RS-485 end resistor in figures. The builds rw1 to rw4 keep their own pin files; the next build is to draw from here.
