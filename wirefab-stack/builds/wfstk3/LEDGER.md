# Log of build wfstk3

### wfstk3-1 (30 Dec 2026): S-Core and explorable memory back in the joined wirefabs, simulated

Step 2 of the order of work (`bridges/docs/PLAN_BUILDER_v1.md`). The chip of wfstk2, with an S-Core on group 0 of the first wirefab and an explorable memory that hears every word that arrives. Card pending; timing not known.

**Simulation** (`tests/RESULT_sim_2026-12-30.txt`, whole chip, card script, 6 rounds): all 16 parts right. In them: readings of the lines through peak hold and two low passes to their lines; words of the PC through a third; everything at once; a flood; and the memory read back, 507 words in 12 rows, every value and order right.

**A standstill, found by the test and cured.** In the order it happened:

1. The first version let answers of the S-Core enter first, and I took that to be enough. 15 parts were right, and so was a flood of 60 words. The planted faults showed that the test was too weak: two of them were not noticed.
2. With a flood of 120 words the good chip stopped for good. While a job runs, other words take the last place at the entrance; then the answer waits for the entrance, the S-Core for the answer, the wirefab for the S-Core, the entrance for the wirefab.
3. The first cure, one place at the entrance only for answers, was not enough. Watched inside, the chip stood with 15 words at the entrance, 15 in the queue of the S-Core and one answer between them. The wirefab can have a second word on its way when the S-Core's queue closes, so a word taken by the S-Core does not always let one leave the entrance.
4. `tests/standstill_v1.py` goes through every order of events of a small model of the three: with none or one place kept there is a standstill, the latter exactly the state seen in the chip; with two or three, none. The design keeps two (`rtl/wf_joint_v2.v`, revision 3 of the description).

The model assumes the queues and the wirefab as they are here (16 places, "room" below 15, at most two words on their way). A chip with other sizes needs it run again.

**Limits.** The S-Core does about 1,000 jobs a second here; under a longer rush, words wait at the entrance and hold up all others. The memory listens only; it is not a place a word can be sent to. One S-Core, 16 jobs' worth of channels, 16 rows. The outside lines are played by the PC.

### wfstk3-2 (30 Dec 2026): the first version on the card, PASS; it still had the standstill

Alan's run at 19:18 (`tests/RESULT_card_rev1_2026-12-30.txt`): revision 1 of the description, the card script with 15 parts, 12 rounds: all right. Among them 84 readings of the lines through the S-Core with 60 words of the PC at the same time, and 596 words in the memory. The S-Core and the explorable memory have thus run inside joined wirefabs on the Kintex card. WNS and WHS were not sent with it; the bitstream is only written when timing is met.

This version stops for good under a longer rush (wfstk3-1), which this script did not try. Revision 3 is to be tested with the script of 16 parts.

### wfstk3-3 (30 Dec 2026): the cured version on the card, PASS

Revision 3, Alan's run at 19:48 (`tests/RESULT_card_2026-12-30.txt`): WNS +2.908 ns, WHS +0.051 ns, unrouted nets 0; all 16 parts right. In them the rush of 120 words for the S-Core with readings of the lines among them: every queue full, nothing lost, no standstill; and 722 words in the memory, every value and order right. Step 2 of the order of work is done.

Decision (Alan, 30 Dec) for step 3: the destination of the second leg of a splitter is fixed by a table, not carried in the word.

### wfstk3-4 (30 Dec 2026): planted faults and the live page, simulated

- **All eight planted faults are noticed** (`tests/RESULT_broken_copies_2026-12-30.txt`), among them none or one place kept for answers. A first run had passed one of them wrongly: the copy had used a cached generator and was a good chip. The script now leaves caches out and checks that the fault is in the Verilog.
- **Live page on this chip** (`bridges/picker/test_live_v3s.py`, `tests/RESULT_sim_live_2026-12-30.txt`): random messages and words, also through the S-Core, none different from the model; the memory read back right; three planted faults noticed; the wishes of the page through the local server. The test found a false alarm: reading the memory while a message was still on its way; the page now waits until all has arrived.
- Not done: the live page with the card, and a look at the page in a browser for this chip.

### wfstk3-5 (30 Dec 2026): the live page with the card, first look

Alan opened the live page on revision 3 on the card and sent one message from each line in (value 1250, seen in his screenshot): 3 in, 4 out, 0 differences. `meters` 1 arrived at `panel` 1 after 4.44 ms, `gps` 0 at `panel` 2 and 3 after 4.70 and 4.83 ms, `vehicle` 257 at `logger` 513 after 2.16 ms. The picture with S-Core and memory shows as meant. None of the three goes by way of the S-Core, and the memory was not read, so these two are not yet seen on the page with the card.

### wfstk3-6 (30 Dec 2026): the live page with the card, S-Core and memory seen

Alan sent 1000 and 2000 through `gps` 7 and 500 and 300 through `vehicle` 258. Out came 1250 as the last value at `plant` 21 (low pass, shift 2) and 493 at `panel` 4. The memory, read from the page, held all seven names that had passed, before and after the S-Core (1000, 2000 and 1000, 1250; 500, 300 and 500, 493), and the page found every row right. With this the live page is used in full on the card.

I had told him to expect 500 at `panel` 4. That was my mistake: this peak hold sinks by 1/64 of itself at each new reading (build wfsens3), 500 to 493. The label on the page now says so; the chip is unchanged (same Verilog).
