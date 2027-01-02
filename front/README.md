# The front end: from a form to a board

You say which card you have, which lines come in and what to read on them. The program makes a folder: Verilog, pin file, build script, wiring, a sketch for an ESP32 that plays the devices, and a program that shows every reading by its name. Then it builds, loads and tests it. Steps 2 and 3 of the [front end](../bridges/docs/SCOPE_FRONT_END_v1.md).

    cd ~/Imago-FPGA-Explorations && git pull
    python3 front/page_v1.py            opens the page in the browser; Ctrl-C ends it

**The three pages lead to each other.** Start with either `page_v1.py` (page 1) or `use_v1.py` (page 3); the other one is started when you go there, and ends with the first. While page 1 loads or tests, page 3 lets go of the card's port and then listens again. Made-up values end when page 1 loads or tests, or with "Use the card". **The card is listened to only while page 2, page 3 or a page of yours is open and in view**; a few seconds after the last one is left, its port is free. So the log stops then too, unless page 2 has the tick "Also while no page is open".

The page is for this PC only: nothing else in the network can open it, and other websites can start nothing through it. It needs only Python; to build it needs the tools of the card (for the Tang: yosys, nextpnr-himbaechel, gowin_pack; for AMD: Vivado), and says which are missing.

| step | what the page does |
|---|---|
| 1. The card | 280 cards of [`man/`](../man/README.md) to search; the ones that can not take lines say why. A card of your own: `python3 man/add_v1.py` |
| 2. The lines | Modbus or GPS, speed, module or straight, the readings. Pins and timing are chosen by itself, or by you. What can not work is said at once, beside the line |
| 3. Inside the card | may stay empty. Or: scale values into another unit in the card itself, join streams, copy a value under a second name, send values out on a wire of their own, and pick what is watched |
| 4. Wiring | which wire goes where, and what to look out for |
| 5. Build and load | makes the folder in `front/made/NAME`, builds (stops if it does not fit or misses its timing), loads, tests for 30 seconds. A design that was changed since the build can not be loaded |
| 6. What the values mean | opens page 2, with the card or with made-up values; from there page 3 |


## Page 2: what the values mean, and your own page

    python3 front/use_v1.py            every design made; the card says itself which it holds
    python3 front/use_v1.py --play     without the card: made-up values, marked as such

It opens page 3, the list of pages; from there "What the values mean" is page 2.

The card sends bare numbers. On page 2 you say once what they mean: 0 to 256 is 0 to 100 bar, show it in atmospheres. An example is worked out as you type (raw 128 = 50 bar = 49.3 atm). Page, log and your own pages all use that. The log keeps the bare numbers, so a range put right later also puts right what was logged before.

**No manual at hand?** Page 2 keeps the lowest and highest number seen from each reading, offers to put them in, and names ranges that are often used and hold them (0 to 4095, 4000 to 20000 ...). It is a help to guess: a sensor that has never been cold has not shown its lower end.

**Which units?** While a reading is open for change, a panel beside it lists the units it knows, by kind, with their names and how they compare. Press one to put it in.

**A page of your own** stands in `front/made/NAME/pages/` and needs only the names:

    <script src="/imago.js"></script>
    Boiler: <span data-imago="pressure"></span> <span data-imago="pressure.unit"></span>

Page 2 has a button that makes one to start from. `/d/NAME/values` and `/d/NAME/names` give the same to a program. A value that is not fresh is `null`, with the reason; the box shows `--`. Above or below the sensor's range it is still shown, and marked `outside`.

Only this PC can open it. With `--open` others in the network can read values, names and your pages, and change nothing. The GPS position is given out and logged only after a tick on page 2. Nothing can be set yet.

`front/made/` is not kept by git. Your meanings (`meaning.json`), pages and log stay when a design is made again, but copy them elsewhere if they matter.

## Page 3: your pages, and whether they can run

A page belongs to the design in whose folder it stands. Page 3 lists them all and says, for each:

- whether the card holds its design. Every build has a number, and the card keeps saying it;
- whether every name it asks for is in the design. A slip like `presure` is named;
- whether its values are fresh, and whether the files and the line `/imago.js` it needs are there.

