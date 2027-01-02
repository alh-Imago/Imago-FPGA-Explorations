# Log of the front end

### front-1 (31 Dec 2026): from a description of real lines to a folder that builds, for the Tang

Alan: start with the generator. Step 2 of `bridges/docs/SCOPE_FRONT_END_v1.md`; its proof is that a description of what build rw4 is gives a design that passes on the board as rw4 did. **On the board: front-2.**

- **`gen_lines_v1.py`** makes the folder from one or two lines, Modbus or GPS. Pins, wiring and pin file come from `man/`, the size from the measured blocks. Pins can be left to it.
- **`rtl/wf_modbus_poll_v1.v`** is the Modbus half of `rw4_top_v1.v` as a block of its own, with units, registers and timing as parameters. New in it: a unit can give several readings, because a word carries the channel of the reading asked for, not of the unit.
- **`rtl/wf_modbus_rx_v3.v`**: v2 counted the silence after a frame in 16 bits, 2.4 ms at 27 MHz. That is too short below 14,400 baud, so v2 could not have been used at 9600. Now 24 bits. No build so far was wrong by it: all ran at 19200 or faster.
- **`rtl/wf_report_v1.v`**: one report for every design, with the number of the line and of the design.
- **The ESP32's sketch** is written along. The first form stood still while it answered, as rw4's does; with two Modbus lines the slow one then held up the fast one. Now nothing waits.

Simulated: six designs, each with its own sketch and the watching program; rw4's own two judges and rw4's own sketch on the design made from rw4's description (they agree); wires off, changed over, disturbed; seven planted faults, all noticed; 24 bad descriptions, all refused. All six placed for the Tang, 48 to 87 MHz where 27 are needed; the size estimate was 2 % below to 9 % above. `tests/RESULT_2026-12-31.txt`.

**Two slips of mine on the way.** I took a waiting time of the SD card in xmem4 (1000000) for a speed of the USB line and called 1,000,000 baud proved on the Tang. It is not. The report runs at 115200 as in rw1 to rw4, and faster only when a GPS above 9600 baud needs it; then the program says that this has not been tried. And the judge called a good answer "not taken" when a disturbance came right before it, which nobody can tell from a damaged one.

Not in it: parity, unit addresses above 16, floating point registers, other protocols on real lines, more than two lines, sending values out, wirefab, S-Core.

### front-2 (31 Dec 2026): on the board, PASS

Alan made, built, loaded and ran `designs/two_lines.json` on his PC: 300 asked, 240 good, 30 refused, 30 silent, 236 good GPS sentences, nothing not right (`tests/RESULT_board_2026-12-31.txt`). Same Modbus counts as rw4 made by hand; same size and speed as placed here. With that the proof asked for in the scope is given: from a description to a design that runs. The other designs have not been on the board.

### front-3 (31 Dec 2026): page 1, and the generator for other cards

Alan: "start on the first page". Step 3 of the scope. **Not yet used on Alan's PC, nothing of it on a board.**

- **`page_v1.py`, `page_v1.html`**: card, lines, wiring, build and load in one page, served on 127.0.0.1 only. It is a face on the generator and holds no rules of its own: every remark comes from the generator, so page and command line say the same.
- **`gen_lines_v2.py`** takes every card of the MAN files with a clock, a light, a serial line and pins to wire at 3.3 V. For the Tang it writes the same logic as v1 (compared line by line for the three example designs). A clock above 30 MHz is halved. The number of the design no longer changes with names.
- **`watch_v2.py`** finds the port by the card's USB number and name.

Tried: the page by its addresses and in Chrome, with a real build for the Tang and a stand-in for the loader (`tests/test_page_v1.py`, PASS). Simulated at 12 (halved to 6 with two lines), 50 and 100 MHz besides the Tang's 27. Two designs made for 80 cards: 29 cards built and placed with both, 44 written for Vivado or Quartus and **not built**, 5 too small, 2 without enough pins (`CARDS.md`). For Lattice the last step, packing, was played by a stand-in: the tools are not here.

**What the sweep found, and is right now:**
- A halved clock, or one from an ordinary pin, did not get onto the clock net of Gowin chips by itself; the placer refused it for hold time. Now it goes through a clock buffer. On the Tang Mega 138K the open tools offer none: that card is refused.
- On GW1N-4 and GW5A-25 the open tools have no small memories. They become registers there, and a line takes 4,600 cells where 2,450 are usual. The estimate said "should fit" for a chip where it does not; now it says that it does not know.
- iCE40 UltraPlus (iCEBreaker) reached 11.85 MHz with two lines where 12 are needed. There two lines now run at half the clock.

