# From live page to builder: the order of work (Alan, 30 Dec 2026)

| step | what | state |
|---|---|---|
| 1 | interactive page, tied to the building: described, simulated, timing, loaded only if timing is met; and the same page on the simulated chip, so that the user sends data in its format and sees it come out | made: `picker/live_v3.py`, `picker/builder_v1.py`; simulated. Card pending |
| 2 | S-Core and explorable memory back in, on outs of the first wirefab | made: `wirefab-stack/builds/wfstk3`. First version passed on the card; the cured one (revision 3) simulated, card pending |
| 3 | the fork: one reading to several lines | |
| 4 | the fork together with internal functions | |
| 5 | scope of the full builder | when 1 to 4 have passed |

The builder is to be scoped only after the parts it would build from have run.
