# sensorpack: a host-side sensor and protocol source for the wirefab

A program on the PC that plays several simulated sensors at once, puts each value into the bytes a real device would send (Modbus RTU, CAN, NMEA text), checks them like a receiver would, and hands the card 32-bit words with a channel id. Route 1 (now): the words go in through the host link the card scripts already use. Route 2 (later): the same bytes go out of a UART to the card's own UART pin. Route 3 (when the new PC arrives): the same source on the PCI side. Own ledger: [`LEDGER.md`](LEDGER.md).

| part | file |
|---|---|
| protocols (CAN, Modbus RTU, NMEA) | `sp_protocols_v1.py` |
| sensors (motor speed, temperature, pressure, switch, GPS position, replay) with fault settings | `sp_sensors_v1.py` |
| mixer, words, recorder, routing model, feedback hook | `sp_core_v1.py` |
| runner | `sp_pack_v1.py scenarios/workshop_v1.json --out run.jsonl --words words.txt` |
| tests | `tests/test_sensorpack_v1.py` (17 checks, plain Python, no packages) |

Word: `[31:28]` channel id, `[27:25]` protocol code, `[23:0]` counts (24-bit signed). Sensors are coupled (temperature and pressure follow the motor speed) and take commands back (feedback hook: `Pack.run(ms, controller)`).

Not done yet, stated plainly: nothing here has run on the card; the existing GPS front ends key by the GPS class, not by the id field, so a small id-keyed front end is needed before the card can route these words (key low nibble = id, sink id = 0x10 + id: the 16 ids fill the 16 key slots exactly); the CAN frame is a logical frame (real fields and CRC-15, no bit stuffing or bus timing).

Part of [Imago-FPGA-Explorations](../README.md); related repositories (the core Imago-Unicell, Onion, Aether) are listed there.