One slip in the page found by its test: a refused serial port still left a folder behind.

### front-4 (1 Jan 2027): page 2, what the values mean, and the way in for pages of the user's own

Alan: a sensor sends 0 to 256 and means 0 to 100 bar, and the user wants atmospheres. In the page or in the card? And do Modbus values go onto CAN as they are? Agreed: the meaning is written down once; the page works it out for people; the card will do it where something in the card needs the real value (CAN, limits). And: "the designer just needs to provide the variable that the user can use to design their own page".

- **`units_v1.py`**: the sums, with exact fractions. Every meaning is a range against a range, or the worth of one count, and comes down to one multiplication and one addition. That is what the card will need. 15 kinds of unit.
- **`use_v1.py`, `use_v1.html`, `imago_v1.js`**: page 2, `/values`, `/names`, a plain page of labelled boxes, pages of the user's in `pages/`, the log. Numbers are taken only from a card that names our design.
- **Decided:** the card keeps sending raw numbers and the log keeps raw numbers. An old value is `null`, not just marked. Outside the sensor's range a value is still given and marked: too much pressure is the last thing to hide.
- **If a reading is renamed on page 1**, its meaning goes along, and page 2 says which name the user's pages must change.

Tried with a card played on a serial line, with the output of the simulated `two_lines` design, and in Chrome (`tests/test_use_v1.py`, PASS). **Not yet with a real board.** Not tried: a second program on the same port is refused (the test runs as root, which may always open it).

`gen_lines_v2.py` and `page_v1.py` changed in place, neither having been on a board: making a design again keeps `meaning.json`, and the folder gets page 2 with it; page 1 starts page 2 and ends it before loading or testing. What is written for the FPGA did not change. Mended on page 1: an error when a design was opened while another was still being checked.

**Next:** the scaling block for the card, tested to agree with `units_v1.py`; then CAN as an output, with its own scale, place in the message and limits.

### front-5 (1 Jan 2027): page 3, the pages and whether the card holds their design

Alan: the page listing "would have to load the page and ensure the tang, or users card has the correct design on before running properly"; for now on the PC.

- **`use_v1.py`** now knows every design in `front/made`, not one. One reader listens to the card, takes the design's number from it, and gives the words only to the design with that number. Pages are at `/pages/NAME/`, values at `/d/NAME/values`; `/values` is that of the card. **Page 2 moved from `/` to `/d/NAME`**, and a page made before works unchanged, at a new address.
- **`list_v1.html`**: page 3. **`pagecheck_v1.py`**: what a page asks for, held against the design: names, parts such as `.unit`, missing files, the missing line of `imago.js`, fixed addresses that would not move with the page.
- **The guard is in the page as well as in the list**, so a bookmark can not get round it: `imago.js` knows from the page's address which design it belongs to, and says at the foot of the page why nothing is shown.
- **Loading from page 3** asks first, lets the serial port go, runs the folder's `load.sh`, and listens again.

Tried with a played card that changes what it holds and a stand-in for the loader (`tests/test_list_v1.py`, PASS). **Not yet with a real board.**

**What the check can not see:** whether the wires are right for the design that is loaded. It asks, no more.

**For the ESP32, open:** the card reports over USB only, so the generator must also put the report on a pin. After a power cut the card is empty, since we load working memory only: its own flash, or an ESP32 that loads it. Whether an ESP32 can load the Tang has not been looked at.

### front-6 (1 Jan 2027): the pages lead to each other

Alan, trying page 3: there is no way from it to page 1, where a design is built and loaded. Right: page 1 knew the others, not the other way round.

- Page 3 has "Build it" or "Change or build it" on every design, and "make a new design"; page 2 leads to page 1 with its design in the form; page 1 leads to page 3.
- **`pair_v1.py`**: the two programs find each other, whichever was started first, by a note in the temporary folder that only this user can read. The other one is started if it does not run.
- **Changed: loading or testing on page 1 no longer ends pages 2 and 3.** They let go of the port, say why, and take it back.

`tests/test_list_v1.py` goes the whole round, with loading and testing on page 1 while page 3 has the port: PASS, with a played card. Not yet with a real board.

### front-7 (1 Jan 2027): the card is let go when no page is open; a restarted card is noticed

Alan, on the real card: page 3 should release the card when one leaves it; and after he had restarted the card, with page 1 saying that it was not loaded, page 3 still went on as if it were there.

