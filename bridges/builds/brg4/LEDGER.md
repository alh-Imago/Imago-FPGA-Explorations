# Ledger: build brg4 (three different ins, one buffered line out)

### brg4-1 (29 Dec): written and simulated

Alan (29 Dec): can the bridges be done the other way round, and several different ins to one out, the out a queued buffer, say a UART or an I2C bus. Made here with a UART. I2C is not made.

New: IN blocks for CAN and NMEA, the merge, a serial line at the out. All blocks have the same plugs for each kind, for Alan's idea of a picker (`../../docs/SCOPE_PICKER_v1.md`). The buffer of `brg3` and the UART parts of the core repository are used unchanged.

Checks here (`tests/RESULT_sim_2026-12-29.txt`):
- The bridge alone against the model, eight parts: each line alone, all three at the same time, damaged traffic, one frame of every odd kind, two outs for a reading, more than the line can carry with only the newest wanted, the line stopped now and then, only two slots. Every reading was sent in order or reported, the text read by sensorpack's own reader. 16 broken copies, all caught.
- The merge alone, readings often in the same clock and a buffer often not ready: 0 wrong of 5,343; 2 broken copies caught. The overfilled test port goes on and counts the loss.
- The whole test chip with the card script over a simulated JTAG cable: all right, among it 150 readings of the sensorpack workshop, 63 Modbus, 36 CAN and 51 NMEA, read back from the one line.

**Slots needed** when every line sends k readings in a row at the same moment, into one line of text at 115,200 baud:

| lines | k = 1 | 2 | 3 |
|---|---|---|---|
| Modbus | 1 | 1 | 1 |
| CAN | 1 | 1 | 2 |
| Modbus and NMEA | 1 | 2 | 3 |
| all three | 1 | 3 | 5 |

One reading from each of the three at once needs one slot only, because their frames take different times to arrive and the OUT block holds one more.

Found on the way:
- The first merge took its turns with a division and cost 6,229 LUTs; now 67 (yosys).
- Random damage did not catch four of the broken copies (an unknown identifier, identifiers equal in their low eight bits, an NMEA sum, eight digits). A part with one frame of every odd kind now does.
- The repair of brg3's test port for an overfull line was half a cure: it could still stop on a rest without an end mark. Here it is right; brg3 is left as it ran.

Size by yosys: IN blocks Modbus 137, CAN 537, NMEA 204 LUTs and a DSP block; merge 67; OUT NMEA 200; UART 32; the whole test port about 3,150.

Limits: simulation only. CAN as frame bytes, only frames of sensorpack's form (6 data bytes, 11-bit identifiers). NMEA only the PSNS sentence. Modbus replies only. The serial wires do not leave the chip.

Next: Alan's build and card test.

### brg4-2 (29 Dec): on the card, PASS

Alan's build: WNS +8.946 ns, WHS +0.054 ns, unrouted nets 0. Card test (`tests/RESULT_card_2026-12-29.txt`): all parts right, 3.0 s. The serial wires are inside the chip, so UART framing is shown, but no pin or cable. In part 5 the card sent 68 of 90 where the simulation sent 64: what is replaced depends on when the frames arrive.
