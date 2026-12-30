# Ledger: the interface picker

### picker-1 (29 Dec): the generator, simulated

Alan (29 Dec): choose what interface comes in and what goes out, blocks are put together, a custom interface design ready to try. And: the protocol and the physical side must be kept apart in the designer. Steps 1 and 2 of [`SCOPE_PICKER_v1.md`](../docs/SCOPE_PICKER_v1.md) are done here in simulation.

Made: see [`README.md`](README.md). New blocks: `brg_obuf_v2` (the buffer for up to four lines out), `out_modbus_v1`, `brg_events_v1` (all reports as one stream), `brg_play_v1` (test player for any design). The others are the ones of brg1 to brg4, unchanged. The settings of the spec are in the chip from power-up; the hand-made builds had to be told theirs by the PC.

Checks (`tests/RESULT_sim_2026-12-29.txt`):
- `like_brg3` and `like_brg4`, the joining of brg3 and brg4 made again from two spec files, pass the generated test in nine parts. That test covers the same ground as the hand-made ones (damage, all lines at once, only the newest, stopped lines, too few slots, every reading sent or reported); the hand-made tests themselves cannot be run on them, because the commands of the test player differ.
- `workshop_gateway`, a combination nobody made by hand, the same, and as a whole chip with the card script at real speeds.
- 40 designs chosen at random, one to four lines in and out: all pass. Twelve choices that are not possible: all refused, with the reason.
- Faults put into the joining: 27 of 27 caught. "Only the newest" was not at first; a part was added for it.

Limits:
- Simulation only so far.
- Links: UART, and the CAN stand-in. No I2C, SPI, or real CAN.
- Slowest UART about 37,000 baud at 50 MHz, because the silence counters of the blocks have 16 bits. The usual 4,800 baud of NMEA 0183 is refused for this reason. It needs new versions of three blocks.
- 16 channels, four lines each way, eight slots.
- The build script and top are for the Kintex card with the test player. For a board with pins the bridge has to be connected by hand still.
- "At most N %" is a worst case, every line in running without a pause.

Next: Alan's build of `workshop_gateway`. Then slower lines, the page with the choices, and the playback.

### picker-2 (29 Dec): correction to picker-1: two of the 40 random designs had failed

picker-1 says that all 40 random designs passed. When it was written the run had ended with 2 failures (random_6 and random_33); I wrote the entry before looking at the result. Its other figures were right.

Cause: the test, not the designs. In the part "lines out stopped, only the newest kept" the lines were let go before the last readings had arrived: after 64,000 clocks where five readings take about 76,000 (random_6), 208,000 where they take about 300,000 (random_33). The account of the readings was right in both. The test now waits until they are in.

Run again after the correction: 40 of 40 random designs pass; the three designs pass; 27 of 27 faults caught; the whole chip of `workshop_gateway` with the card script passes. The result file holds this second set.

### picker-3 (29 Dec): a generated design on the card, PASS

`workshop_gateway`, made by `gen_bridge_v1.py` from its spec file, a combination nobody made by hand: WNS +9.669 ns, WHS +0.026 ns, unrouted nets 0; all nine parts of the card test right (`tests/RESULT_card_workshop_gateway_2026-12-29.txt`). The settings of the spec worked from power-up. The blocks new in picker-1 have thus all run on the card. The serial wires are inside the chip.

### picker-4 (29 Dec): a library of protocol parts, and the user's own, simulated

Alan (29 Dec): should the picker have a library of used protocols and wiring types, or a standard way to describe them so that users can add their own? Decided: both. The user selects known parts, or makes something new by answering standard questions; it goes into the user's local library with notes on its state: simulated, tested on the FPGA, meets timing or fails.

How it is made:
- **Protocols are described, not programmed.** Two new blocks, `in_frame_v1` and `out_frame_v1`, follow a list of steps made from the description. A new protocol needs no new Verilog.
- **Links stay a library of hand-made blocks**, because they depend on timing and electrical behaviour. Still UART only, and the CAN stand-in.
- `questions.json` has the standard questions, `ask_v1.py` asks them. A part is only ready when at least two real messages with their values come out right; otherwise it stays a draft that says why. The generator refuses a part whose examples do not.
- The user's library is outside the repository (`~/.imago-picker/library`). Notes are only added to, by the tests themselves, passes and failures alike. Each belongs to a version of the description: change it, and the part counts as untested again.
- `gen_bridge_v2.py` takes library parts, also on slow lines (4,800 baud and below), which picker-1 could not. Version 1 and its designs are left as they are.