- **Listening only while somebody looks.** Five seconds after the last page asked for values the port is closed. A page that is not in view does not ask. The price: the log has gaps then. Who wants it without gaps ticks "Also while no page is open" on page 2.
- **A dead line.** After a restart the card's port can come back under the same name. The program looked only at the name, so it could keep the old, cut line for ever. That was found by reading the code and made to happen in the test; whether it is what Alan saw is likely, not proved. Now a line that says it has something and has nothing is dropped, and after 8 s of silence the port is opened afresh.

### front-8 (1 Jan 2027): first time on the real card, and what it showed

Alan built, loaded and tested `boiler_room` from page 1 on the Tang (id 1B00DC94). **The card runs: it was recognised by its number and asked 301 times in 30 s, as designed. No answer came, so the test failed.** His ESP32 was there but counted no request. The likely cause is its sketch, that of `two_lines` (19200 baud; `boiler_room` asks at 9600); the wires are the same for both. To be confirmed with the right sketch. The generator makes that sketch, but neither the page nor the test said that it is needed. Now both do.

His picture of page 3 showed made-up values, 268 s old, under "looking for the card". Two faults:

- **Made-up values stayed on** after "Try it without the card", and nothing on pages 2 and 3 could end them. So front-7 was partly the wrong cure for what he described: page 3 was not using the card at all. Now there is a button, and loading or testing on page 1 ends them.
- **The listening had died.** A port that goes while it is being opened gives a kind of error that the program did not catch. Made to happen in the test with a port that is none; what his terminal said has not been seen.

Also mended: two starts of page 1 in quick succession could make two programs.

### front-9 (1 Jan 2027): page 3 could not load; it listened at the wrong one of the Tang's two ports

Alan's pictures: page 3 found nothing on `/dev/ttyUSB1`, while page 1 had the card on `/dev/ttyUSB2`; no design there had a button to load it.

- **The wrong port.** The Tang shows two ports: the first loads it, the second talks. After 8 s of silence page 3 went on to "another port", and that was the first one, where nothing is ever to be heard. Made by front-7. Now one port for each card, the last. At that moment the card was most likely empty too: it had been restarted and no design was built.
- **`two_lines` "how its card is loaded is not known"** was wrong: the folder is of version 1, which had no `load.sh`. Making it again puts that right, and page 3 now says "Build it and load it".
- **`boiler_room` "not built"**, though it had run half an hour before. Not explained for certain: every build deletes the old result first, so a build that was stopped leaves none.
- **One button for both.** "Build it and load it" asks first, builds and loads on page 1, where one sees it, and comes back to page 3. A card that keeps what is loaded stops before loading, for its tick.

Tested with a stand-in for build and loader. Not yet on the card.

### front-10 (1 Jan 2027): the order with an ESP32

Alan: the ESP32 must be programmed too, and before the wiring. Right: an old sketch or an old design may drive the pins that are wired now. Page 1 (step 3) and the folder's README now give the order: sketch, wires, card alone and loaded, then the ESP32.

### front-11 (1 Jan 2027): from page 1 to a live page on the real card, PASS

Alan, `two_lines` on the Tang, the ESP32 playing the devices, id 3F87E9C1:

    meters: asked 300 times: 240 good answers, 30 refused, 30 without an answer; 0 stray bytes
        from the end of a request to its good answer: 7.6 to 10.7 ms
    gps: 237 good sentences, 3 refused; 27 fixes
    two_lines PASS

The refused and silent ones are those the sketch spoils on purpose. His picture of the page shows all ten values (the position is hidden), without the note "made-up values". So this is now proven on the card: page 1 (build, load, test), finding the port, the card known by its number, values by name to a page. Not seen yet on the card: a meaning with range and unit on page 2, the log, loading from page 3, `boiler_room` with its own sketch. The GPS date and time on the page are those of the sketch.

Next, as a plan to correct: [the second way in, by blocks](../bridges/docs/PLAN_BLOCK_ROUTE_v1.md).

### front-12 (1 Jan 2027): a meaning on the real card; the range seen so far; what "not right" was

Alan gave `unit_1` a made-up range on the real card (0 to 10 is 0 to 5000 atm): raw -1256 came out as -628000 atm, marked as outside. That is right. His idea from it: **a seen range**, so that a user can estimate better.

- **Seen so far:** lowest and highest raw number of each reading, kept in `seen.json`, with the count and since when; not for made-up values nor the GPS. The editor can put it in, offers ranges often used that hold it, and can forget it and begin anew.
- **"10 not right"** stood in his picture, where the test had 0. Not explained. A replay of the simulated design through the program gave 0 in 28 s, and starting at any report gave 0. One fault found: that count was never set back when the program began to listen anew, while the counts beside it were; so the 10 may be from an earlier moment, such as plugging in the ESP32. Now both begin together, and page 2 lists what was not right, with its time.

