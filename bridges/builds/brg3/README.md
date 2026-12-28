# Build brg3: Modbus in, CAN out, with the buffer for several outs

The third step of the [translation bridges](../../docs/SCOPE_v2_CAN.md). A Modbus reading goes out as CAN frames, to up to four units on two buses. No wirefab yet.

    Modbus -> IN half -> 32-bit word -> buffer -> CAN bus 0
                                               -> CAN bus 1

Status: [`LEDGER.md`](LEDGER.md).

- `rtl/brg_obuf_v1.v`, the buffer on the way out (Alan's idea): a reading is kept once, with a mark for each out it still has to go to. The slot is free when the last mark is gone. Eight slots at most.
- `rtl/wf_can_tx_v1.v`, the OUT half for CAN: identifier, value, sequence number, CRC. Identifiers come from the out list, all 11 bits.
- `rtl/brg_port_v3.v`: the whole bridge, with the PC playing the outside lines. The commands are in its header.
- A reading that is not sent to one of its outs is always reported: replaced by a newer one (only on channels set that way), given up after a waiting time (a stopped bus), or no free slot.
- The sequence number counts every reading of a channel, sent or not, so a receiver sees a gap when it missed one.

## Build, load, test

    source /media/alan/InternalHDD/Xilinx/2026.2/Vivado/settings64.sh
    cd ~/Imago-FPGA-Explorations/bridges/builds/brg3
    vivado -mode batch -source build/run_vivado_brg3_v1.tcl -tclargs brg3

The script writes a .bit only if timing is met. Load it to SRAM only, then test:

    nix shell nixpkgs#openfpgaloader -c openFPGALoader -c ft232 build/vivado_out_brg3/brg3.bit
    cd ~/Imago-Unicell-score/s-core
    nix shell nixpkgs#openocd -c python3 ~/Imago-FPGA-Explorations/bridges/builds/brg3/card/brg3_card_v1.py

## Simulation

Both need Verilator 5. `python3 tests/test_brg_port_v3.py` tests the bridge against the model, measures the slots needed, and then tries 15 copies broken on purpose (several minutes). `python3 tests/chip_sim_v1.py` runs the card script against the whole chip.
