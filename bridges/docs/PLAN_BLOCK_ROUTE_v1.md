# The second way in: choose the blocks (Alan, 1 Jan 2027)

**Steps 1 and 2 are made** (1 Jan, `front/gen_blocks_v1.py`, log front-15); **two designs have passed on the Tang**, log front-16. The line out (NMEA text) is made and simulated, log front-19; it waits for the board. Modbus out is next, then [further interfaces](SCOPE_INTERFACES_v1.md). **The page (step 4) is made as a list**: page 1, step 3, log front-17. In Alan's words: a more direct route, "choose the components and build from there", which leads to page 2, "adding the parts to be watched and the values coming in, assigning variable names as it goes"; by the finished block, "an 8x2 S-Core, or an array of 16x4 wirefab, but no split units".

The form (page 1) asks what is on the lines. This route asks what shall be inside. Both write a description, and from there on everything is the same: build, load, page 2, page 3.

## What the user does

1. Chooses the card, as now.
2. Adds a block from a list and answers its few questions. The size is added up as he goes, with "built before" or "never built at this size".
3. Says for each block where its input comes from. Only what fits is offered.
4. Puts a **watch** on any join and gives it a name. That name is the variable on page 2 and in pages of his own. It belongs to the join, not to the block: a block can be changed without breaking a page.
5. Tries it in simulation, with the values on page 2. Then builds.

## The blocks

They join easily because almost all of them already speak the same way: a 32-bit word with its name in it (channel and group) and a "ready" line back.

| block | what it asks | in -> out | state | card |
|---|---|---|---|---|
| Modbus line | speed, pins, readings | wire -> words | run on the Tang | Tang |
| GPS | speed, pin | wire -> words | run on the Tang | Tang |
| join | how many, 2 to 8 | words -> words | run (2 on the Tang, more on the Kintex) | both |
| split | table: this name also goes there | words -> words | run on the Kintex | both |
| scale | range and unit, as on page 2 | words -> words | **new**; one multiplication, one addition | both |
| line out | Modbus, NMEA text or CAN, and its fields | words -> wire | run on the Kintex, played by the PC; NMEA on a wire from the Tang (rw1) | both |
| wirefab | width x height, ends, table of ways | words -> words | run on the Kintex | Kintex; 4 x 4 may do on the Tang |
| S-Core | blocks x slices, which job for which name | words -> words | run on the Kintex | Kintex |
| explorable memory | how many readings | listens, answers questions | run on both, in other designs | both |
| watch | a name, how often | listens -> page 2 | run (report), for lines only | both |

## What must be refused or said

- **Rings.** Blocks that wait for each other in a circle can stand still for ever. That happened in wfstk3 and was cured there by a queue of its own for the S-Core's answers. The first version allows no ring, but for that one, in the form that has run.
- **Watching costs.** The USB line carries about 1,000 values a second in all. A busy join is sampled, and the page says so.
- **Names.** A word has room for 4 bits of channel and 4 of group: 256 names in a design.
- **The Kintex has no free pins.** Lines there are played by the PC, as now.
- **Timing** is only known after the build.

## Order

1. Data sheet of each block, as a file, like those of the cards: questions, plugs, size, what it has passed.
2. Generator: description with blocks and joins -> Verilog. First for the Tang with Modbus, GPS, join, split, scale, line out and watch. **Test: `two_lines` described in blocks must pass on the board as it does now.**
3. Trial in simulation from the page.
4. The page: a list first. A drawing with boxes and wires later, on the same description.
5. Kintex: wirefab, S-Core and memory, over the builder that is there (`bridges/picker/builder_v1.py`, `wfstk4`).

## Decided (Alan, 1 Jan 2027)

1. **S-Core sizes** are blocks x slices; "8x2" was a slip for **2x8**: 2 blocks of 8 slices. That one has been built (Kintex, 24,704 logic cells, 8 % of the card).
2. **The Tang first.** A design that does not fit it has to be switched to the Kintex. Then other things are needed, and the page must lead there:
   - the user says once where his build tools are (Vivado, compilers); it is **stored** and used from then on. The search for Vivado that exists (`add_v1.tool_at`) proposes a path;
   - **testing is another one:** no ESP32 and no wires; the PC plays the lines over JTAG, as `wfstk2` to `wfstk4` do.
3. **S-Core: ready-made versions to choose from**, those already built and measured (`man/costs/s-core.json`), with the jobs that are there.

## Where a sum is done, and who is the host (Alan, 1 Jan 2027)

Alan: the user can have sums done in the front end; if he chooses the S-Core, the design has to move to a larger card, testing becomes bound to a host, and there is the difference: the host is either the ESP32 or the PC.

| the sum is done | good for | card | host that plays the devices |
|---|---|---|---|
| on the page (page 2) | units and ranges for people to read | any | - |
| in the card, by the scale block | units and ranges that something in the card needs | Tang or Kintex | ESP32 on the Tang |
| in the card, by an S-Core | real sums: several values, steps, earlier values | Kintex, as the S-Core is now | PC, over JTAG |

So **the host belongs to the card, not to the design.** A test is one thing: what is sent in, what must come out, and when. The host is the one that carries it out. The generator writes the test once and gives it to the ESP32 as a sketch, or to the PC as a program for JTAG; the same judge looks at both. Page 1 shows the steps of the host that the chosen card has.

Two things a host does are kept apart: **playing the devices** (for a test only) and **serving the pages** (in use). Today the PC serves for both cards. Later an ESP32 may serve.


**The target sets it all** (Alan, same day: "it's dependent on what the user target is"). A target is a card, its host, and how the two are linked:

| target | room for an S-Core | real wires | plays the devices | serves the pages | link |
|---|---|---|---|---|---|
| Tang + ESP32 | no | yes | ESP32 | PC now, ESP32 later | USB serial |
| Kintex card + PC | yes | no | PC | PC | JTAG |
| QMTECH 325T + Pi CM4 (**not bought, nothing tried**) | yes: a 2x8 S-Core, a 16x4 wirefab, Modbus, GPS and report take about 20 % by the estimate | yes, 42 signals at 3.3 V | ESP32, or the Pi | the Pi | 28 pins between Pi and FPGA |

On the third the Pi runs Linux, so pages 2 and 3, which need only Python, should run there as they are; only the reader of the card's report needs another way in. Building stays on the PC: Vivado does not run on a Pi. To find out before it is a target: which FPGA pins the 28 lines are on, whether the Pi can load the FPGA over JTAG, and a card file with that link in it (`man/boards/qmtech-xc7k325t` has no line to a host yet, and is refused for that reason).
