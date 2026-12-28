# The CAN step: one reading to several outs (v2 of part of the scope, 28 Dec 2026)

A plan. Adds to [`SCOPE_v1.md`](SCOPE_v1.md).

## Where the copies are made (Alan)

| wanted | who does it |
|---|---|
| different outputs or buses | the wirefab, with its fork (core ledger #2038, #2042: two sinks, proven on the Tang; not in today's Kintex grid) |
| several units on one bus | the OUT half: one wire, so the frames go one after the other |

## The buffer on the way out (Alan)

The number of outs is known, so the reading is kept once, with a mark for each out it still has to go to:

    slot: value, channel | to go: 2, 4   ->  sent to 2  ->  to go: 4   ->  sent to 4  ->  slot free

Today's build keeps a full copy for each out (`brg_fan_v1`, 32 words for each line). With the marks a slot costs one word and a few bits, however many outs there are.

Depth: Alan's rule is a slot for each out, two for two, three for three. Why it fits: while one reading goes to N units on a bus, up to N new ones can arrive. It covers a short burst. It does not cover a steady stream: if every reading becomes N frames, the bus must be N times as fast as the readings come, or any buffer fills. To be measured in simulation: rule against burst length.

Two things to settle in the design:
- A slot is free only when its last out is done, so one slow or stopped bus could hold all slots and stop the others. Proposed: a slot that has waited too long gives up on that bus only, and this is counted.
- If a new reading of the same channel arrives while the old one still waits, the old one could be replaced: the bus then always sends the newest value. Right for a temperature, wrong for an event. Proposed: a setting for each channel.

## CAN itself

- One frame carries 8 bytes. sensorpack's frame has a 4-byte value and a 2-byte counter; the OUT half makes the counter, one for each identifier.
- Identifier from the table, 11 bits, so a unit is not tied to 0x100 + channel.
- First as frame bytes over JTAG, as the bridges so far. A real CAN bus needs bit stuffing, arbitration and a transceiver chip, and a card with pins.