### front-13 (1 Jan 2027): "not right": old bytes at the start of listening, not the card

Alan's list on page 2: 8 things, all at 12:17:15, in the second in which it began to listen (679 questions asked at 10 a second, seen at about 12:18:20). `unit_1` after `unit_2`, GPS words without their text: a piece of the stream is missing. The card did not say that it had lost reports.

- **Likely cause:** while nobody listens, the USB chip on the card keeps the last bytes and hands them out first when the port is opened. What follows does not join on to them. Played on the simulated stream this gives the same kinds of complaint, mostly 1 to 7. Now everything from the first 0.8 s is thrown away. To be confirmed on the card.
- **Found on the way:** if bytes were missing in the middle of a request, the checker never found its place again and called everything after it wrong (over 120 in 14 s of stream). Now it says so once and looks for the next whole request.

Alan, before this had reached him: leaving page 2 and coming back gives the error, each time at the start ("unit_3 asked after unit_4", 12:28:35). That fits the cause above; the cure is still to be seen on the card.

### front-14 (1 Jan 2027): the units beside the box

Alan: one has to know what the units are; a reminder panel next to the box where the range is filled in. Made: 15 kinds, each unit with its name and what it is in the first of its kind, a search, and pressing one puts it in. On a narrow screen it is inside the box.

### front-15 (1 Jan 2027): the second way in, by blocks: data sheets and generator

Alan: by the finished block; the Tang first; what does not fit goes to the Kintex, with the place of the tools stored and another kind of test; ready-made S-Cores to choose from. Steps 1 and 2 of [the plan](../bridges/docs/PLAN_BLOCK_ROUTE_v1.md), made while he was out.

- **`block_sheets.json`**: what each block is, asks, takes, and has passed. **`gen_blocks_v1.py`**: description -> checks -> the inside in Verilog. Lines, pins, wiring, sketch, build and load stay with `gen_lines_v2.py`.
- It follows every name through the joins. Refused: circles, one name twice at a join, a unit that does not fit, a number that does not fit 24 bits, a time to be scaled, too much to watch for the USB line, and more; 18 such cases are tested.
- **New parts:** `wf_fork_v1` (one output, several takers), `wf_join_v1` (2 to 8), `wf_scale_v1`, `wf_taps_v1` (listening without holding up), `wf_report_v2` (v1 and a line V for a watch). Taken over: line blocks, splitter (`wfstk4`), queue (`wfstk1`).
- **The scale** works bit by bit, so that it needs no multiplier of the chip: 670 logic cells on the Tang for one name, 734 for sixteen. 9,000 numbers by 205 meanings as by the exact sums of `units_v1.py`. First made with 24 bits for the slope: large results were one step off now and then; with 32 they are not.

| design | what | Tang |
|---|---|---|
| `two_lines_blocks` | `two_lines` in blocks. In simulation it passes the same test | 4,672 LUT4 (22 %), 86.6 MHz |
| `units_in_card` | pressure in atm, temperature in °F, speed in km/h, worked out in the card; one of them under two names | 6,196 LUT4 (29 %), 60.6 MHz |

For both the ESP32 needs no other sketch than that of `two_lines`: same pins, same units.

The test also found that page 2 rounded an exact half to the even number and the card upwards; now both go upwards.

**Not made:** a line out, the page for blocks, the trial in simulation from the page, everything for the Kintex. **Not on a board:** all of it.

### front-16 (1 Jan 2027): designs made of blocks on the real card, both PASS

Alan, Tang Nano 20K, the ESP32 with the sketch of `two_lines`, 30 s each:

| design | id | built on his PC | meters (300 asked) | gps | |
|---|---|---|---|---|---|
| `two_lines_blocks` | D7C721A2 | 4,672 LUT4, 86.63 MHz | 240 good, 30 refused, 30 silent | 237 good, 3 refused | PASS |
| `units_in_card` | D341BBD4 | 6,196 LUT4, 60.58 MHz | 240 good, 30 refused, 30 silent | 237 good, 3 refused | PASS |

The first has the counts of `two_lines` (front-11); sizes and clocks are those found here. **The sums done in the card, read from his picture of page 2:** raw -803 gave 29.53 atm (exact 29.534), raw 308 gave 87.4 F (87.44), 12.150 kn gave 22.5 km/h (22.50); the copy under a further name had the same number. That is one reading of each, by eye; the many are in the simulation. Nothing "not right" stood on page 2 after 245 questions, just after it had begun to listen: the cure of front-13 holds so far.

