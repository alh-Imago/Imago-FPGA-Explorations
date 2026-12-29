# Ledger: build brg3 (Modbus in, CAN out, buffer for several outs)

### brg3-1 (28 Dec): written and simulated

Alan (28 Dec): CAN after NMEA; one Modbus unit may have to feed several CAN units; the number of outs is known, so the reading waits in a buffer linked to its outs, its depth set by their number.

Checks here (`tests/RESULT_sim_2026-12-28.txt`):
- The bridge alone. What is dropped depends on time, so the model does not foretell it; it demands that every reading, for each of its outs, was either sent (right, and in order on its bus) or reported. True in nine parts: sensorpack's identifiers (the bytes equal sensorpack's), up to four outs on two buses, slow buses with only the newest reading wanted, one bus stopped, that bus running again, only two slots allowed, and three mixtures of overload, limits and stopped buses. 15 broken copies, all caught; one, the slot limit, only after a part was added for it.
- The whole test chip with the card script over a simulated JTAG cable: all right.

**How deep the buffer must be.** Slots used by readings that come one after the other without a pause (Modbus at 115,200 baud), each to N units on one bus:

| bus | N | 3 readings | 7 | 14 | 28 |
|---|---|---|---|---|---|
| 500 kbit/s | 1 to 4 | 1 | 1 | 1 | 1 |
| 250 kbit/s | 1, 2 | 1 | 1 | 1 | 1 |
| 250 kbit/s | 3 | 2 | 3 | 5 | over 8 |
| 250 kbit/s | 4 | 2 | 4 | 8 | over 8 |
| 125 kbit/s | 1 | 1 | 1 | 1 | 1 |
| 125 kbit/s | 2 | 2 | 4 | 7 | over 8 |
| 125 kbit/s | 3 | 2 | 5 | over 8 | over 8 |
| 125 kbit/s | 4 | 3 | 6 | over 8 | over 8 |

So the depth follows from whether the bus keeps up, more than from the number of outs. While N frames take less time than one reading needs to arrive, one slot is enough for any N (the CAN half holds one more frame). When they take longer, a slot for each out covers about three readings in a row in all the cases measured, seven at 250 kbit/s, and a longer run grows without end. With "only the newest counts" a channel never needs more than one slot, whatever the bus does.

Found on the way: the test sent more than the line could carry, the port lost the mark for the end of a burst and waited for ever. A full line buffer is now played in any case. `brg1` and `brg2` have the same weakness in their test port when it is overfilled; they are left as they ran.

Size by yosys: CAN half about 190 LUTs; the buffer about 1,490 with 8 slots, 920 with 4, 670 with 2.

Limits: simulation only. Frames as bytes: no bit stuffing, arbitration or acknowledge, and the pace of a bus is a fixed time for each byte. One buffer serves both buses here; behind the wirefab's fork each bus would have its own.

Next: Alan's build and card test.

### brg3-2 (28 Dec): on the card, PASS

Alan's build: WNS +10.345 ns, WHS +0.029 ns, unrouted nets 0. Card test (`tests/RESULT_card_2026-12-28.txt`): all parts right, 3.0 s. The slots needed at 500 and 125 kbit/s are the same as in the simulation, for each number of outs. Frames as bytes over JTAG, not a CAN bus. Size from Vivado not in yet.

### brg3-3 (29 Dec): correction to brg3-1: the overfull test port

brg3-1 says a full line buffer "is now played in any case". That is only partly so: after an overflow that loses the end mark, a rest can stay in the buffer until the next burst. Corrected in `brg4`. It concerns the test port only, when it is sent more than it can hold; the card test never does that.
