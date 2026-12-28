# Translation bridges

Add-on halves around the wirefab: one strips an outside protocol down to the 32-bit word, the other rebuilds a protocol from it (Alan, 28 Dec 2026). The first step, Modbus in and Modbus out, is simulated.

- [`docs/SCOPE_v1.md`](docs/SCOPE_v1.md): what is stripped and what is kept, what exists, steps, limits, PCIe.
- [`builds/brg1`](builds/brg1/README.md): Modbus in, Modbus out, without the wirefab.
- [`LEDGER.md`](LEDGER.md)

Part of [Imago-FPGA-Explorations](../README.md). Licences: code MIT, hardware files CERN-OHL-P.