So fork aside, which neither design uses, all parts of the block route have now run on a board: join, scale, split with a fixed table, taps, report v2.

### front-17 (1 Jan 2027): the blocks on the page

Step 4 of the plan, as a list. No page of its own: page 1 has a new step, **3. Inside the card**. Left empty, a design is what it was; with a block in it, it is described by blocks. So there is one way in, and it goes as deep as the user wants.

- Scale (range or worth of one count, unit, unit given out, decimal places, new name; what it does is said in numbers by the generator: "raw 128 = 50 bar = 49.3 atm"), join, copy (the splitter). Each says where it takes from; only what comes in there is offered.
- **Watch:** for each block what comes out can be watched, all of it or picked values, each with its name for page 2. The picking is done in the card, so what is not wanted does not take room on the USB line (`"only"` in the description). Seen on Alan's page 2: everything that passed stood there a second time.
- A reading, line or block that gets another name keeps its ties.
- `units_in_card`, opened on the page and made again, is the same chip (D341BBD4) with the same names.

Tried in Chrome, with designs made, not built, for the new kind. Not yet on a board: a design with picked values.

**A join of 3 was five times too big.** Placing a design with one (`forked`, in the test) failed: 21,668 logic cells where the estimate said 6,489. "Whose turn is next" was written with a remainder, which is nothing for 2, 4 and 8 streams, and a divider for 3, 5, 6 and 7. Only 2, 4 and 8 had been measured. `wf_join_v2` does without: 6,512 cells, 65.5 MHz; the estimate now says 6,520. `wf_join_v1`, which has run on the board with 2 streams, stays for those, so the two designs that passed are still the same chips. All of 2 to 8 are now measured and on the bench. Picked values: simulated and placed, in the same design.

Alan, first to use step 3: after a new name was typed for a scaled value, the list of what is watched still showed the old one. The design was right, the picture was not. Mended.

### front-18 (1 Jan 2027): a design put together on the page, on the real card, PASS

Alan, without touching a file: `two_lines` opened on page 1, renamed `my_blocks`, a scale added in step 3, one value picked to watch; built, loaded and tested from the page (id 498E10DA). Meters 240 good, 30 refused, 30 silent of 301 asked; GPS 237 good, 3 refused; nothing not right. His picture of page 2 shows one value more than the lines give, `pressure`: raw -113 gave 46.56 atm (exact 46.558). So the picking of values in the card has run on the board too.

### front-19 (1 Jan 2027): a line out, NMEA text on a wire of its own; not on a board yet

Until now a design could only tell the PC. The new block `nmea_out` sends chosen values out of the card on one more wire: `$PSNS,number,value*check`. It takes from any block, asks for the speed, which values, a pin, and if wanted "each only every so many ms".

- **Made of what has run:** the text maker is `wf_nmea_tx_v1`, which sent its sentences over a real wire on 31 December (build rw1), unchanged. New is `wf_newest_v1` in front of it: of each value the newest waits until the line has room, so a slow line never holds up the rest. Its numbers are its own (0 for the first value chosen), because two values may share a channel, and the old sentence had room for the channel only.
- **The ESP32 listens as well** (sketch version 2, IO23) and hands every sentence to the PC. `watch_v2.py` works out from the bytes on the lines what it should have said. The GPS text and this wire use the two sides of one serial port, so both must have the same speed; with two Modbus lines no port is left. Then the design is still made, and the wiring and the test say that nobody listens.
- Page 1, step 3: "Add a line out". The position is sent only if it is ticked.
- `front/tests/bench_v1.py`: the simulation taken out of `test_blocks_v1.py`, for both tests.

| simulated, 14 s each, the ESP32 sketch listening | right | wrong |
|---|---|---|
| `blocks/line_out.json`: pressure in atm, temperature in °F, two bare readings, speed in km/h | 120 | 0 |
| the same, the ESP32's clock 1.5 % off, both ways | 120 each | 0 |
| a line straight into a line out, no blocks between | 111 | 0 |
| each value every 2 s | 33 | 0 |
| more than 4800 baud can carry | 284 | 0 |
| a line out beside another block | 120 | 0 |
| a GPS alone | 60 | 0 |

Six planted faults are all noticed (wrong factor, values changed over, a value that sticks, wrong check sum, a lost minus, the wire off). Placed for the Tang: `line_out` 6,629 LUT4 (31 %), 61.4 MHz.

