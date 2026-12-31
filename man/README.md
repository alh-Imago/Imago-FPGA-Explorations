# MAN files: the boards and modules, in one place

What a board is and where things are on it: chip and sizes, clock, lights and serial pins inside, the pins on its edges **and how to count to them**, what must not be joined to what, and how sure each of these is. A design asks for "the clock" or "led0"; which pin that is, stands here. So one design can be built for several boards, and a wiring can be checked before a wire is fitted.

The idea and the name are those of the core project's MAN files (`docs/man` in Imago-Unicell, ledger #19/#23 on), which made its builds independent of the card. Those are kept unchanged in [`original/`](original/PORTED.md); the assembler there reads its own copy. These here take their chip facts from them and add what was missing: places to count to, modules, controllers and wiring.

    python3 man/man_v1.py                       what there is
    python3 man/man_v1.py show tang             a board, every pin
    python3 man/man_v1.py free tang             the pins nothing else on the board uses
    python3 man/man_v1.py find esp io17         ESP32 IO17: right-hand row, 9th up from the USB end
    python3 man/man_v1.py wires rw4             the wiring of a plan, what to look out for, or why not to do it
    python3 man/man_v1.py pins rw4              the whole pin file of that build
    python3 man/man_v1.py target kintex blink   the pin file of a design for another board, in that maker's form
    python3 man/man_v1.py header kintex         clock, polarity of the lights and sizes for the Verilog
    python3 man/man_v1.py check                 looks through everything
    python3 man/test_man_v1.py                  the test, half a minute
    python3 man/costs_v1.py                     how much each building block takes, Tang and Kintex
    python3 man/costs_v1.py fit tang modbus_in gps_in 2xuart_rx monitor_rw4
                                                whether a list of blocks fits on a board

    python3 man/chips_v1.py                     the chips on these boards, and what each has
    python3 man/chips_v1.py kintex              what the chip on a board is joined to, in groups
    python3 man/chips_v1.py kintex AA28         one pin: what the chip says of it, what the board does with it
    python3 man/add_v1.py                       puts a card of your own in
    python3 man/man_v1.py cards [WORD]          275 more cards, gathered from the net
    python3 man/kit_v1.py tang                  the card on one page, and a first project that builds for it

## A card of your own

Nobody can write down every card there is. Look first whether yours is among the gathered ones: `python3 man/man_v1.py cards WORD` ([what those are](cards/README.md)). Any other you put in yourself, in two steps.

**1. The chip.** `python3 man/add_v1.py chip xc7a35tcpg236-1`, with the name as the maker's tool writes it. If the open tools have a table of it (Lattice iCE40 and ECP5, Gowin, many AMD 7-series), that is all. If not, the program writes a **blank project** for Vivado or Quartus. With that tool on the PC (it looks in the path and in the usual folders, also on other drives; `VIVADO=/.../Vivado` says it by hand) it runs it too and reads the pin file that comes out; else it says what to run and where. You can also give it a pin file you have, `add_v1.py file my.pin`: Quartus writes one with every build. The blank project is only for its pin file: never load it into a card.

**2. The card.** Most cards come with a file that says which signal is on which pin (`.xdc`, `.qsf`, `.cst`, `.ucf`, `.pcf`, `.lpf`):

    python3 man/add_v1.py card "My board" --chip xc7a35tcpg236-1 --pins master.xdc --clock clk 100 --led led[0] high --led led[1] high

It is held against the chip before it is taken: signals on pins the chip does not have, a clock where none can come in, two levels in one bank, two signals on one pin. Then `chips_v1.py`, `man_v1.py target my-board blink` and the rest know it like ours. Which level lights a lamp and how fast the clock is, only the card's papers say: the program asks for it and does not guess.

Yours are kept in `man/own`, apart from ours, and a `git pull` does not touch them. To pass a card on, send its files from there.

