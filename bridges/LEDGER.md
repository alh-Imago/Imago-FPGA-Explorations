# Ledger: translation bridges

### bridges-1 (28 Dec): scope written

Alan's idea, from the question whether the join between the detector and the wirefab has a translation bridge (it does: the detector adapters). Scope: [`docs/SCOPE_v1.md`](docs/SCOPE_v1.md). First step proposed: Modbus in and Modbus out over JTAG, without the wirefab. Found while writing: the grid has no live way in yet, words are uploaded by the host as a list. Nothing built.

### bridges-2 (28 Dec): step 1 simulated

Build [`builds/brg1`](builds/brg1/LEDGER.md): Modbus in, Modbus out. Card test pending.

### bridges-3 (28 Dec): step 1 on the card, step 2 simulated

[`builds/brg1`](builds/brg1/LEDGER.md) card test PASS. [`builds/brg2`](builds/brg2/LEDGER.md): NMEA out and copies to several places, simulated. Alan's buffer idea for several outs written up in [`docs/SCOPE_v2_CAN.md`](docs/SCOPE_v2_CAN.md).
