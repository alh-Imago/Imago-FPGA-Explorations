# The interface picker: scope (v1, 29 Dec 2026)

A plan. Steps 1 and 2 are done, also on the card. Step 3 is done in another form, and step 6 in simulation: the live view of [`../picker`](../picker/README.md).

## The idea (Alan, 29 Dec)

A design system for interface bridges. The user chooses which interface comes in and which must go out. The parts exist as blocks; the system puts the needed ones together as Verilog and adds the link to the wirefab, the S-Core and the rest. The result is a custom interface block ready to try, with a visual simulation. And it should meet timing.

## Three layers, kept apart (Alan, 29 Dec)

The protocol and the physical side are separate choices, and the designer must show them so. For each line in or out the user chooses:

| layer | question | examples | block |
|---|---|---|---|
| protocol | what do the bytes mean? | Modbus RTU, NMEA 0183 text, a sensor's own registers | IN or OUT block |
| link | how do bytes or frames travel on the wires? | UART, I2C, SPI, CAN bus | LINE block |
| electrical | which voltages and driver chip? | 3.3 V pins, RS-232, RS-485, CAN transceiver | none: a chip outside the FPGA. The designer names what is needed |

Not every pair makes sense. The designer offers only pairs that exist:

| protocol | link | state here |
|---|---|---|
| Modbus RTU | UART (mostly over RS-485 or RS-232) | both blocks made (`brg4`) |
| NMEA 0183 text | UART (over RS-422 or RS-232, often 4,800 baud) | both blocks made (`brg4`), own PSNS sentence only |
| sensorpack's value frame | CAN bus | the frame's fields made (`brg3`, `brg4`); the CAN link is **not**: no bit stuffing, arbitration or acknowledge |
| CANopen, J1939, NMEA 2000, OBD | CAN bus | none |
| a chip's own registers | I2C or SPI | none |

Two names that mislead:
- **CAN** is a link with frames of its own, not a protocol like Modbus. It says how a frame travels and who may speak, not what the data bytes mean. "CAN" in the builds so far stands for sensorpack's frame layout.
- **NMEA** is two things: 0183 is text over a UART, 2000 runs on a CAN bus.

I2C and SPI say nothing about the meaning of the data either. "I2C out" is only complete together with the chip at the other end.

## How it can work

    choose ins, outs, channels  ->  spec file  ->  generator  ->  Verilog + tables + test + build script
                                                       |
                                          catalogue of proven blocks

1. **Catalogue.** A short file for each block: its layer and kind (protocol IN, protocol OUT, link, merge, buffer, fabric connection), which blocks it may be paired with, plugs, settings, what its table means, size, pins needed, its Python model, and how far it is proven (simulated, or on the card and in which build).
2. **Spec.** One small text file with the user's choices. It is kept with the result, so a design can be made again or changed.
3. **Generator.** It writes only the joining: the top file, the wires between the plugs, the settings. The blocks themselves are never rewritten, so what is proven stays proven.
4. **Checks before any build**: does the out keep up with the ins (with the slots needed), are there enough of the 16 channels, are pins needed that the board does not have, is the size estimate within the chip.
5. **Test.** Each block brings its model, so the generator can write the test of the whole as well. No design is handed over without its own simulation passed.
6. **Visual simulation.** A page that plays back what the real simulation of the generated Verilog did: frames arriving, words, slots filling, frames leaving, refusals. Not a second model drawn separately, which could show something the hardware does not do.
7. **Build script** with the same safety rule as now: no bitstream unless timing is met.

## Timing

The bridges have had much room at 50 MHz: +12.4 ns (brg1) and +10.3 ns (brg3) of a 20 ns clock. To keep it so in any combination, every plug should have a register, so that joining blocks makes no longer paths. To be checked: the CAN IN block's table search and the buffer with 8 slots are the longest inside. In the big chip with the wirefab the margin was +1.4 ns, and there the grid decides, not the bridges.

## Steps

| step | what | done when |
|---|---|---|
| 1 | catalogue and generator on the command line, blocks of today | it makes brg3 and brg4 again from two spec files, and they pass the tests of the hand-made ones |
| 2 | combinations nobody made by hand, chosen at random | each passes its own generated test |
| 3 | the visual simulation page | shows a run of step 1, frame for frame as in the test |
| 4 | the picker page: choose protocol and link separately for each line, see checks and size, get the files | Alan makes a design with it and runs it on the card |
| 6 | once the design is on the card, the designer reaches it: sends data and receives it, with details (Alan, 29 Dec) | Alan sends a value from the page through the card. Later: listening to real wires |
| 5 | the wirefab link as a block (needs the live way in, `PLAN_JOIN_v1.md` step 1), then S-Core jobs and explorable memory | a picked design runs in the big chip |

A web page cannot run Verilator or Vivado. The page makes the spec and shows results; the generator, simulation and build run on the PC (or in a session with Claude).

## Not known yet

- The word has 16 channels. A design with more needs a wider word, which touches the wirefab.
- Serial pins: the Kintex card has none. A picked design with real wires needs a board such as the Tang Nano 20K; whether a design fits there is a check for the generator.
- The links I2C and SPI, and a Modbus protocol block that answers questions, are different in kind: one side asks and the other must answer in time. They need plugs for asking, which today's blocks do not have.
