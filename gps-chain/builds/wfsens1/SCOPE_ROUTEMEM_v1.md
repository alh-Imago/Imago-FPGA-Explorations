# Scope: several sinks per id (grouping, load balancing) by a wider route memory

Scope only (23 Dec 2026): nothing built, nothing simulated. Alan's idea (23 Dec 07:33): ids tied to a table, which allows grouping of sinks, "to allow a degree of load balancing".

## What exists (read from the files)
- wfgps6 spread a class over two sinks by a 1-bit member that rotates in the key: key low nibble `{class[1:0], 0, member}`; each of the 16 key slots has its own sink table ID (0x10 + slot). Card test PASS (wfgps6-3): the two members of the suspect and garbage groups used in turn.
- wfsens1 uses the whole low nibble for the channel id (16 ids = 16 slots), so it has no member bit: one sink per id.
- `gen_grid_v53.py`: `--rsel N` is limited to 2..4 (4, 8 or 16 stored routes). The slot words sit in the grid RAM at 0x40 + 4 x slot (3 words each), 0x40..0x7F for 16 slots; the tables are at 0x100 + cell and the sources at 0x200 + cell (--ram10). The card scripts also use 0x34..0x37 and the config words 0xC0, 0xC1.

## The change
1. **gen_grid_v54.py** (clone of v53, v53 left as it is): `--rsel 5` = 32 stored routes (slots 0x40..0xBF: it ends one word before the config word 0xC0, so it fits, but ONLY if nothing else in the grid uses 0x80..0xBF in this mode: to be checked in the generator and by simulation, not assumed). `--rsel 6` (64 slots) does not fit that RAM layout.
2. **Front end wf_id_front_v2.v**: parameter MB (member bits, 0 = v1). Key low bits `{member[MB-1:0], id[4-MB:0]}`: MB 1 = 16 ids x 2 sinks, MB 2 = 8 ids x 4 sinks (needs `--rsel 5`: 5 bits = 32 slots; MB 1 with 16 ids uses all 5 bits). One rotating counter per id (rotates the member in turn, as wfgps6 did per class). Parameter default MB 0 gives exactly v1 behaviour (by construction: to be shown in the simulation).
3. **Host rules**: the table word of each sink holds ID 0x10 + slot, as in steps 6 and 7. Nothing else to write.

## What it does and does not give
- Gives: an id's words go to its sinks in turn (round robin). This spreads the load evenly if the sinks are equal.
- Does not give: true load balancing. Round robin ignores how busy a sink is, so a slow consumer still holds up its share. "Whichever sink is free" (O2 of the step 7 scope) needs several words in flight and a second consumer: a larger change, not part of this.
- The loop is strictly serial, so with plain sinks (1,885 clocks a word) there is nothing to balance yet; the benefit shows when the sinks are slow or when each member is an S-Core input (see SCOPE_JOBTABLE_v1.md).

## Tests to do (in this order)
1. Regression: gen_grid_v54 with `--rsel 4` must write a grid file identical to v53's for the same options (byte for byte), so every proven build is unaffected.
2. Simulation like wfsens1-1 with `--rsel 5`, MB 1: 16 ids, 2 members each, 3 words per id; each word at the member its counter names; repeats replayed (first-arrival bit); then MB 2 with 8 ids x 4 members.
3. Vivado build and card test as for wfsens1 (size, timing, then the card).

## Unknowns
Whether 0x80..0xBF is free in every mode the generator can produce; the LUT cost of one more select bit (expected small, not measured); the first-arrival search time with 32 sinks on the grid.

Order: after the wfsens1 card result. Cost to try: one generator clone, one front end clone, one simulation of about 8 minutes.