**A fault of front-15 found on the way.** A Modbus register marked "never below 0" was worked out wrongly in the card when it held more than 32,767: the line hands on 16 bits with sign, page 2 puts that right on the PC, and the scale in the card did not. Now the blocks get such a register without sign. No design that ran on the board had one; those are the same chips as before (D7C721A2, D341BBD4). Simulated over the upper half of the range.

Also seen: placing a small design with the open tools took over 4 minutes here in one case, nearly all of it on one clock-like net. The page's test now waits longer.

**Next interfaces:** [`SCOPE_INTERFACES_v1.md`](../bridges/docs/SCOPE_INTERFACES_v1.md), written today: async serial for old PIC kit, I2C, pulses, 1-Wire and others, each with who plays it in the test.

### front-20 (1 Jan 2027): the line out on the real card, PASS

Alan, Tang Nano 20K, `line_out` (id E6130AB5), the ESP32 playing the devices and listening on IO23, 30 s: meters 240 good, 30 refused, 30 silent of 300 asked; GPS 237 good, 3 refused; **270 sentences heard with the right value, 0 wrong, 0 damaged**. That is one for each of the 240 good answers and the 30 speed readings: none lost. So values worked out in the card have left it on a wire of their own for the first time, and pin 76 of the Tang and sketch version 2 have run. Corrects "not on a board yet" of front-19.

The first run was without the new wire, by oversight; what the test said then was not recorded. With the wire on it passed.

**Next, from Alan:** a robot control system as the use for all these interfaces: sensors in, signals out to control, at first with the ESP32 as the robot. His ESP32 kit (SunFounder ESP32 Starter Kit, by its web pages) has a servo, a joystick and a potentiometer. Proposed, nothing built: a servo block, the joystick moving the servo through the Tang, then the loop closed with the potentiometer, with a control and a safety block.

### front-21 (1 Jan 2027): a servo, moved by a joystick; not on a board yet

First step of the robot idea: signals out that control something. New block `servo` (`wf_servo_v1`): a value becomes a pulse on one pin, every 20 ms. With end stops; loose before the first value; and when no value comes for `quiet_ms` it goes to a place, stays, or goes loose. The width changes only between pulses, and the block holds nothing up.

- **A reading can be real:** `"esp": "IO34"` in a Modbus reading makes the ESP32 send the voltage on that pin in place of made-up numbers. So the kit's joystick, and later a potentiometer on the servo's shaft, come in over the wires that are there.
- **The ESP32 measures the pulse** (sketch version 3, IO27, a second servo IO26): the middle one of five, ten times a second. `watch_v2.py` compares it with what came in, within 12 us, about one degree.
- Page 1, step 3: "Add a servo". Which pin of the ESP32 a stick hangs on is so far only in the description.

`blocks/servo_joystick.json`: stick 0 to 4095 -> 0 to 180 degrees -> servo, stops at 10 and 170, to 90 when nothing comes for a second. The stick is asked 20 times a second.

| simulated, 14 s each, the sketch with a stick that moves | measured right | wrong |
|---|---|---|
| `servo_joystick` | 136 | 0 |
| the other way round; straight from the stick; going loose; holding | 136 each | 0 |
| two servos and a line out beside them | 135 and 136 | 0 |
| the line off for 3.1 s: to its place | 115, and 21 at its place | 0 |
| the same, loose | 115, and 21 without a pulse | 0 |

The answers left out and damaged on purpose, one in five together, do not disturb it. Six planted faults are noticed, among them a missing stop and a servo that goes on though no value comes. Placed for the Tang: 3,817 LUT4 (18 %), 137 MHz. The chips that passed before are unchanged (D7C721A2, D341BBD4, E6130AB5).

Found by the page's test and mended: page 1 stumbled over a servo's `of`, which is one name and not a list as in a scale.

**Limits:** there is no speed limit yet: the servo jumps as fast as it can. No loop is closed: the card does not know whether the servo really went there.

### front-22 (2 Jan 2027): `servo_joystick` on the real card, first run: the stick comes in; the pulse was not compared

Alan, Tang Nano 20K, id BA2EC7AF, 30 s: 601 asked, 481 good answers, 60 refused, 60 silent, as the sketch means it; no stray bytes. So the sketch with the real joystick runs, and the card reads it 20 times a second. **The servo's pulse is not confirmed:** the PC heard no text at all from the ESP32, though its port was open. The cause is not known; another program reading the same port (the Serial Monitor of the Arduino IDE) would do that. The test said FAIL for the sketch's own damaged and missing answers, which misled.

Mended in `watch_v2.py`: if the ESP32's port is open and silent, it says so first, names the programs that also have the port open, and does not count the intended faults against the line. Tried with two made-up ports, one silent, one talking.

