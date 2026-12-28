# Translation bridges

Add-on halves around the wirefab: one strips an outside protocol down to the 32-bit word, the other rebuilds a protocol from it (Alan, 28 Dec 2026). Modbus to Modbus and Modbus to NMEA text, with copies to several places, have passed on the card; Modbus to CAN, with the buffer for several outs, is simulated.

- [`docs/SCOPE_v1.md`](docs/SCOPE_v1.md): what is stripped and what is kept, what exists, steps, limits, PCIe.
- [`builds/brg1`](builds/brg1/README.md): Modbus in, Modbus out, without the wirefab.
- [`builds/brg2`](builds/brg2/README.md): Modbus in, NMEA text out, one reading to several places.
- [`builds/brg3`](builds/brg3/README.md): Modbus in, CAN out on two buses, the buffer for several outs.
- [`docs/SCOPE_v2_CAN.md`](docs/SCOPE_v2_CAN.md): plan for CAN and the buffer on the way out.
- [`docs/PLAN_JOIN_v1.md`](docs/PLAN_JOIN_v1.md): order of work for joining the bridges to the wirefab.
- [`LEDGER.md`](LEDGER.md)

Part of [Imago-FPGA-Explorations](../README.md). Licences: code MIT, hardware files CERN-OHL-P.