If the card is empty or holds another design, "Load it into the card" (or "Build it and load it") puts that right, after asking: loading stops what runs, and the wiring must be right for the new design. **The page also watches by itself:** opened from a bookmark while the card holds something else, it shows no value and says why, and it fills by itself once its design is there. Another design may have a value of the same name; it is never given to the wrong page.

Only what stands in the HTML can be checked. Names that only a script uses: `<meta name="imago-needs" content="pressure, hours">`.

## The second way in: by blocks

On page 1 this is step 3, "Inside the card". The same as a file: a design is a list of blocks, each with its few questions and where its input comes from, and of places that are watched: [`gen_blocks_v1.py`](gen_blocks_v1.py), examples in [`blocks/`](blocks/). Plan: [`PLAN_BLOCK_ROUTE_v1.md`](../bridges/docs/PLAN_BLOCK_ROUTE_v1.md).

    python3 front/gen_blocks_v1.py list                                the blocks, and what each asks
    python3 front/gen_blocks_v1.py front/blocks/units_in_card.json     makes front/made/units_in_card

Blocks so far: Modbus line, GPS, join, split, and **scale**, which does in the card what page 2 does on the PC: 0 to 256 becomes 0 to 98.7 atm, with one multiplication and one addition. What is watched gets a name and stands on page 2 like any other value. Page 1 opens, changes, builds, loads and tests such a design. **Both examples have passed on the Tang, and so has a design put together on the page** (1 January).

**Line out** (`nmea_out`): chosen values leave the card as text on one more wire, for a plotter, a logger or another controller:

    $PSNS,0,4656*HH        number 0 is the first value chosen, here pressure in 1/100 atm: 46.56. HH is the check sum

The number goes without its decimal point; `WIRING.txt` and page 1 say what each one is. Each value is sent when it comes in, or only every so many ms; if the line is too slow for all, the newest goes. It never holds up the rest of the design. **The ESP32 that plays the devices also listens to this wire** (its IO23), and the test compares every sentence with what came in on the lines. That works with one Modbus line, a GPS, or both if the GPS has the speed of the line out. 3.3 V only: NMEA instruments on a boat want a level changer. `$PSNS` is our own sentence, not one that a chart plotter knows. Example: `blocks/line_out.json`, **PASS on the Tang, 1 January**.

**Servo** (`servo`): a value turns a servo. The card makes the pulse itself, one every 20 ms, on one pin. You say which value, its range, how far it may turn (the stops), and what it does when no value comes: go to a place, stay, or go loose. Before the first value it is loose. The ESP32 measures the pulse on its IO27, and the test compares its width with what came in. The servo's red wire goes to 5 V, never to 3.3 V or a signal pin; join the grounds. Example: `blocks/servo_joystick.json`, **PASS on the Tang, 2 January**. A real servo then followed the stick. **Give the servo its own 5 V**: on the ESP32's 5V pin it made the ESP32 start anew about once a second; with its own supply, grounds joined, it ran steadily. There were stray edges on the wire, from where is not known; the sketch leaves them out and says how many.

**A servo whose real place comes back** (`joint`; on page 1 a servo with "Its real place comes back as"): a second value says where the arm is, from a potentiometer on its shaft for instance. It starts from where the arm is, glides no faster than you allow, and if the two are too far apart for too long it raises an alarm and lets go. It takes hold again when the place asked for and the arm meet. The alarm is a value like any other, and a page with wanted, actual and the last 30 seconds is made with the design: `pages/arm.html`. Example: `blocks/servo_feedback.json`, where the potentiometer may also be turned by hand to play the servo.

**A real joystick or potentiometer on the ESP32:** a reading with `"esp": "IO34"` is not made up by the sketch; it is the voltage on that pin, 0 to 4095. Feed the stick from 3.3 V, not 5 V. Pins: IO32 to IO36 and IO39, written in the description, not yet asked on page 1.

**Further interfaces** (old PIC kit, I2C, pulses, ...) and how each would be tested: [`SCOPE_INTERFACES_v1.md`](../bridges/docs/SCOPE_INTERFACES_v1.md).

## By hand

Without the page, the same:

    python3 front/gen_lines_v2.py front/designs/two_lines.json      makes front/made/two_lines
    bash front/made/two_lines/build.sh                              builds
    bash front/made/two_lines/run.sh                                loads, tests for 30 seconds
    python3 front/made/two_lines/watch_v2.py                        live view

