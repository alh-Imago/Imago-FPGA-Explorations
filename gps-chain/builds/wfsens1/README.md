# Build wfsens1: routing by channel id (the sensorpack words)

A front end that keys every 32-bit word by its channel id (bits 31:28), so the route memory and the host-written sink rules sort the words of up to 16 sensors, with no detector in front (wf_id_front_v1, much smaller than the GPS front end). The host writes only the sink table words (ID 0x10 + id at the sink of that id). Simulation PASS; built (timing met, 16.39 %) and run on the Kintex card, PASS 120 of 120 (wfsens1-3). History: [`LEDGER.md`](LEDGER.md). Words come from [`../../../sensorpack`](../../../sensorpack/README.md).

Commands (Alan's machine): see the ledger entry wfsens1-1 and `build/GRID_COMMAND.txt`.
