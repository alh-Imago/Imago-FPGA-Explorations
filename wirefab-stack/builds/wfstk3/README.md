# Build wfstk3: the S-Core and the explorable memory in the joined wirefabs

The chip of [`wfstk2`](../wfstk2/README.md), with two units of the core project put back in: step 2 of [the order of work](../../../bridges/docs/PLAN_BUILDER_v1.md).

    lines in, PC ----------> entrance -> wirefab 1 -+-> direct out, group 3 -> "panel"
                                ^  |                +-> joint, group 15 -> wirefab 2 -> "plant", "logger"
                                |  |                +-> group 0 -> queue -> S-Core -+
                                +--------------------- its answer, with a new name -+
                                   every word that arrives anywhere is also heard by the explorable memory

- **The S-Core sits on one out of the first wirefab.** Which channel a word has says which job is done with it. The answer gets a new name and goes back in at the entrance, so the wirefabs bring it to its line.
- **Answers enter first, and two places at the entrance are only for them.** Otherwise the way in fills with words for the S-Core while the S-Core waits to get rid of an answer, and both stand still for good. This did happen in the simulated chip (see the log); `tests/standstill_v1.py` goes through every order of events of a small model and finds that two places are needed and enough.
- **The memory listens.** It gets a copy of every word that arrives at an out of any wirefab, and keeps the names it was told to, each in its own row, with the time of every change. It is not an out itself: without the fork (step 3) a word can go to one place only.

| name in | job | answer | goes to |
|---|---|---|---|
| 0.0 (`vehicle`) | peak hold, sinking by 1/64 at each reading | 3.9 | `panel` |
| 0.1 (`gps`) | low pass, shift 2 | 15.1 | `plant` |
| 0.2 (`vehicle`) | low pass, shift 3 | 15.12 | `logger` |
| 0.3 (PC) | low pass, shift 1 | none | the PC |

A job takes about 47,000 clocks (0.94 ms), a word through the wirefabs about 1,870. So the S-Core does about 1,000 readings a second here, and the words behind a full queue wait at the entrance.

New blocks: `rtl/wf_joint_v2.v` (the queue at the entrance), `rtl/wf_score_port_v1.v` (queue, S-Core, new names), `rtl/xmem_unit_v2.v` (the memory, fed by all wirefabs). `build/gen_stack_v3.py` writes the chip from `build/wfstk3.json`; `"score"` and `"memory"` there say what goes where. The S-Core itself, the wirefab cells and the protocol blocks are unchanged.

## Simulation

    python3 tests/chip_sim_v3.py --n 6         the whole chip with the card script: about 5 minutes to compile, 16 to run
    python3 tests/broken_copies_v3.py          with a planted fault each
    python3 tests/standstill_v1.py             can the parts wait for each other for ever? A second

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk3
    python3 build/gen_stack_v3.py build/wfstk3.json ~/wfstk3
    vivado -mode batch -source build/run_vivado_v3.tcl -tclargs ~/wfstk3 wfstk3

A .bit is written only if timing is met. SRAM only:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_wfstk3/wfstk3.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk3/card/wfstk3_card_v1.py

## The live page

`bridges/picker/live_v3.py` and `builder_v1.py` take `wirefab-stack/builds/wfstk3/build/wfstk3.json` as they take wfstk2's. The picture shows the S-Core and the memory; a message that goes by way of the S-Core is shown going there and back; "Read all up to now" compares every row of the memory with what went by.

    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/live_v3.py ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk3/build/wfstk3.json --card
