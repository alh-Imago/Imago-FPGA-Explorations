# MAN files: the boards and modules, in one place

What a board is and where things are on it: chip and sizes, clock, lights and serial pins inside, the pins on its edges **and how to count to them**, what must not be joined to what, and how sure each of these is. A design asks for "the clock" or "led0"; which pin that is, stands here. So one design can be built for several boards, and a wiring can be checked before a wire is fitted.

The idea and the name are those of the core project's MAN files (`docs/man` in Imago-Unicell, ledger #19/#23 on), which made its builds independent of the card. Those stay as they are and are still what the assembler there reads. These here take their chip facts from them and add what was missing: places to count to, modules, controllers and wiring.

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

| file | what | how sure |
|---|---|---|
| `boards/tang-nano-20k.json` | Tang Nano 20K, all 40 places | names against the chip's table; places 2, 3, 4, 6, 8 of the right-hand row have been wired |
| `boards/esp32-devkit-38.json` | the ESP32 board, all 38 places | from Alan's picture; places 7, 8, 9 and the top GND have been wired |
| `boards/kintex7-ypcb00338.json` | the Kintex card | clock and lights run on the card; no pins to wire |
| `boards/arria10-mustang-f100.json` | the Arria card | clock runs; lights not proved, level of its pins not known |
| `boards/qmtech-xc7k325t.json` | QMTECH 325T, not bought | from its manual only |
| `modules/sp3485-breakout.json`, `modules/gy-neo6mv2.json` | RS-485 and GPS modules, ordered | from listings, not seen |
| `plans/*.json` | wirings: rw1 to rw4, two of them also with the real modules; `blink` for any board | rw1 to rw4 have run |

## What is refused

A supply or ground to a signal pin, two outputs together, a pin that can not do what is asked, too high or too low a voltage, two wires in one pin, a module without power, boards without a common ground, a wire to where the design has nothing. It can only know what the files say: **it does not see the bench.**

## A new board or module

One JSON file like the others. Every place gets its number, counted from an end that can be named; every fact says where it comes from. Write "not known" rather than a guess: the tool passes it on. Then `check`.

Log: [`LEDGER.md`](LEDGER.md).
