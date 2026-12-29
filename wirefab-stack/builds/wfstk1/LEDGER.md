# Build wfstk1: log

### wfstk1-1 (29 Dec 2026): the live way in, a name of 8 bits, and joined wirefabs, simulated: PASS

Alan (29 Dec) said yes to: a channel number for 256 names; the last reading of a "newest only" channel kept (that is picker-8, in `bridges/picker`); and to my third question, whether words enter only at the first wirefab or also at others, which I had asked badly as an either-or. Taken as my recommendation: one entrance to begin with. And his idea: the low bits, used for guidance today, can still be used, but as grouped values. That became the name {channel, group}, see the README. It also answers how the first wirefab can know where to send 256 names with a table of 16.

Made: live way in for a generated grid (step 1 of `bridges/docs/PLAN_JOIN_v1.md`), the joint, a front end that looks at group or channel, a generator for the whole chip. The grid itself, its cells and header engine are unchanged.

Results, whole chip with the script meant for the card (`tests/RESULT_sim_2026-12-29.txt`), clocks at 50 MHz:

| | `wfstk1`, 2 wirefabs | `wfstk4`, 5 wirefabs |
|---|---|---|
| 256 names, each word at its own out, unchanged, in order | right, 31 outs | right, 76 outs |
| direct outs only | 1,873 clocks a word | 1,872 |
| all through one joint | 1,885 | 1,870 |
| all outs mixed | 1,873 | 1,866 |
| one word alone, to a direct out | 2,207 clocks | 2,207 |
| one word alone, through a joint | 3,284 clocks | 3,269 |
| a stopped wirefab: 40 words | none lost, the entrance waits | the same |
| an out that does not exist | the word comes back, marked | the same |

- The pace is that of today's uploaded lists (about 1,867), so the live way in costs nothing that matters. The first wirefab sets it: about 26,700 words a second. Stacking gives more outs, not more pace.
- Five chips with a planted fault: all noticed.
- Size by yosys, one grid alone: 8 x 8 about 15,200 LUTs, 16 x 8 about 25,400. So `wfstk4` is near 86,000 by that count, below a third of the chip. Vivado decides, also about timing.

Wrong on the way: the test script waited without end when a joint did not hold the wirefab in front, found by one of the planted faults.

Limits:
- Simulation only. No Vivado run yet. The set-up link is faster in the simulation than on the card.
- One stopped wirefab in the end stops all others, because the entrance waits for the word that can not go on.
- No S-Core, no explorable memory. Their part of the front end reads the channel; for S-Cores on the first wirefab it must read the group.
- One word goes to one out; the fork is not in this grid.
- The protocol code is no longer in the word. The bridges still write it there, so a bridge can not be put in front until it writes the group instead.

Next: card test of `wfstk1`, then a bridge in front of the entrance.

### wfstk1-2 (29 Dec 2026): on the card, PASS

All nine parts right (`tests/RESULT_card_2026-12-29.txt`). Joined wirefabs, the live way in and names as {channel, group} have run on the Kintex card. The clocks are those of the simulation to the last one, but for part 3: 2,320 a word, not 1,873. The timing figures of the build were not pasted; the script writes a .bit only if timing is met.

About part 3: the difference is 1.33 ms over the stretch that is measured. The script sent the 200 words in two batches, so one pause of the PC between them would do it: the entrance ran empty. Not proven. The script now loads all words before it opens the entrance; the next card run will show it.
