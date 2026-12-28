# Ledger: build brg1 (Modbus in, Modbus out)

### brg1-1 (28 Dec): written and simulated

Alan (28 Dec): start on the Modbus to Modbus adapter as a simulation test.

Made: see [`README.md`](README.md). The parser of `wfsens5` cut a value over 24 bits and passed it on; version 2 refuses it. It also checks each frame against the channel's table entry, so function and byte count are not lost without a trace.

Checks here (`tests/RESULT_sim_2026-12-28.txt`):
- The bridge alone against the Python model: 1,071 good frames, single and up to six in a row, out byte for byte as in; 540 frames refused with the right reason; tables that differ, 194 frames changed and 106 refused. The pause before each frame out was never too short. Overfilled on purpose, it lost frames, counted that, and sent no broken frame. Eleven broken copies, all caught.
- The whole test chip with the card script, over a simulated JTAG cable: 96 frames on 16 channels and 100 sensorpack frames out as in, 48 with 47 refused, 60 with tables that differ. Line timing as at 115,200 baud.

Found on the way: the port first played a burst before all of it was in. Bytes over JTAG arrive with pauses between scans, which would have cut frames in half. The bench did not show it until it had such pauses; now a burst waits until it is whole.

Size by yosys: IN half about 150 LUTs, OUT half about 120.

Limits: simulation only. Modbus responses only (function 3 and 4, one value of two or four bytes); not questions, not other functions. Bytes, not a serial line: no start and stop bits. n_lost counts lost bytes, words and reports together, not frames.

Next: Alan's build and card test. Then a different protocol on the way out (CAN or NMEA).

### brg1-2 (28 Dec): on the card, PASS

Alan's build: WNS +12.410 ns, WHS +0.056 ns, unrouted nets 0. Card test (`tests/RESULT_card_2026-12-28.txt`): all four parts right, the same counts as in the simulation, 1.5 s. The bytes came from the PC over JTAG, so this shows the translation, not a serial line. Size from Vivado not in yet.
