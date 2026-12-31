# The small box (Alan, 30 Dec 2026): scope, nothing built

A small box, powered over USB-C, with an FPGA, an ESP32 beside it, RAM, an SD card and exposed pins for daughter boards. The user chooses protocols from a form; the box then translates and routes between its lines without a PC. An earlier small unit of the core project (Tang Nano 20K, ESP32, SD card) is a precedent.

The idea came out of a talk of Alan's with another AI, which also gave part lists, pinouts and code. Those are **not taken over**: see "Checked" below.

## The parts

| part | does | state |
|---|---|---|
| FPGA | lines, wirefab, splitter, filtering, memory | runs on the Kintex card, with the PC playing all outside lines |
| ESP32 | web page, Wi-Fi, files, loading the FPGA | ran beside the Tang in the core project; not with these designs |
| daughter boards | the wire: isolated RS-485, CAN, opto inputs. Each tells what it is, so that protocol and wire stay apart | not started |
| form | protocols chosen without programming | the picker takes a file; the designer front end is still to be made |

## Size

Today's full design (`wfstk4`: two wirefabs, S-Core, memory, splitter, six lines) takes **73,374 LUTs** and 117 block RAM tiles on the Kintex card.

| chip | LUTs | takes it? |
|---|---|---|
| Kintex-7 480T (the card) | 298,600 | yes, 25 % |
| Kintex-7 325T | about 204,000 | by the count, about 36 % |
| Artix-7 200T | about 134,000 | by the count, about 55 % |
| Spartan-7 S100 / S75 | about 64,000 / 48,000 | no |
| Lattice ECP5 85F | 84,000, with 4 inputs each instead of 6 | not expected; not tried |

Only the first is measured. The others are the maker's figures; whether a design meets timing there is not known.

A box with three or four lines does not need 256 names. By yosys, one grid alone is about 25,400 LUTs at 16 x 8 and 15,200 at 8 x 8; the first bridges, without a wirefab, took a few hundred. So a slimmer design on a smaller chip is the likely way. **To find out: how small can a useful box be?**

## A main board need not be designed first

Boards of this kind exist. Seen on 30 Dec, none ordered or tried; prices as shown on one shop page:

| board | what is on it | to note |
|---|---|---|
| ULX3S | ECP5 (12F to 85F), place for an ESP32, SD card, 32 MB SDRAM, 56 pins; open hardware | nearest to the idea. Lattice, so other tools. The offer seen (£91.99) did not name the FPGA size and showed £3,012.79 for delivery |
| QMTECH Kintex-7 325T | DDR3, 42 signal pins, place for a Raspberry Pi CM4 | £100.19 and £7.62 delivery (31 Dec). Same family as the card. Read closer: see below. No ESP32 |
| A7-Lite, Artix-7 | 35T, 100T or 200T | £109.19, size at that price not checked; only the 200T takes the full design |

### QMTECH XC7K325T: the option for the full design on real wires

A bench board, not the small box. **Not ordered, nothing tried.** From the maker's manual V01 (25 Mar 2024) and the [shop page](https://www.aliexpress.com/item/1005006765717166.html), 31 Dec 2026:

| | |
|---|---|
| chip | XC7K325T-1FFG676C; `wfstk4` takes by the count about 36 % of the LUTs and 26 % of the block RAM |
| pins | 50-pin header JP5: 42 signals of bank 12, at 3.3 V as delivered. Pins 1, 2, 47, 48 ground; 3, 4 the bank's supply; **49, 50 carry 5 V, which the FPGA pins do not stand** |
| clock | 50 MHz on F22, as fast as the card's |
| memory | 256 MB DDR3; needs a controller in the design |
| programming | JTAG, 6 pins, 3.3 V: 1 supply, 2 ground, 3 TCK, 4 TDO, 5 TDI, 6 TMS. No programmer on the board |
| PC link | no USB serial link described; JTAG, as with the card |
| power | 6 V, 2 A, round plug 5.5 x 2.1 mm |
| Pi CM4 (not included) | 28 GPIO to the FPGA. HDMI, network, USB and the TF slot belong to the Pi, not to the FPGA. The manual says to leave jumper JP6 open with a CM4 |
| tools | AMD's table for Vivado 2026.1 lists all Kintex-7 in the free Basic tier |

To ask the seller: are the three 12-pin sockets connected to the FPGA, at 3.3 V (the manual does not mention them); is there a schematic. To do for a move: part name, pin file, a build that meets timing, card test again.

If the platform exists, the box is not what is new. What may be new is what runs on it: protocols from a form, several lines at once without a PC, filtering on the way, a memory of all that passed, a page that shows it. **No proper search for others who do this has been made.** It belongs before any spending or any talk with funders.

## Order of work

1. One real wire, into the **Tang Nano 20K**. The Kintex card has no free pins, only JTAG and PCIe (`gps-chain/builds/wfsens5/LEDGER.md`). A generated bridge, without a wirefab, with a monitor for the PC takes 11 % of the Tang. An ESP32 can play the device, with a sketch of its own. **Made: [`rw1`](../builds/rw1/README.md)**, board PASS (31 Dec).
2. One daughter board, for ordinary pin headers, so that it fits the Tang now and another board later. A real wire to the full design needs a board with pins; the option noted is the QMTECH 325T above.
   **RS-485: [`rw2`](../builds/rw2/README.md)**, PASS on the boards without modules (31 Dec), the pair pending; two SP3485 modules ordered. Also ordered (31 Dec): a NEO-6M GPS module (its reader has run on the boards with the ESP32 as GPS: [`rw3`](../builds/rw3/README.md)), a Bluetooth OBD2 adapter (car data), a PCA9685 16-channel PWM board (no plan yet).
3. The designer front end, with "small box" as a target; how small a design can get.
4. Then a bought board.
5. A board of our own only if 1 to 4 show a need for it.

## Checked, from the other AI's proposal

- XC7S75 in the package CSGA324, exchangeable with the XC7S50: not offered. By AMD's selection guide that package has only the S25 and S50.
- "Fits an XC7S75 with room to spare": no, see Size.
- Its constraints file puts about 57 signals on one bank; a bank has 50 pins.
- "Translation in less than 1 µs": a word takes about 37 µs through joined wirefabs (1,870 clocks at 50 MHz); from line to line 2 to 5 ms on the live page.
- USB 3 at 350 MB/s: the wirefab moves about 0.1 MB/s. USB 2 is plenty, and DDR3 is probably not needed.
- "Glasgow translates in PC software": its interface logic runs on its FPGA. Not to be claimed.
- Prices, power parts and the budget of £20,000: not checked.