### front-23 (2 Jan 2027): `servo_joystick`, two more runs: the ESP32 is heard, the pulse it measures is mostly wrong; open

Alan, same card and design. The stick is read as before (480 and 481 good). Run 2: 12 pulses right, 287 wrong, about 5,100 to 5,300 us where 1,360 to 1,384 belong; he had doubts about the slot of IO27. Run 3, after that was looked at: 12 right, 284 wrong, 5,147 to 5,516 where 1,406 belong; but ten of the right ones in a row at 2,387 to 2,392, which is the upper stop. The card's block can not make more than 2,389 us by its design. Cause not known. New: `watch_v2.py servo`, which shows what came in, what the pulse should be and what is measured, side by side.

### front-24 (2 Jan 2027): the long pulses were most likely noise counted by my sketch, not the card's pulse

Alan's side-by-side view: pulses always 20.00 ms apart, as the card makes them, but 4,780 to 5,410 us wide at rest where 1,421 belong; with the stick held at its end 2,388 to 2,390 us, exactly right, for two seconds, then about 5,070 again. So the start of each pulse was seen rightly and its end not.

Sketch version 3 took a width at **every** edge at which the line was low, not only at the first after a rise. Whatever shakes the line up to 5 ms after the start then makes the width about 5 ms, whatever the true one is. Played in simulation (edges on the line until 5 ms after the start), the old sketch gives 4,670 to 5,030 us, 20,000 apart: his picture. Sketch version 4 takes one width for each rise, a new rise only 8 ms after the last pulse, and nothing under 300 us; with the same noise it measures 36 of 36 right and counts the stray edges. **Likely source of the noise: a servo's motor, which runs after each pulse; whether a servo was connected is not confirmed.** Not yet run on the board.

### front-25 (2 Jan 2027): a joystick moves the servo signal through the Tang, on the real card: PASS

Alan, Tang Nano 20K, `servo_joystick` (id BA2EC7AF, the same build as in front-22 to 24), sketch version 4, 30 s: stick 480 good, 60 refused, 61 silent of 602 asked; **pulse measured 300 times, 300 right, 609 to 2,390 us** (the stops are 611 and 2,389), 0 wrong. 5,010 stray edges were left out, about three for each pulse: so there is noise on the wire, as supposed in front-24, and the card's pulse was right all along. Corrects the open question of front-23. First signal out of a design that is meant to move something. Whether the servo was on the wire and followed the stick, Alan has not said yet. The safe place (pull the line) has not been tried on the board.

### front-26 (2 Jan 2027): correction: no servo was connected; the noise is not a motor's

Alan: the servo has not been plugged in yet. So the supposition of front-24, that a servo's motor makes the stray edges, is wrong; they were there without one, about three for each pulse. The measuring fault and its cure stand (300 of 300 right in front-25), and the picture could be played in simulation, but **where the edges come from is not known**. Not examined: the signal wires beside it, the ground between the boards, a slow or ringing edge. To look at again with the servo on, which may add noise of its own. What has passed is the signal for a servo, not a servo that moves.

### front-27 (2 Jan 2027): a real servo follows the joystick through the Tang

Alan, 01:02, with the kit's servo plugged in: it follows the joystick and goes back when the stick is let go (the stick springs to its middle, and the servo with it). Seen by eye; no test run with the servo on was sent, so nothing is known yet of noise with the motor running, and the safe place (line pulled) has not been tried. First time a design of this front end has moved something.

### front-28 (2 Jan 2027): the test with the servo on: the pulse stays right, the ESP32 seems to start anew about once a second

Alan, same card, the servo on the ESP32's 5 V pin, no wire removed, 30 s: 601 asked, 290 good, 32 refused, **279 without an answer** (60 are meant), 38 stray bytes; pulse 193 times right, 0 wrong. So a motor beside it does not spoil the pulse, nor the measuring.

What the numbers say: the sketch damages its 10th, 20th ... answer since it started. 32 damaged ones in 30 s, 64 % of the pulse reports and about 60 % of the good answers fit an ESP32 that starts anew about once a second and is away for a third of the time. Likely reason: the servo pulls its 5 V down. Not proved: the test did not look for it. Now it does: `watch_v2.py` counts the ESP32's start messages and says so, with its own word for low voltage if it gives one. The Tang held the servo through the gaps, because they are shorter than `quiet_ms`.

### front-29 (2 Jan 2027): joystick, Tang and a real servo with its own 5 V: PASS

