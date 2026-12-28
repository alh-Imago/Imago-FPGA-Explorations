# Build brg2: Modbus in, NMEA text out, and one reading to several places

The second step of the [translation bridges](../../docs/SCOPE_v1.md): a different protocol on the way out, and up to four copies of each reading. No wirefab yet.

    Modbus -> IN half -> 32-bit word -> copies -> line 0: Modbus
                                               -> line 1: NMEA text
                                               -> line 2: NMEA text

Status: [`LEDGER.md`](LEDGER.md).

- `rtl/wf_nmea_tx_v1.v`, the OUT half for NMEA: `$PSNS,<channel>,<value>*HH`, the sentence sensorpack uses. Same connections as the Modbus one.
- `rtl/brg_fan_v1.v`, the copying stage: each channel has a list of up to four places, a line and the channel number to use there. The same line may be in the list more than once. A stand-in: for different lines this is the job of the wirefab's fork (core ledger #2038, #2042), which this chip does not have.
- `rtl/brg_port_v2.v`: the whole bridge, with the PC playing all the outside lines. The commands are in its header.
- `rtl/wf_modbus_rx_v2.v` and `wf_modbus_tx_v1.v`: copies from [`brg1`](../brg1/README.md).

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/bridges/builds/brg2
    vivado -mode batch -source build/run_vivado_brg2_v1.tcl -tclargs brg2

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_brg2/brg2.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg2/card/brg2_card_v1.py

## Simulation

`python3 tests/test_brg_port_v2.py` (Icarus Verilog, about 4 minutes) tests the bridge against the model and then 14 copies broken on purpose. `python3 tests/chip_sim_v1.py` (Verilator 5) runs the card script against the whole chip.