Checks (`tests/RESULT_sim_library_2026-12-29.txt`):
- Modbus (function 3, four bytes) and PSNS by description against the hand-made blocks that ran on the card: 692 and 682 readings, all the same. With several messages in a row, some damaged, the described Modbus takes all 65 that are there, the hand-made one 40: it needs a silence after a damaged one, the new one does not.
- 60 protocols invented at random against the model; 17 broken copies, all caught (two only after cases were added).
- 24 random designs that mix hand-made, known and invented protocols; 15 impossible choices refused.
- `tank_yard`, with a gauge protocol made with the questions, lines at 4,800 to 115,200 baud: right, 10 planted faults caught, and as a whole chip with the card script.
- On the way the test itself was wrong once more: it stopped slow lines for longer than the longest wait there is (18.75 against 16.78 million clocks) and then expected the reading.

Size by yosys: IN block 670 to 730 LUTs, OUT block 130 to 250. The hand-made ones take 140 to 200, so a described protocol costs more, above all on the way in.

Limits:
- Simulation only; no part made from a description has been on the card.
- One value for each message. Up to 40 steps. Text messages must begin with a character that occurs nowhere else, and numbers must have a fixed number of digits after the point. CRC-16, XOR and 8-bit sums only. Values up to 24 bits.
- No protocols that ask and answer.
- The longest wait in the buffer is 335 ms at 50 MHz.
- The questions are asked in a terminal; there is no page yet.

Next: Alan's build of `tank_yard`. Then the page.

### picker-5 (29 Dec): a design made of described protocols on the card, PASS

`tank_yard`: WNS +10.505 ns, WHS +0.056 ns, unrouted nets 0; all nine parts right (`tests/RESULT_card_tank_yard_2026-12-29.txt`). All four of its protocols follow a description; one of them, the tank gauge, was made only by answering the questions. `in_frame_v1`, `out_frame_v1` and `brg_play_v2` have thus run on the card, with lines from 4,800 to 115,200 baud. The library took over the timing and card results by itself, as planned. This lifts the first limit of picker-4. The function 4 parts and all other descriptions remain simulated only.

### picker-6 (29 Dec): the live view, simulated

Alan (29 Dec): the step beyond is that the designer can reach the design once it is on the card, to send data and receive it, with details.

`live_v1.py SPEC.json` opens a page in the browser: the lines in on the left, where the user plays the devices; the channels; the lines out with what the design really sent; and a log of every message with its bytes, their meaning, what became of it and when. Lines out can be stopped, messages sent damaged, cut short, repeated or as bytes of one's own. With `--card` it talks to the Kintex card, without it to the same whole chip in simulation. Everything goes through the test player that each generated chip already has, so nothing changed in the hardware and no new build is needed.

It is also a check. For each message the model says what must happen, and the page counts every difference. Nothing on it is a guess, with one exception, stated in `live/session_v1.py`: when several readings of one channel wait and some are dropped, the reports name the channel and not the reading.

Checks (`tests/RESULT_sim_live_2026-12-29.txt`):
- all four designs with random wishes, and `workshop_gateway` as the first generator made it: 0 differences
- ten planted faults: seven noticed. Three can not be seen here, for reasons given in the test; `test_design_v2.py` finds those
- 22 checks of the local server. Other web sites are refused; it serves this computer only
- the way to the card with a simulated chip in the place of OpenOCD

Wrong at first, and corrected:
- the test seldom made the chip drop readings, so a design with its reports cut off passed. Now lines are stopped for longer than the longest wait in every run
- if the link went at the moment of a wish, the wish got no answer and the page hung for half a minute

Seen with it, about the designs themselves:
- **The decimal point is not passed on.** 12.50 from the gauge is 1250 inside and leaves as 1250. Right by the rules of today, but the receiver must know the scale. The page says so.
- **With "newest only" the newest can still be given up.** If a line out stands still for longer than the longest wait, the last reading is dropped, and the other side then gets the older one that was already on its way.

Limits: not yet tried on the real card. Times are taken by the PC. The PC plays the outside lines; the view does not listen to real wires yet. That needs a small listening block beside each line.

### picker-7 (29 Dec): scale and meaning for each channel, and the history: `live_v2.py`, simulated

Alan (29 Dec): add the historical side, and it may become a two-part tool; yes to a scale for each channel, set by the user, once and kept; and, as a design note, a meaning for the value, which is the user's own to design.

