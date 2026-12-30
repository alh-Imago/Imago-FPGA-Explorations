# The interface picker

From a small file with choices to a bridge made of proven blocks (Alan's idea, 29 Dec 2026; plan: [`../docs/SCOPE_PICKER_v1.md`](../docs/SCOPE_PICKER_v1.md)). It works on the command line; a page is to come. Status: [`LEDGER.md`](LEDGER.md).

For each line in or out you choose two things separately:

- the **protocol**: what the bytes mean: `modbus_rtu`, `nmea_psns`, `sensorpack_can`, or any part of the library, known or your own
- the **link**: how they travel on the wires (`uart` with its speed; `can_fields`, a stand-in, because a real CAN bus link is not made yet)

Then which unit on a line is which channel, and where each channel goes. [`specs/workshop_gateway.json`](specs/workshop_gateway.json) is an example with three lines in and three out.

    python3 gen_bridge_v3.py specs/NAME.json         makes designs_v3/NAME/
    python3 test_design_v3.py specs/NAME.json        tests it whole in simulation (Verilator 5)

The generator refuses what is not possible and says why, and warns when a line out can be asked for more than it can carry. `report.txt` of each design has the choices, the blocks and how far each is proven, the electrical parts needed outside, and the size.

| file | what |
|---|---|
| `catalogue.json` | the blocks there are, which pairs of protocol and link exist, limits, how far proven |
| `blocks/` | the blocks; the generator never changes them |
| `library/known/`, `library_v1.py` | the known protocol descriptions; the library with your own parts and all notes |
| `questions.json`, `ask_v1.py` | the standard questions for a new protocol |
| `gen_bridge_v2.py` | checks the choices, writes the joining (`NAME_bridge.v`), a test chip and the Vivado script |
| `picker_model_v2.py` | what a design must do, a part for each protocol |
| `test_frame_v1.py`, `test_design_v2.py`, `test_random_v2.py` | the test of a library part, of a design, of designs chosen at random |
| `live_v2.py`, `live/`, `test_live_v1.py`, `test_live_v2.py` | the live view with scales and history, its parts and its tests |
| `card/design_card_v2.py` | the same test on the Kintex card; it notes the result in your library |
| `gen_bridge_v3.py`, `test_design_v3.py`, `card/design_card_v3.py`, `designs_v3/` | the newest: v2 with a buffer that keeps the last reading of a "newest only" channel; not yet on the card |
| files with `v1` where there is a `v2` | the first generator; `like_brg3`, `like_brg4` and `workshop_gateway` in `designs/` were made with it |

`NAME_bridge.v` is the part to use elsewhere. The settings of the spec are in it from power-up and can be changed later without a new build.

## Your own protocol

    python3 ask_v1.py                         the standard questions; needs at least two real messages with their values
    python3 test_frame_v1.py NAME             tests the new part in simulation and notes the result
    python3 library_v1.py list                all parts and their state: examples, simulated, timing, on the card
    python3 library_v1.py show NAME           everything about a part, with all its notes
    python3 library_v1.py copy KNOWN NEWNAME  a known part as the start of your own
    python3 library_v1.py note NAME "text"    a remark of your own

Your parts and notes are in `~/.imago-picker/library`, where `git pull` does not touch them. A part whose description is changed counts as untested again.

## Live view: send and receive

    python3 live_v2.py specs/tank_yard.json                the whole chip in simulation (Verilator 5)
    python3 live_v2.py specs/tank_yard.json --history      only look back

With the design loaded on the card:

    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/live_v2.py ~/Imago-FPGA-Explorations/bridges/picker/specs/tank_yard.json --card

A page opens in the browser. Send values as the devices would, damage them, stop a line out, and see what the design sends, with every byte explained. It also counts every difference from what should have happened. Stop with Ctrl-C.

Press "Scale and meaning" at a channel to give it a name, a unit, a scale and a meaning; they are kept. The History page finds old readings by channel, time, value and source, and shows every channel at one moment. Both are in `~/.imago-picker/data/DESIGN`. The scale is for people: on the wires the value stays a whole number.

`live/recording_tank_yard_v2.html` is a recording that plays without the program.

For chips of joined wirefabs there is `live_v3.py`, and `builder_v1.py`, which goes from the description to the running design in one command: see [`wfstk2`](../../wirefab-stack/builds/wfstk2/README.md#one-command-and-the-live-page).

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/bridges/picker/designs/tank_yard
    vivado -mode batch -source run_vivado.tcl -tclargs tank_yard

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 vivado_out_tank_yard/tank_yard.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/card/design_card_v2.py ~/Imago-FPGA-Explorations/bridges/picker/specs/tank_yard.json

The card test notes card and timing results in your library. If timing FAILS there is nothing to load; then `python3 library_v1.py built tank_yard` notes the failure.