**Which cards.** 80 can take lines: 29 have been built and placed with the open tools, 44 are written for Vivado or Quartus and not built, 5 chips are too small, 2 have pins for a straight device only. The list: [`CARDS.md`](CARDS.md). **On a real board only the Tang Nano 20K has run**: `two_lines`, from page to live values, PASS on 1 January. Most other cards are described from published files: compare the pins with the card's papers before you wire.

**What goes in:** one or two lines, each either Modbus RTU (the board asks) or a GPS (one of them). No wirefab, no S-Core. Only a design by blocks can send values out. Log: [`LEDGER.md`](LEDGER.md).

| design | what |
|---|---|
| `designs/two_lines.json` | what build rw4 is: four Modbus units and a GPS. Same wires, and the sketch of rw4 can stay in the ESP32 |
| `designs/boiler_room.json` | one line at 9600 baud, three readings of one unit and one of another; the generator picks the pins |
| `designs/two_modbus.json` | two Modbus lines of different speed |

## The description

```json
{ "name": "boiler_room", "board": "tang-nano-20k",
  "lines": [
    { "name": "boiler", "protocol": "modbus", "baud": 9600,
      "readings": [
        { "name": "pressure", "address": 1, "function": 3, "register": 0, "places": 2, "unit": "bar" } ] } ] }
```

| | what | if left out |
|---|---|---|
| `protocol` | `modbus` or `gps` | has to be there |
| `baud` | Modbus 2400 to 115200, GPS 4800 to 115200; 8 data bits, no parity, 1 stop bit | 19200; GPS 9600 |
| `through` | `module` (RS-485 or GPS module) or `straight` (wires to a 3.3 V device) | `module` |
| `pins` | `in`, `out`, `talk` | free pins of the board, those that have worked before first |
| `every_ms`, `late_ms` | a question every so often; how long an answer may take | worked out from the speed; at least 100 and 60 |
| `address` | the unit, 1 to 16 | has to be there |
| `function`, `register`, `registers` | 3 or 4; counted from 0; 1 or 2 | 3; has to be there; 1 |
| `places`, `unit`, `signed` | how it is shown. Changing these needs no new build | 0, none, true |

One `every_ms` is one question: with four readings each comes round every fourth time.

It refuses what can not work and says why, all of it at once: pins that are taken or carry a supply, questions faster than the line, the same reading twice, a word it does not know. The size is an estimate, the build decides.

## What a design tells the PC

Every byte on the lines, and what the board made of them. `watch_v2.py` works the readings out again from the bytes and compares. A reading that has not come for a while is shown as `OLD`, with its age. If a Modbus unit answers with a refusal ("no such register"), it says so. The board also says which design it holds, so an old bitstream is noticed. The GPS position is hidden unless `--show` is given.

## Limits worth knowing

- **Unit addresses above 16** are not taken: the reader keeps four bits of the address. Values of more than 24 bits are refused, not cut. No floating point registers yet.
- **Devices with parity** (8E1 is the Modbus standard's own default) can not be read yet.
- A fast GPS (over 9600 baud) needs a faster report to the PC, 1,000,000 baud. That is simulated, not tried on the board; the program says so when it happens.

- **Loading** goes into the chip's working memory and is gone without power, except on cards loaded with `iceprog` (iCEBreaker and its kin): there it replaces what the card holds, and the page wants a tick first.
- **An ESP32 that plays the devices needs the sketch of the same design** (`front/made/NAME/esp32/NAME_player/`). With that of another design the card asks and nobody answers.
- **Straight lines only.** A sensor whose curve bends (many temperature probes) would need a table of points: not made.

Tests: `python3 front/tests/test_front_v2.py 14 --build` (half an hour), `python3 front/tests/test_page_v1.py --browser`, `python3 front/tests/test_use_v1.py --browser`, `python3 front/tests/test_list_v1.py --browser`, `python3 front/tests/test_blocks_v1.py 14 --build`, `python3 front/tests/test_out_v1.py 14 --build` (the line out), `python3 front/tests/sweep_v1.py` (every card, half an hour).
