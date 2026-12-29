# The interface picker: the generator

From a small file with choices to a bridge made of proven blocks (Alan's idea, 29 Dec 2026; plan: [`../docs/SCOPE_PICKER_v1.md`](../docs/SCOPE_PICKER_v1.md)). This is its first step, on the command line. Status: [`LEDGER.md`](LEDGER.md).

For each line in or out you choose two things separately:

- the **protocol**: what the bytes mean (`modbus_rtu`, `nmea_psns`, `sensorpack_can`)
- the **link**: how they travel on the wires (`uart` with its speed; `can_fields`, a stand-in, because a real CAN bus link is not made yet)

Then which unit on a line is which channel, and where each channel goes. [`specs/workshop_gateway.json`](specs/workshop_gateway.json) is an example with three lines in and three out.

    python3 gen_bridge_v1.py specs/workshop_gateway.json          makes designs/workshop_gateway/
    python3 test_design_v1.py specs/workshop_gateway.json         tests it whole in simulation (Verilator 5)

The generator refuses what is not possible and says why, and warns when a line out can be asked for more than it can carry. `report.txt` of each design has the choices, the blocks and how far each is proven, the electrical parts needed outside, and the size.

| file | what |
|---|---|
| `catalogue.json` | the blocks there are, which pairs of protocol and link exist, limits, how far proven |
| `blocks/` | the blocks; the generator never changes them |
| `gen_bridge_v1.py` | checks the choices, writes the joining (`NAME_bridge.v`), a test chip and the Vivado script |
| `picker_model_v1.py` | what a design must do, a part for each protocol |
| `test_design_v1.py`, `test_random_v1.py` | the test of a design; designs chosen at random |
| `card/design_card_v1.py` | the same test on the Kintex card |

`NAME_bridge.v` is the part to use elsewhere. The settings of the spec are in it from power-up and can be changed later without a new build.

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/bridges/picker/designs/workshop_gateway
    vivado -mode batch -source run_vivado.tcl -tclargs workshop_gateway

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 vivado_out_workshop_gateway/workshop_gateway.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/picker/card/design_card_v1.py ~/Imago-FPGA-Explorations/bridges/picker/specs/workshop_gateway.json
