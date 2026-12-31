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
