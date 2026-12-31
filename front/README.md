# From a description to a board

You write down which lines there are and what to read on them. The program makes a folder: Verilog, pin file, build script, wiring, a sketch for an ESP32 that plays the devices, and a program that shows every reading by its name. Step 2 of the [front end](../bridges/docs/SCOPE_FRONT_END_v1.md); the form comes on top of it.

    cd ~/Imago-FPGA-Explorations && git pull
    python3 front/gen_lines_v1.py front/designs/two_lines.json      makes front/made/two_lines
    sh front/made/two_lines/build.sh                                builds; stops if the timing is missed
    sh front/made/two_lines/run.sh                                  loads into SRAM, tests for 30 seconds
    python3 front/made/two_lines/watch_v1.py                        live view

**What it can do now:** the Tang Nano 20K, one or two lines, each either Modbus RTU (the board asks) or a GPS (one of them). No wirefab, no S-Core, nothing sent out but the questions. `two_lines` has passed on the board (31 Dec); the others are simulated and placed. Log: [`LEDGER.md`](LEDGER.md).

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

Every byte on the lines, and what the board made of them. `watch_v1.py` works the readings out again from the bytes and compares. A reading that has not come for a while is shown as `OLD`, with its age. If a Modbus unit answers with a refusal ("no such register"), it says so. The board also says which design it holds, so an old bitstream is noticed. The GPS position is hidden unless `--show` is given.

## Limits worth knowing

- **Unit addresses above 16** are not taken: the reader keeps four bits of the address. Values of more than 24 bits are refused, not cut. No floating point registers yet.
- **Devices with parity** (8E1 is the Modbus standard's own default) can not be read yet.
- A fast GPS (over 9600 baud) needs a faster report to the PC, 1,000,000 baud. That is simulated, not tried on the board; the program says so when it happens.

Test: `python3 front/tests/test_front_v1.py 14 --build`, about half an hour.
