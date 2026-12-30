# Ledger: translation bridges

### bridges-1 (28 Dec): scope written

Alan's idea, from the question whether the join between the detector and the wirefab has a translation bridge (it does: the detector adapters). Scope: [`docs/SCOPE_v1.md`](docs/SCOPE_v1.md). First step proposed: Modbus in and Modbus out over JTAG, without the wirefab. Found while writing: the grid has no live way in yet, words are uploaded by the host as a list. Nothing built.

### bridges-2 (28 Dec): step 1 simulated

Build [`builds/brg1`](builds/brg1/LEDGER.md): Modbus in, Modbus out. Card test pending.

### bridges-3 (28 Dec): step 1 on the card, step 2 simulated

[`builds/brg1`](builds/brg1/LEDGER.md) card test PASS. [`builds/brg2`](builds/brg2/LEDGER.md): NMEA out and copies to several places, simulated. Alan's buffer idea for several outs written up in [`docs/SCOPE_v2_CAN.md`](docs/SCOPE_v2_CAN.md).

### bridges-4 (28 Dec): NMEA step on the card, CAN step simulated

[`builds/brg2`](builds/brg2/LEDGER.md) card test PASS. [`builds/brg3`](builds/brg3/LEDGER.md): CAN out with the buffer for several outs, simulated, the depth it needs measured.

### bridges-5 (28 Dec): CAN step on the card

[`builds/brg3`](builds/brg3/LEDGER.md) card test PASS. All three bridges without the wirefab are proven on the card. Next: step 1 of [`docs/PLAN_JOIN_v1.md`](docs/PLAN_JOIN_v1.md), the live way in.

### bridges-6 (29 Dec): several ins to one out simulated; the picker

[`builds/brg4`](builds/brg4/LEDGER.md), simulated. Alan's idea of an interface picker written up in [`docs/SCOPE_PICKER_v1.md`](docs/SCOPE_PICKER_v1.md).

### bridges-7 (29 Dec): protocol and link kept apart

Alan: the protocol (Modbus, NMEA) and the physical side (UART, I2C) are two things and must be separate in the designer. Taken into [`docs/SCOPE_PICKER_v1.md`](docs/SCOPE_PICKER_v1.md) with a table of the pairs. The texts so far used "CAN" for a frame layout; CAN is a link.

### bridges-8 (29 Dec): brg4 on the card; the picker's generator

[`builds/brg4`](builds/brg4/LEDGER.md) card test PASS. [`picker`](picker/LEDGER.md): a generator that makes bridges from a file with choices, simulated.

### bridges-9 (29 Dec): a generated bridge on the card; the library of protocols

[`picker`](picker/LEDGER.md): `workshop_gateway`, made by the generator, passed on the card (picker-3). Protocols can now be described with standard questions and kept in a library with notes; simulated (picker-4).

### bridges-10 (29 Dec): described protocols on the card; the live view

[`picker`](picker/LEDGER.md): `tank_yard`, made of described protocols only, passed on the card (picker-5). The live view sends messages into a running design and shows what comes out; simulated, card pending (picker-6).

### bridges-11 (29 Dec): scales and history

[`picker`](picker/LEDGER.md): each channel has a scale, unit and meaning, kept by the user's own program, and all that was sent can be searched later (picker-7). Simulated.

### bridges-12 (29 Dec): the last reading is kept; the live way in

[`picker`](picker/LEDGER.md): "newest only" keeps the last reading (picker-8). Step 1 of the join plan, a live way in to the grid, is made and simulated in [`wirefab-stack`](../wirefab-stack/builds/wfstk1/LEDGER.md).

### bridges-13 (29 Dec): joined to the wirefab

Steps 2 and 3 of the join plan are made and simulated in [`wirefab-stack/builds/wfstk2`](../wirefab-stack/builds/wfstk2/LEDGER.md): Modbus, PSNS text and CAN frames in, through two joined wirefabs, and out in other protocols. Step 1, the live way in, passed on the card (wfstk1-2).

### bridges-14 (30 Dec): joined to the wirefab, on the card; live page and builder

The chip with protocol lines on both sides of two wirefabs passed on the card ([wfstk2-2](../wirefab-stack/builds/wfstk2/LEDGER.md)). A live page for it, and one command from description to card, simulated ([picker-9](picker/LEDGER.md)).
