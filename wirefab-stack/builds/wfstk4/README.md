# Build wfstk4: a splitter at the entrance

The chip of [`wfstk3`](../wfstk3/README.md) in which one word can go to several places: step 3 of [the order of work](../../../bridges/docs/PLAN_BUILDER_v1.md).

    lines in, PC -> splitter -> queue ----------+
                       |                        +-> wirefab 1 -> ... -> lines out, S-Core, PC, wirefab 2
    S-Core's answers -> splitter -> own queue --+   (this one goes first)
                       |
                    one table: 16 lines {name, further name}

- **A word goes in as it came; for each line of the table with its name, a copy goes in behind it under the line's other name.** Each copy finds its own way like any other word. So one name can go to two, three or more places.
- **The destination is fixed by the table, not carried in the word** (Alan, 30 Dec). The table can be changed while the chip runs.
- **Answers of the S-Core have a queue of their own, and go first.** With one queue for all, as in wfstk3, copies of answers could bring back the standstill cured there, however many places are kept: `tests/standstill_v2.py`. With their own queue there is none in that model, for any number of copies tried (0 to 3).
- A copy is not copied again, and nothing that comes from the S-Core goes to it again. The generator refuses both, so no word can multiply or go round for ever.

This is not the split cell inside the fabric that ran on the Tang card. The grid with a live way in uses held routes, and its generator does not combine these with split cells. That belongs to step 4. The price here: each copy is one more word, about 1,900 clocks (0.04 ms).

| name | also goes to | what it shows |
|---|---|---|
| 3.0 (`meters`, to `panel`) | 15.2 `plant`, 15.13 `logger` | one reading on three lines, in three protocols |
| 0.1 (`gps`, to the S-Core) | 15.10 `logger` | the raw value to one line, the filtered one (15.1) to another |
| 3.9 (answer of the S-Core, to `panel`) | 15.11 `logger` | an answer to two lines |
| 5.5 (words of the PC) | 0.3 S-Core, 6.6 free out | a copy through the S-Core |

`"copies"` in `build/wfstk4.json` holds this table. New blocks: `rtl/wf_split_v1.v` (splitter and table). `build/gen_stack_v4.py` writes the chip.

## Simulation

    python3 tests/standstill_v2.py             can the parts wait for each other for ever? Seconds
    python3 tests/entrance_v1.py               the entrance alone, 50,000 words, and with five faults: half a minute (iverilog)
    python3 tests/entrance_v2.py               the entrance in a closed circle with the S-Core: do answers go in while its queue is shut? 3 minutes
    python3 tests/chip_sim_v4.py --n 6         the whole chip with the card script: 5 minutes to compile, 20 to run
    python3 tests/broken_copies_v4.py          with a planted fault each

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk4
    python3 build/gen_stack_v4.py build/wfstk4.json ~/wfstk4
    vivado -mode batch -source build/run_vivado_v4.tcl -tclargs ~/wfstk4 wfstk4

A .bit is written only if timing is met. SRAM only:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_wfstk4/wfstk4.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/wirefab-stack/builds/wfstk4/card/wfstk4_card_v1.py

The live page does not know the splitter yet.
