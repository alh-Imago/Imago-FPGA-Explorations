# Build wfstk2: log

### wfstk2-1 (29 Dec 2026): protocol lines on both sides of joined wirefabs, simulated: PASS

Alan (29 Dec): yes to a bridge in front of the joined wirefabs. This is steps 2 and 3 of `bridges/docs/PLAN_JOIN_v1.md`: IN halves at the entrance, OUT halves at the outs.

Whole chip in simulation with the script meant for the card (`tests/RESULT_sim_2026-12-29.txt`):
- The full traffic of the interface picker with its model, 12 parts: every unit, edge values, all lines at once, damaged messages, long bursts, stopped lines, one slot, the newest kept. Every message came out right at its line, or was reported.
- Part 13: 36 words of the PC to 14 other outs and 18 readings of the lines at the same time, right. Up to 15 words waited at the joint, which has 16 places.
- Eight names in two groups, with channel 0 and channel 9 in use in both groups.
- Five chips with a planted fault: all noticed.

Decided in the design: a buffer for each line out, after the wirefab. The split is the wirefab's.

Wrong on the way, all in tests:
- A part of `test_design_v3.py` took two readings of different lines and expected them to compete for one slot. That holds for the picker's shared buffer, not here. It now takes two of one line; the picker's designs pass as before.
- One planted fault was none: it changed outs over within one line. Replaced.
- One fault was only noticed by a crash of the script; it now says what is wrong.

Limits:
- Simulation only. All lines are played by the PC, no outside wire. The CAN link is still the stand-in.
- 16 names at most in one specification, because the test model has 16. The chip itself has no such limit.
- A name goes to one line out (there to four addresses). To send it to two lines needs the fork, step 4 of the plan.
- The PC must load the tables of the wirefabs after every power-up. The lines have their settings from the start, the wirefabs do not.
- The live page (`bridges/picker/live_v2.py`) does not know this chip yet.
- No S-Core and no explorable memory.

Next: card test. Then the fork, or the S-Core and memory: Alan's choice.

### wfstk2-2 (30 Dec 2026): on the card, PASS

WNS +4.591 ns, WHS +0.024 ns, unrouted nets 0; all 13 parts right (`tests/RESULT_card_2026-12-30.txt`). Modbus, PSNS text and CAN frames have gone in, through two joined wirefabs, and out in other protocols, on the Kintex card. The buffer that keeps the newest reading (`brg_obuf_v3`, picker-8) has thus run on the card too, in this chip. The outside lines are played inside the chip.

The Vivado script now notes its figures and the version of the description in `timing_result.txt`, and removes the old result and bitstream when it begins, so that nothing old can be loaded by mistake. The card script and the simulation note their results for the live page.