- **Scale.** Each channel has a name, a unit, what one step is worth, what 0 means, and a meaning in words. Real value = whole number x step + zero. Kept in `~/.imago-picker/data/DESIGN/channels.json`. Values are typed and shown as real ones; one that does not fall on a step is refused with the nearest. The start value of a step comes from the protocol (two digits after the point: 0.01).
- **It changes no hardware.** Inside the design and on the wires the value stays the whole number, so no new build is needed and a scale may be changed at any time. The other side still receives 1250 and must know that it means 12.50. The exception is a line out whose text protocol has the same number of digits after the point as the line in.
- **Meaning** is a text only. The program does nothing with it.
- **History.** Every message and what became of it goes into one file (`history.sqlite`), with the scale of that time, so old readings do not change when a scale does. Search by channel, time, value and source (card or simulated), a chart, a list, every channel at one moment, and CSV. `--history` looks back without card or simulator.

Checks (`tests/RESULT_sim_live2_2026-12-29.txt`): 4,000 values through random scales and back, exact; 150 searches through 3,000 readings against a plain search; the history equal to the session's log; after a kill the readings are there.

Limits: not yet used with the real card. Times are the PC's. The history is the PC's own and is separate from the explorable memory in the chip (`explorable-memory`); the search by sensor, value and time and the look at one moment follow the same idea. `live_v1.py` is left as it was.

Open from picker-6: whether "newest only" should keep the newest for as long as it takes.

### picker-8 (29 Dec): "newest only" keeps the last reading, `gen_bridge_v3.py`, simulated

Alan (29 Dec): yes, the last reading of a "newest only" channel is kept for as long as it takes. Until now it was given up after the longest wait, and a display that had stopped was left with an older one (picker-6).

`brg_obuf_v3`: on such a channel a reading older than the longest wait is given up only when another reading needs its slot. Without that exception a stopped line could fill all slots and stop the other lines too. For all other channels nothing changed.

Generator v3 is v2 with this buffer. It writes into `designs_v3/`; the designs that ran on the card stay in `designs/`. `live_v2.py` opens designs of all three generators and makes its simulated chip with v3.

Checks (`tests/RESULT_sim_v3_2026-12-29.txt`): the four designs with three more parts: kept and sent after three times the longest wait; an old one makes room; a young one does not. The old buffer fails the first. `tank_yard` also as a whole chip at the real clock. There the test itself was wrong at first: it waited longer than the longest wait there is.

No card run of v3 yet.

### picker-9 (30 Dec): the live page for joined wirefabs, and one command from description to card, simulated

Alan (30 Dec): an interactive page first, tied into the builder part: if it passes timing, load; and an interactive live model, so that the user sends data in its format and sees it come out. Then S-Core and memory, the fork, the fork with internal functions, and then the scope of the full builder (`../docs/PLAN_BUILDER_v1.md`).

- **`live_v3.py`**: the live page for chips of `wirefab-stack/builds/wfstk2`, on the card or with the whole simulated chip. New: a picture of the design, on which a message is shown crossing it; words by hand to outs that have no line; and how far the design has come, with the next command. Scales and history as in `live_v2.py`.
- **`builder_v1.py`**: checks the description, writes the Verilog, runs Vivado, loads only if timing is met for exactly this version, and opens the page on the card.
- `steps_v1.py`: the notes on each version of a description.

The picture is honest about what is known: where a word goes in and where it comes out. The way inside a wirefab is found by the wirefab and is not read back; the straight line there stands for it.

Checks (`tests/RESULT_sim_live3_2026-12-30.txt`): random messages and words mixed, none different from the model; four faults in the link noticed; the builder with stand-ins for Vivado and nix in 14 cases, among them late timing, a crash, a missing bitstream, a changed description: nothing loaded in any of them.

Limits: neither has run with the real card or the real Vivado yet. The description is still a file written by hand; the page does not change it. The simulated chip needs a minute to start, and 4 minutes to make the first time.

### picker-10 (30 Dec): live page and builder take chips with S-Core and memory, simulated

`live_v3.py` and `builder_v1.py` take `wirefab-stack/builds/wfstk3/build/wfstk3.json`. New on the page: the S-Core and the memory in the picture, the detour of a message, and reading the memory. Checks and limits: [wfstk3-4](../../wirefab-stack/builds/wfstk3/LEDGER.md).
