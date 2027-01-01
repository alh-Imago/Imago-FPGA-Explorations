# The front end: from the board to your own page (Alan, 31 Dec 2026)

Scope, nothing built yet. In Alan's words the front end starts at the FPGA target, asks what is needed to build the inside, writes the Verilog into a folder, builds it if it fits and meets timing, and loads it: that is page 1. Page 2 knows what goes in and what comes out, and keeps the log; there the user says what the values mean, tests ins and outs, and gets a simple page for the design, labelled boxes and nothing fancy, to which an HTML page of their own can be hooked by the variables shown.

## Page 1: build

| step | what the user sees | from |
|---|---|---|
| 1 | which board? Which ESP32 or module is joined to it? | the MAN files, [`man/`](../../man/README.md): made |
| 2 | which lines, which protocol, which devices, which readings go where | the picker's questions and checks: made, as a file and on the command line; **the form is new** |
| 3 | does it fit? The estimate, as a share of the chip | sizes of the blocks for each chip: **to be measured** |
| 4 | which wire goes where, and what to look out for | MAN plans: made; **choosing free pins by itself is new** |
| 5 | the folder: Verilog, pin file, build script, wiring, a sketch for a test ESP32, the description | generator: made for the Kintex card with a test player; **for real lines and for the Tang new** |
| 6 | build. Stops if it does not fit or misses its timing, and says by how much | made for Vivado (`builder_v1.py`); for the Tang as in rw1 to rw4 |
| 7 | load, into SRAM only, never the flash | made for both |

An estimate is not a promise: whether it fits and meets timing is only known after step 6.

## Page 2: use

| part | state |
|---|---|
| every reading in and out, live | made for the Kintex card (`live_v3.py`); **for the Tang's USB line new** |
| name, unit, decimal places, meaning of each value | made ("Scale and meaning") |
| log: find old readings by channel, time, value | made (History) |
| send a value in, damage it, stop a line | made for the test player. With real lines the PC can not play a device: a test ESP32 does, or the device itself |
| **a simple page for this design: one labelled box for each reading, one with a button for each value that can be set** | **new** |

## Your own page

The simple page and any page of the user's use the same small way in, so the first is also the example for the second:

    GET  /values          {"boiler_pressure": {"value": 3.25, "unit": "bar", "at": "12:34:05", "ok": true}, ...}
    POST /set             {"pump_speed": 40}
    GET  /names           every name, with unit, places, meaning, in or out

The names are those given on page 2. A box on a page is then `<span data-imago="boiler_pressure"></span>`, with one line of script that comes with the folder. Changing scale or place of a value does not touch the user's page; changing its **name** does, so page 2 warns.

`ok: false` with the time of the last good reading when a line has gone quiet: a page must never show an old value as if it were new.

Setting is possible only for what the design sends out, within limits given on page 2. The way in listens on this PC only, unless opened on purpose: it can move real things.

## Where it runs

First on the PC, as a program that opens the pages, as the live page does now. The same three addresses can later be answered by an ESP32 in the small box; pages made by then need no change. That is why the way in is kept this small.

## Order of work

1. Sizes of the blocks on the Tang and on the Kintex card, measured, into `man/`. **Done 31 Dec: `python3 man/costs_v1.py`, log man-3.**
2. The generator for real lines on the Tang: from a description that says what rw4 is, a folder that passes on the board as rw4 did. **This is the proof that the front end builds something true.** Made 31 Dec, in [`front/`](../../front/README.md); passed on the board the same day.
3. Page 1 as a form on top of it. **Made 31 Dec: `python3 front/page_v1.py`**, log front-3; **on the board 1 Jan, PASS**.
4. Page 2 for the Tang; the way in; the simple page. **Made 1 Jan: `python3 front/use_v1.py`**, log front-4; **live values from the board 1 Jan**. `ok: false` now comes with `value: null`, so that a page that forgets to look at `ok` shows nothing instead of an old number. Setting waits for designs that send something out.
5. Page 3 (Alan, 1 Jan): the list of stored pages; it makes sure that the card holds the right design before a page runs. **Made 1 Jan on the PC**, log front-5. Later the same list on the ESP32, from one bundle that the PC packs: pages, names, the design's number, one multiplication and one addition for each value. That needs the card's report on a pin as well as on USB, and a decision on how the card gets its design after a power cut.
6. The Kintex card as second target, with wirefabs, S-Core and memory: its generator and page exist. It has no free pins, so its lines stay played by the PC until there is a board with pins.

What decides for wirefab or no wirefab: on the Tang the first builds get direct joins as in rw4. (Corrected 31 Dec: here it said that the smallest useful grid does not fit beside the lines. Measured, it does by size: 8 x 4 cells with 6 ends take 49 % of the Tang, the whole of rw4 21 %. Such a design has not been placed or run. 8 x 8 with 19 ends takes 87 %, too much.) The form offers S-Core, memory and splitter only where they fit.
