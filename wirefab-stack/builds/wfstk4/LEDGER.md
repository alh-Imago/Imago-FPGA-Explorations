# Log of build wfstk4

### wfstk4-1 (30 Dec 2026): a splitter at the entrance, simulated

Step 3 of the order of work. What it is and why it is built this way: [README](README.md). Card pending; timing not known.

- **Whole chip** (`tests/RESULT_sim_2026-12-30.txt`, card script, 1 round): all 17 parts right. Readings on up to three lines in three protocols; raw and filtered value of one reading on two lines; an answer on two lines; words of the PC through splitter and S-Core; a line of the table changed while the chip runs, and back; the rush of 120 words; the memory with 393 words in 15 rows.
- **The entrance alone** (`tests/RESULT_entrance_2026-12-30.txt`), cut out of the generated chip: 54,271 words at random moments, each once and in order; five faults noticed, among them a queue looked up one clock too late, which the whole chip would seldom show.
- **Standstill** (`tests/RESULT_standstill_2026-12-30.txt`): see the README. The model has smaller queues than the chip, so that all orders of events can be gone through.
- A fault in the card script on the way, not in the chip: table and player of the lines share a register of the cable, and a reply that has been read but not confirmed is shown again to whoever asks next. The script now ends the conversation before it hands the register over.

Limits: 16 lines in the table; a reading of a line can not be copied to the S-Core in this version; 16 names of readings and copies together in the test.

### wfstk4-2 (30 Dec 2026): first run on the card: 14 of 17 parts right, then a FAIL, probably of the test

Timing was met (the bitstream was written and loaded; the figures were not sent). Parts 1 to 14 were right, the splitter and the change of its table among them. Part 15, everything together, failed: single bytes of `plant` had not reached the PC.

Suspected, not proven: the test player's queue to the PC (1,024 entries) overflowed. By a rough count this part gives some 2,400 entries in 12 rounds, against 1,300 in wfstk3, and the cable is slower than that. The simulation has a fast cable, so it could not show this. The script now sends this part three rounds at a time and says how many bytes the player lost. In simulation it is right (5 rounds, 17 parts). To be run on the card with the same bitstream.

Planted faults so far: four of the first five noticed. **Not noticed: answers that wait for the S-Core's queue like other words.** The model says that this can come to a standstill, so the test has a gap: it does not send enough readings whose answers go back in. The chip as built does not have this fault; the model finds no standstill for it. The gap is to be closed.

### wfstk4-3 (30 Dec 2026): on the card, PASS

Same bitstream, script of wfstk4-2 (`tests/RESULT_card_2026-12-30.txt`): all 17 parts right in 12 rounds, the table changed while the chip ran, 964 words in the memory. Part 15, sent in portions, was right and the player lost nothing. That fits the suspicion of wfstk4-2, an overflow of the player's queue, but the loss itself was not measured in the failed run. Step 3 of the order of work is done.

Size: 73,374 LUTs (24.57 %), 46,073 registers (7.71 %), 117 block RAM tiles (12.25 %). WNS and WHS were not sent; the bitstream is only written when timing is met.

A run between the two failed in part 1 with sequence jumps: the bitstream had not been loaded again, and the chip still knew the numbers of the run before. The script now says so.

Open: the test gap of wfstk4-2 (answers that wait for the S-Core's queue).
