# Ledger: build brg2 (Modbus in, NMEA out, several outs)

### brg2-1 (28 Dec): written and simulated

Alan (28 Dec): NMEA next, then CAN; his worry: one Modbus unit could translate to several CAN units or outs. So copies are in from this build on. He pointed out that the split belongs in the wirefab design. That is right for different outputs: the fork (core ledger #2038, #2042) gives one result to two sinks and is proven on the Tang. The grid now used on the Kintex has no fork cells, and this chip has no wirefab, so `brg_fan_v1` stands in for it. Several unit numbers on the same line stay a matter for the OUT half: there is only one line to send on.

Checks here (`tests/RESULT_sim_2026-12-28.txt`):
- The bridge alone against the Python model: 472 readings to all three lines, every edge value on every channel, the text equal to sensorpack's own writer and read back by its reader; then 763 readings with random routes, closed channels, channels without a route and damaged frames. Nothing lost, every refusal reported. 14 broken copies, all caught; one was not at first, because no channel used only the last entry of its list, and the test now has that case.
- The whole test chip with the card script over a simulated JTAG cable: all four parts right.

Size by yosys: NMEA half about 200 LUTs, copying stage about 50 and 84 as RAM, the whole port about 1,300 and 240 as RAM.

Limits: simulation only. The NMEA sentence is sensorpack's own, not a standard one such as GPGLL; a position needs two readings in one sentence, which is not made yet. A queue of 32 words for each line holds the largest burst this test can send (28 copies); a steady stream that asks more of a line than it can carry will still overflow, and that is counted.

Alan's idea for the queue (28 Dec), for the CAN step: the number of outs is known, so keep the reading once in the buffer on the way out, linked to the outs it still has to go to (say 2 and 4), and set the depth by the number of outs: two for two, three for three. See `../../docs/SCOPE_v2_CAN.md`.

Next: Alan's build and card test; then CAN.

### brg2-2 (28 Dec): on the card, PASS

Card test (`tests/RESULT_card_2026-12-28.txt`): all four parts right, the same counts as in the simulation, 2.3 s. The bitstream is only written when timing is met; the figures are not in yet. The bytes came and went over JTAG, not over serial lines.
