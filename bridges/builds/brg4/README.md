# Build brg4: Modbus, CAN and NMEA in, one buffered serial line out

The other way round (Alan, 29 Dec): several different ins to one out. The [translation bridges](../../docs/SCOPE_v1.md) again, no wirefab yet.

    Modbus (serial wire) -> IN block \
    CAN (frame bytes)    -> IN block  -> merge -> buffer -> OUT block -> serial wire, NMEA text
    NMEA (serial wire)   -> IN block /

Status: [`LEDGER.md`](LEDGER.md).

Every part is a block with fixed plugs, so that a design tool can join them later ([`SCOPE_PICKER_v1.md`](../../docs/SCOPE_PICKER_v1.md)):

| kind | blocks | plugs |
|---|---|---|
| IN | `in_modbus_v1`, `in_can_v1`, `in_nmea_v1` | bytes in, 32-bit words out, refusals and sequence jumps, a table of 16 |
| merge | `brg_merge_v1` | any number of INs up to 4; takes turns; a map from {line, own number} to channel |
| buffer | `brg_obuf_v1` | unchanged from [`brg3`](../brg3/README.md) |
| OUT | `out_nmea_v1` (and `wf_can_tx_v1` of brg3, same plugs) | a reading in, bytes out |
| line | `line_uart_tx_v1`; `board_uart_rx` and `board_uart_tx` of the core repository, unchanged | bytes to and from a serial wire |

The IN and OUT blocks are the protocol, the line blocks the physical link (UART). They are chosen separately. For CAN there is no link block yet: its frames come in as bytes.

The map solves two lines that both have a unit 1: each gets a channel of its own.

`rtl/brg_port_v4.v` joins them and lets the PC play the three lines in. The serial wires are inside the chip. Its commands are in its header.

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/bridges/builds/brg4
    vivado -mode batch -source build/run_vivado_brg4_v1.tcl -tclargs brg4

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_brg4/brg4.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg4/card/brg4_card_v1.py

## Simulation

`python3 tests/test_brg_port_v4.py` (Verilator 5 and Icarus Verilog, several minutes) and `python3 tests/chip_sim_v1.py` (Verilator 5).
