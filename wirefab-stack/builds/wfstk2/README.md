# Build wfstk2: real protocols in, two joined wirefabs, other protocols out

The chip of [`wfstk1`](../wfstk1/README.md) with the lines of the [interface picker](../../../bridges/picker/README.md) on both sides.

    lines in -> IN blocks -> merge -> entrance -> wirefab 1 -+-> direct out, group 3 -----------> buffer -> OUT block -> "panel"
                                         ^                   |
                                    words of the PC          +-> joint, group 15 -> wirefab 2 -+-> channels 0-7  -> buffer -> OUT block -> "plant"
                                                                                               +-> channels 8-15 -> buffer -> OUT block -> "logger"

| line | protocol | link |
|---|---|---|
| in `meters` | Modbus RTU | UART, 921,600 baud |
| in `gps` | PSNS text | UART, 921,600 baud |
| in `vehicle` | sensorpack's CAN frame | CAN fields as bytes (a stand-in, no CAN bus) |
| out `panel` | PSNS text | UART, 460,800 baud |
| out `plant` | Modbus RTU, by description | UART, 921,600 baud |
| out `logger` | sensorpack's CAN frame | CAN fields as bytes |

- A unit on a line in gets a **name**, {group, channel}. The merge writes it into the word where the protocol code stood.
- **The split to the lines out is the wirefab's work** (Alan, 28 Dec). A buffer sees only the readings of its own line. So a stopped line fills only its own buffer.
- The PC can send words into the same entrance. Those of the lines go first.
- `build/gen_stack_v2.py` writes the chip from `build/wfstk2.json`: the wirefabs, the lines and the routes in one file. It refuses a route that the wirefabs would bring to another line.
- New blocks: `rtl/brg_merge_v2.v` (names of 8 bits), `rtl/brg_evmux_v1.v` (reports of several buffers). All others are the ones of wfstk1 and the picker.

All outside lines are played by the PC, inside the chip. No outside wire is connected.

## Simulation

    python3 tests/chip_sim_v2.py --n 6         the whole chip with the card script: 4 minutes to compile, 7 to run
    python3 tests/broken_copies_v2.py          with a planted fault each

## One command, and the live page

    cd ~/Imago-FPGA-Explorations/bridges/picker
    python3 builder_v1.py ../../wirefab-stack/builds/wfstk2/build/wfstk2.json

It writes the Verilog, runs Vivado, loads the design only if timing is met, and opens a page in the browser from which data can be sent into the card. With `--test` the card test runs first. The disk with Vivado must be mounted.

The same page on the simulated chip:

    python3 live_v3.py ../../wirefab-stack/builds/wfstk2/build/wfstk2.json

`bridges/picker/live/recording_wfstk2.html` is a recording that plays without the program.

## Build, load, test by hand

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk2
    python3 build/gen_stack_v2.py build/wfstk2.json ~/wfstk2
    vivado -mode batch -source build/run_vivado_v2.tcl -tclargs ~/wfstk2 wfstk2

A .bit is written only if timing is met. SRAM only:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_wfstk2/wfstk2.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk2/card/wfstk2_card_v1.py
