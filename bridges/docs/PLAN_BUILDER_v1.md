# From live page to builder: the order of work (Alan, 30 Dec 2026)

| step | what | state |
|---|---|---|
| 1 | interactive page, tied to the building: described, simulated, timing, loaded only if timing is met; and the same page on the simulated chip, so that the user sends data in its format and sees it come out | made: `picker/live_v3.py`, `picker/builder_v1.py`; simulated. Card pending |
| 2 | S-Core and explorable memory back in, on outs of the first wirefab | made: `wirefab-stack/builds/wfstk3`. On the card, PASS (30 Dec) |
| 3 | the fork: one reading to several lines. The destination of the second leg is fixed by a table (Alan, 30 Dec) | made: `wirefab-stack/builds/wfstk4`, a splitter at the entrance. On the card, PASS (30 Dec) |
| 4 | the fork together with internal functions. Needs a grid cell that both holds routes and splits; the present generator does not combine them | |
| 5 | scope of the full builder | when 1 to 4 have passed |

The builder is to be scoped only after the parts it would build from have run.

## Beside it: the small box (Alan, 30 Dec 2026)

A small box with an FPGA, an ESP32 and daughter boards as a home for these designs: [scope](SMALL_BOX_v1.md). Nothing built. Its first step, **one real wire, into the Tang Nano 20K** (the Kintex card has no free pins), is proposed as the next piece of work, before step 4.

## Before the designer front end: the MAN files (Alan, 31 Dec 2026)

The form needs to know the boards: sizes, clock, pins, places, what must not be joined. That is now in [`man/`](../../man/README.md), for any target. First target of the front end: the Tang, so that a form filled in for rw4 gives a build that passes as rw4 did (proposed, not yet confirmed by Alan).

**The front end, in Alan's shape (31 Dec): [scope](SCOPE_FRONT_END_v1.md).** Page 1: board, questions, Verilog, build, load. Page 2: live values, meaning, log, test, a simple page, and a way in for the user's own page.
