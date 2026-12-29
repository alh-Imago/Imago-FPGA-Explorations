# Build wfstk1: wirefabs joined by queues, and the live way in

| chip | wirefabs | outs |
|---|---|---|
| `wfstk1` | 16 x 8, and 8 x 8 behind it | 15 direct, 16 behind the joint |
| `wfstk4` | 16 x 8, and four of 8 x 8 behind it | 12 direct, 64 behind the joints |

There is no S-Core and no explorable memory in these chips yet.

## The word

    { channel (4), group (4), value (24) }

Alan's idea: the low bits still guide the word, but as grouped values. The first wirefab looks at the group only: one of 16 outs, each a direct out or the way to another wirefab. The next looks at the channel only. Together 256 names, with two tables of 16 instead of one of 256. The channel stands where it always did, so bridges and memory that read it there need no change. The group takes the place of the protocol code and the spare bit; a protocol belongs to a name, not to every word, and can be kept in a table.

## How it is joined

- `build/live_grid_v1.py` gives a generated grid a live way in: while it is open, the grid takes the next word by itself. Until now the PC had to upload a list. Finished words come out with their sink; a word that can not be delivered comes out marked, with its own content.
- `rtl/wf_joint_v1.v`: a queue of 16 words. When it is nearly full, the wirefab in front takes no new word. So nothing is lost, but one stopped wirefab in the end stops them all.
- `rtl/wf_id_front_v5.v`: the front end, which can look at the group or at the channel.
- `rtl/wfstk_port_v1.v`: words in and out over JTAG user register 4.
- `build/gen_stack_v1.py`: writes the chip from a small file (`build/wfstk1.json`, `build/wfstk4.json`).

Tables and sink IDs are loaded by the PC, as before.

## Simulation

    python3 tests/chip_sim_v1.py                        two wirefabs: 3 minutes to compile, 2 to run
    python3 tests/chip_sim_v1.py build/wfstk4.json      five wirefabs: about 15 and 10 minutes
    python3 tests/broken_copies_v1.py                   chips with a planted fault

Needs Verilator 5 and a C++ compiler. It runs the card script against the whole chip.

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk1
    python3 build/gen_stack_v1.py build/wfstk1.json ~/wfstk1
    vivado -mode batch -source build/run_vivado_v1.tcl -tclargs ~/wfstk1 wfstk1

A .bit is written only if timing is met. SRAM only:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_wfstk1/wfstk1.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk1/card/wfstk_card_v1.py

For the larger chip put `wfstk4` for `wfstk1` everywhere but in the folder names, and give the script the path of `build/wfstk4.json`.