**Tried with the real tool:** the blank project for Vivado (2026.2, Alan's PC, 31 Dec): `add_v1.py blank xc7k480tffg1156-1` wrote all 1,156 pins, and none of the 562 known from the open tools differed. **Not tried:** the one for Quartus; reading what it writes is tested with files made for the test.

## The whole card, and a first project

`python3 man/kit_v1.py CARD` writes a folder, for our cards and for yours:

- **`SHEET.html`**: everything known of the card on one page. What the chip has, clocks, lights, supply and levels, every pin with its place, every signal, what fits in it, how to build and load, what to look out for, and how sure each of that is. What is not known stands there as not known.
- **`board.vh`, `signals.*`**: clock and lights for your Verilog; the pin file lines of every signal, each switched off, to take from.
- **`blink.*`, `build.sh`, `load.sh`**: a first project, the lights count the seconds. It is a check too: if it runs, clock, lights, pin file and tools are right.

| maker | builds with | first project |
|---|---|---|
| Gowin | open tools | built and placed here for the Tang and a GW1NR-9; not loaded |
| Lattice iCE40, ECP5 | open tools | built and placed here for the iCEBreaker, an HX8K and a 25F; the last step (icepack, ecppack) not run, not loaded |
| AMD 7 series | Vivado | built, loaded and running on the Kintex card (31 Dec) |
| Intel | Quartus | written, not run |

| file | what | how sure |
|---|---|---|
| `boards/tang-nano-20k.json` | Tang Nano 20K, all 40 places | names against the chip's table; places 2, 3, 4, 6, 8 of the right-hand row have been wired |
| `boards/esp32-38pin-cp2102.json` | **Alan's** ESP32 board, all 38 places; other variants need a file of their own | from Alan's picture; places 7, 8, 9 and the top GND have been wired |
| `boards/kintex7-ypcb00338.json` | the Kintex card | clock and lights run on the card; no pins to wire |
| `boards/arria10-mustang-f100.json` | the Arria card | clock runs; lights not proved, level of its pins not known |
| `boards/qmtech-xc7k325t.json` | QMTECH 325T, not bought | from its manual only |
| `boards/esp32-sunfounder-extension.json` | the extension board of the SunFounder kit; no IO16 and IO17 on it | labels from photographs |
| `chips/*.json` | every signal pin of the chips on the Tang, the Kintex card and the QMTECH board, and what each chip has | read from the open tools' tables; no supply and ground pins in them. The Arria's is missing |
| `nets/kintex7-ypcb00338.json` | the 328 signals of the Kintex card: memory, flash, PCIe, clocks, temperature sensor | the maker's files; clock and lights have run, the rest is not tried but fits the chip in every check |
| `nets/arria10-mustang-f100.json` | clock, PCIe and loading pins of the Arria card | core project; clock and PCIe have run |
| `cards/*.json` | 275 cards out of LiteX-Boards and Amaranth-Boards | published by others, none tried by us; see [`cards/README.md`](cards/README.md) |
| `boards/icebreaker.json`, `nets/icebreaker.json` | the iCEBreaker (Lattice iCE40UP5K), 39 signal pins, three PMOD sockets | pins from the card's own pin file; nothing tried from here |
| `modules/sp3485-breakout.json`, `modules/gy-neo6mv2.json` | RS-485 and GPS modules, ordered | from listings, not seen |
| `costs/blocks.json`, `costs/s-core.json` | sizes of the blocks | see below |
| `original/` | the MAN files and generators of the core project, unchanged ([`PORTED.md`](original/PORTED.md)) | as they say themselves |
| `plans/*.json` | wirings: rw1 to rw4, two of them also with the real modules; `blink` for any board | rw1 to rw4 have run |

## What is refused

A supply or ground to a signal pin, two outputs together, a pin that can not do what is asked, too high or too low a voltage, two wires in one pin, a module without power, boards without a common ground, a wire to where the design has nothing. It can only know what the files say: **it does not see the bench.**

## What fits

Every block was measured alone, by the open synthesis, for the Tang and for the 7 series (Kintex); the S-Core's sizes are those of the 20 builds Vivado made for the card. In percent of the chip:

| | Tang | Kintex card | QMTECH 325T |
|---|---|---|---|
| all of rw4: Modbus and GPS in, joined, report to the PC | 21 | 0.6 | 0.8 |
| wirefab 4 x 4, 6 ends | 36 | 2 | 3 |
| wirefab 8 x 4, 6 ends | 49 | 3 | 4 |
| wirefab 8 x 8, 19 ends | **87** | 5 | 8 |
| wirefab 16 x 8, 19 ends | no | 9 | 12 |
| wirefab 16 x 16, 19 ends | no | 15 | 23 |
| four of those joined, 1,024 cells, as many as 32 x 32 | no | 62 | **90** |
| S-Core 2 blocks x 8 slices, 2 units (the one in use) | no | 10 | 14 |
| S-Core 4 x 16 | no | 26 | 38 |
| S-Core 8 x 32, the largest built | no | 89 | no |

- **32 x 32 as one wirefab is not possible now:** the number of a cell is one byte, so 256 cells (16 x 16) is the most. Joined wirefabs get there; four at once have not been built, two have.
- **Rules, for sizes in between.** Wirefab, logic on the Kintex: 2,350 + 158 x cells + 141 x ends + 267 x function cells. On the Tang: 3,610 + 170 x cells + 178 x ends + 307 x function cells. S-Core on the Kintex: 81 + blocks x (5,242 + 878 x slices), a second unit a block + 1,385 + 87 x slices.
- **How good they are** (`test_costs_v1.py`): rw1 to rw4 within 3 % of what was placed on the Tang; blocks added up within 4 % on the Tang and 12 % on the Kintex; each wirefab worked out from the others within 3 %; wfstk4 with its two wirefabs, S-Core and memory 3 % above Vivado.
- **What they do not say:** whether the design keeps its timing, and whether it can be placed when the chip is nearly full. Above 80 % the tool warns; that is the core project's ceiling, a choice. S-Core 8 x 32 did run at 89 %.
- Wirefabs on the Tang are measured by synthesis only; the present ones have never been placed or run there. The present S-Core does not exist for the Tang.
- For the Arria nothing is measured.

New block: a line in `gen/measure_blocks_v1.py`, then run it. The small ones take seconds, a 16 x 16 wirefab 13 minutes.

## Where the files come from

**Do not edit the JSON files: `gen/gen_man_v1.py` writes them** (`--check` says if one is stale), after the pattern of the core project's `tools/man_gen`. Sizes of the Tang and name, bank and special use of each of its pins are read from the chip table of the open tools. What a board does with them is typed there, each with its source. It needs `pip install apycula msgpack`; reading the files needs nothing.

## ESP32: which one?

There are many ESP32 boards. What a **pin** can do belongs to the chip family; where it **sits** belongs to one board. So the family is written once in the generator, and a variant is only its rows. The one here is Alan's: 38 pins, ESP-WROOM-32, CP2102, micro-USB. The number that USB shows (10c4:ea60) tells the USB chip, not the board: it can not tell variants apart. Boards with 30 or 36 pins, and those with an S2, S3, C3 or C6, are not here.

## A new board or module

A few lines in the generator, like the others. Every place gets its number, counted from an end that can be named; every fact says where it comes from. Write "not known" rather than a guess: the tool passes it on. Then run the generator and `check`.

Log: [`LEDGER.md`](LEDGER.md).
