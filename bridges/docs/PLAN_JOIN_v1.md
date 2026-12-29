# Joining the bridges to the wirefab: order of work (28 Dec 2026)

Alan (28 Dec, evening): if the wirefab side holds, add the other parts: S-Core, explorable memory, splitters. A further step of his own may follow, after some research.

Start from the chip of `explorable-memory/builds/xmem6`: wirefab, S-Core jobs, id table and explorable memory, together on the card, PASS. So two of the parts are already joined.

| step | what | done when |
|---|---|---|
| 0 | log Alan's card run of `brg3` | done: PASS (brg3-2) |
| 1 | a live way in: a queue in front of the grid, so that a word starts its own run. Today the PC uploads a list and the grid works through it | whole chip in simulation: words from the queue arrive as uploaded ones do; a full queue is reported |
| 2 | Modbus IN half on that queue | Modbus frames in, right readings at the sinks, in the memory and through the S-Core jobs; damaged frames stopped |
| 3 | an OUT half with its buffer at the sinks | Modbus in, through the wirefab, CAN or NMEA out |
| 4 | the fork in the Kintex grid, and a second sink for a stored route | one reading to two outs through the fabric; brg3's stand-in no longer needed for that |
| 5 | all of it in one build | card test |

Each step is simulated as a whole chip first, and built on the card before the next.

Known in advance:
- JTAG user register 4 is used by the memory and by the bridge tests. They have to share it.
- The grid takes one word at a time: about 1,870 clocks for a plain word, up to about 11,800 through the S-Core. Modbus at 115,200 baud brings one every 43,000 at most, so one line fits.
- The fork exists for the Tang's grid, with core cells the Kintex grid does not have. Step 4 is the largest unknown.

Added 29 Dec, late: **steps 2 and 3 are made and simulated** in `wirefab-stack/builds/wfstk2`; step 1 passed on the card.

Added 29 Dec, evening: **step 1 is made and simulated** in `wirefab-stack/builds/wfstk1`, with one entrance. For step 2 the bridges must write the group (bits 27:24) where they now write the protocol code.

Added 29 Dec, later: the same block as step 1 would also join one wirefab to the next (core repository, `s-core/wirefab/WIREFAB_STACK_SCOPE_v1.md`).

Added 29 Dec: step 1 gets several entrances from the start, with the merge of [`builds/brg4`](../builds/brg4/README.md) in front of the queue. The picker ([`SCOPE_PICKER_v1.md`](SCOPE_PICKER_v1.md)) needs step 1 for its wirefab link.