Alan, 10:23, `servo_joystick` (BA2EC7AF), the servo now fed from a second ESP32 board (Freenove WROVER) used only as a 5 V socket, all grounds joined. 30 s: 601 asked, 480 good, 60 refused, 60 silent, 0 stray bytes; pulse 300 times right, 609 to 2,390 us, 0 wrong; the ESP32 did not start anew. With the servo on the ESP32's own 5 V (front-28) it was 290 good and 279 silent. So the supply was the reason, as supposed there.

The stray edges are gone too: 5,010 in front-25, now no more than 20, or the test would say so. What changed is the supply with its ground wire, and wires put in anew; which of them did it is not known. Still open: the safe place on the board (line pulled).

### front-30 (2 Jan 2027): correction to front-29: the servo did not move

Alan, 10:26: no movement of the servo at all with the new supply. I had written "a real servo running" from the test alone; the test sees the pulse on the wire to the ESP32, not the servo. So front-29 shows: the signal is right and the ESP32 stays up with the servo off its supply. It does **not** show that the servo runs on its own 5 V, nor that the supply cures it under load: a servo that draws nothing would give the same good figures. Open.

### front-31 (2 Jan 2027): the servo runs on its own 5 V and follows the stick, all is steady

Alan, 10:29 to 10:32: the Freenove board, the servo's 5 V, was not pushed right into the breadboard, so in front-29 the servo had no supply. Put right, it works. Side-by-side view, 10 s, his note of what the stick did beside it:

| stick | came in | should be | measured |
|---|---|---|---|
| untouched | 1841 to 1843 | 1,399 to 1,400 us | 1,399 to 1,402 |
| left | 0 | 611 | 610 to 612 |
| middle | 1843, 1844 | 1,400 | 1,395 to 1,401 |
| right | 4095 | 2,388 | 2,387 to 2,389 |
| up and down | 1826 to 2761 | 1,391 to 1,848 | 1,390 to 1,849 |

Two stray edges, and no more came in the 10 s, with the motor running. The count would begin again at 0 if the ESP32 started anew; it stayed, so it did not. This closes front-30: with its own supply the servo runs and the ESP32 stays up. Up and down is not wired; what moved there is the stick going a little sideways. Open: the 30 s test with the servo moving, and the safe place.

### front-32 (2 Jan 2027): the safe place works on the real card

Alan, 10:40, by eye: the stick's line pulled out of Tang 72 while the stick is held over: the servo goes to its middle by itself. Before that he had pulled three other wires: the servo's signal (at the servo, and at Tang 76): it stays where it is until the wire is back; the measuring wire at the ESP32: it goes on following, as it should.

With that `servo_joystick` has shown on the board all it was made for. **What the other wires show:** a break between the card and the servo is not noticed by the card, and no safe place helps, because the order does not arrive. It needs the real position coming back (potentiometer).

### front-33 (2 Jan 2027): a servo whose real place comes back; not on a board yet

New block `joint` (`wf_servo_v2`), for the second step of the robot idea. One value says where to, a second where the arm is: here a potentiometer on the ESP32's IO35, turned by hand for now, as Alan wished. The servo

- **starts from where the arm is**, and glides, here 45 degrees a second at most, also on its way to the safe place;
- **raises an alarm** if the arm is more than 20 degrees from where it should be for 2 s, or if no place comes at all; then it lets go (or only says so);
- **takes hold again** when the place asked for and the arm meet, from there on.

The alarm is a value with a name. A page comes with the design, `pages/arm.html`: wanted, actual, the alarm, a picture of the arm and the last 30 seconds; it is the user's from then on and never overwritten. Page 1: a servo gets "Its real place comes back as".

The test works all of it out again from the bytes on the line and the pulses the ESP32 measures. Simulated, 15 s each, with a servo that turns its potentiometer (`lines_main_v4.cpp`):

| | pulses right | wrong | alarm |
|---|---|---|---|
| all well | 142 | 0 | none |
| the arm held fast for 6 s | 99 | 0 | once, and it let go |
| the potentiometer's wire off | 120 | 0 | once |
| nobody turns the potentiometer | 67 | 0 | twice |
| the whole line off for 3.1 s | 118 | 0 | its place not known, once |

Placed for the Tang: 4,711 LUT4 (22 %), 128 MHz. The chips that passed before are unchanged. **The first version of the check missed 4 of 7 planted faults** (an alarm that never comes, a place worked out wrongly, a jump at the start, an old place taken for new), though the design itself was right; it was made stricter and now notices all seven.

**Limits:** nobody corrects anything: a servo with its own control inside goes where the pulse says, and this block only watches it. After a broken line the order matters: with no place known it lets go rather than glide blind to the safe place.
