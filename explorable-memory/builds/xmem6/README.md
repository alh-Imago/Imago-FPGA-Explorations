# Build xmem6: the explorable memory in the Kintex wirefab chip

The chip of [`wfsens4`](../../../gps-chain/builds/wfsens4) (16 x 8 wirefab, S-Core jobs, id table loaded by the host) with the explorable memory listening at its sinks. The PC reads the memory's blocks over a fourth JTAG register while the grid works.

Status: [`LEDGER.md`](LEDGER.md).

## How it is joined

- `build/tap_grid_v1.py` adds output ports to the generated grid: the bits arriving at the selected sink, which sink, which source cell, and the sink IDs as the sweep hands them out. Nothing goes back into the grid.
- `rtl/xmem_unit_v1.v`: double buffer, choice of the row, 1 ms clock, the memory (`xmem_live_v5.v`, 34 blocks of 104 readings) and the PC commands. The row is the low four bits of the sink's ID; an S-Core answer arrives at a sink without an ID and uses its channel. The commands and the block layout are in the files' headers.
- Kept: each reading once, at its last sink. Left out: the words into the front end and into the S-Core, and the slot number the front end sends ahead of each reading.
- `build/wfk7_fused_top_v17.v`: the chip. JTAG registers 1 to 3 as in wfsens4, register 4 (IR 0x23) for the memory. LED 2 also lights if a word came too fast for the memory.

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/explorable-memory/builds/xmem6
    sh build/make_grid_v1.sh ~/xmem6_grid
    vivado -mode batch -source build/run_vivado_wfk7_fused_v17.tcl -tclargs ~/xmem6_grid xmem6

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_xmem6/xmem6.bit
    cd ~/Imago-Unicell-score/s-core/wirefab/tang
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/explorable-memory/builds/xmem6/card/xmem6_card_v1.py

The loader is the small nix package on its own (version 1.1.1), not the whole openXC7 environment: the system's own `openFPGALoader` is too old to know this chip and stops with "Unknown device with IDCODE: 0x23751093".

Options: `--show` prints the readings from the memory; `--n 300` for more words; `--table B` for the other id table (load the bitstream again first).

## Simulation

`python3 tests/chip_sim_v1.py --n 40` runs the card script against the whole chip (Verilator 5 and a C++ compiler; 5 minutes to compile, then 2 to run). `python3 tests/broken_copies_v1.py` tests the memory unit alone (Icarus Verilog, 3 minutes).
