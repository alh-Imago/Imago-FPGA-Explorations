# Build brg1: Modbus in, Modbus out

The first step of the [translation bridges](../../docs/SCOPE_v1.md): a Modbus RTU frame is stripped to the 32-bit word and rebuilt from it. No wirefab yet; the word between the halves is where it goes later.

    bytes -> IN half -> 32-bit word -> OUT half -> bytes
              table                     table

Status: [`LEDGER.md`](LEDGER.md).

- `rtl/wf_modbus_rx_v2.v`, the IN half: checks the CRC, strips function, byte count and CRC. The parser of `wfsens5` with a table entry for each channel.
- `rtl/wf_modbus_tx_v1.v`, the OUT half: takes any word, adds function and byte count from its own table, works out the CRC, keeps the pause between frames.
- `rtl/brg_port_v1.v`: both halves with the PC playing the two outside lines. The commands are in its header.
- A frame that cannot be passed on rightly is refused and reported with a reason: damaged, not as the table says, value over 24 bits, channel not in use, value too big for two bytes.
- The two tables can differ, so function and value size can be changed on the way through.

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/bridges/builds/brg1
    vivado -mode batch -source build/run_vivado_brg1_v1.tcl -tclargs brg1

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_brg1/brg1.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg1/card/brg1_card_v1.py

## Simulation

`python3 tests/test_brg_port_v1.py` (Icarus Verilog, about a minute) tests the bridge against the model and then eleven copies broken on purpose. `python3 tests/chip_sim_v1.py` (Verilator 5) runs the card script against the whole chip.
