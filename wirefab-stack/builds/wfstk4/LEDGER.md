# Log of build wfstk4

### wfstk4-1 (30 Dec 2026): a splitter at the entrance, simulated

Step 3 of the order of work. What it is and why it is built this way: [README](README.md). Card pending; timing not known.

- **Whole chip** (`tests/RESULT_sim_2026-12-30.txt`, card script, 1 round): all 17 parts right. Readings on up to three lines in three protocols; raw and filtered value of one reading on two lines; an answer on two lines; words of the PC through splitter and S-Core; a line of the table changed while the chip runs, and back; the rush of 120 words; the memory with 393 words in 15 rows.
- **The entrance alone** (`tests/RESULT_entrance_2026-12-30.txt`), cut out of the generated chip: 54,271 words at random moments, each once and in order; five faults noticed, among them a queue looked up one clock too late, which the whole chip would seldom show.
- **Standstill** (`tests/RESULT_standstill_2026-12-30.txt`): see the README. The model has smaller queues than the chip, so that all orders of events can be gone through.
- A fault in the card script on the way, not in the chip: table and player of the lines share a register of the cable, and a reply that has been read but not confirmed is shown again to whoever asks next. The script now ends the conversation before it hands the register over.

Limits: 16 lines in the table; a reading of a line can not be copied to the S-Core in this version; 16 names of readings and copies together in the test.
