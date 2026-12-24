# Build wfsens5: UART side, step 1: a Modbus RTU parser

Scope: [`../wfsens1/SCOPE_JOBTABLE_v1.md`](../wfsens1/SCOPE_JOBTABLE_v1.md), section "Route 2 (UART)": one protocol per port, the port picks the parser, the id in the frame picks the table entry. Modbus RTU first (Alan, 24 Dec).

- `rtl/wf_modbus_rx_v1.v`: the parser. Takes bytes; slave address 1 to 16, function 3 or 4, byte count 2 or 4, CRC-16. A good frame becomes the sensorpack word (id = address - 1, protocol code 2, counts saturated to 24 bit); a bad one is counted and reported (CRC, format, address, truncated) and the parser then waits for the line to go quiet before it looks for the next frame.
- `rtl/wf_modbus_port_v1.v`: the parser plus a 16-event queue that sends every result as bytes to a byte link (test form).
- `build/wfk7_t4_top_v1.v`, `build/run_vivado_wfk7_t4_v1.tcl`: the smallest chip that runs it on the card with no wiring: JTAG user register 4 is the "Modbus wire".
- `card/wfmb_card_v1.py`: the host test (`--selftest` runs it against a model of the card).
- `model/`: the Python model of the parser, and sensorpack's protocol file (copy).
- `esp32/`: the ESP32 Arduino sketch that plays a Modbus sensor, and a test that compiles it against a stand-in header.
- `card/wfmb_bridge_v1.py`: reads a real serial line (the ESP32) into the parser on the card.
- `tests/`: RTL against model, mutation checks, model against sensorpack's own word packing.

Status and results: [`LEDGER.md`](LEDGER.md). Not a UART yet: no pin, no baud rate.
