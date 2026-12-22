# A second S-Core input: scope v1 (wfgrp7)

Written 22 Dec 2026. Scope only, nothing built. Read from `wfk7_fused_top_v11.v`, `wf_sc_adapter_v3.v`, the generator notes of `gen_grid_v53.py` (#2194 `--scret`, `--ports2`), `K7_BUILDS_AND_LOADING_v1.md` section 5. Marked where it is an estimate.

## What the chip has today

- One S-Core instance (`sc_top_k7_fused_v4`, 2 blocks of 8 slices in the GPS builds) with its own JTAG link on USER1, one adapter, one grid input sink (cell 113) and one answer source (cell 16 to sink 127).
- The grid generator knows two port pairs: `--ports` (the S-Core) and `--ports2` (the detector, cells 10 and 9). The loop's S-Core return (`--scret`: wait for the adapter's result, run the return header, take the answer) is written for the first pair only.
- The adapter takes one job window at a time: words in, one batch, words out.
- The loop waits for each S-Core answer before the next word (about 47,000 clocks per GPS fix against 1,900 for a plain sink).

## What a second consumer needs (three separate pieces)

1. **The chip side (moderate).** A second `sc_top_k7_fused_v4` instance with its own adapter, and its own JTAG chain: the first is on USER1 and the grid link on USER2, so the second would take USER3 (the Kintex has four user chains). The host tools address the S-Core by chain, so they need a chain argument. Size, from the fitted model of section 5 of `K7_BUILDS_AND_LOADING_v1.md` (LUT = 1,042 + 3,151 x blocks + 674 x slices): 1,042 + 2 x 3,151 + 16 x 674 = about 18,100 LUTs for one more instance of 2 blocks of 8 slices. ESTIMATE, from a fit made on other builds, not measured on this configuration. The GPS build is 48,699 LUTs (16.31 %), so the total would be about 66,800 (22.4 %), well under the 80 % limit.
2. **The grid side (large).** A third port pair (`--ports3`) in a new generator version, with the loop's route to it and the return of its answer (a second `--scret`). The loop code is the long, shared part of the generator and the two-pair assumptions run through it (return header at RAM 0x36, one answer sink, one result input). Not read in full here.
3. **Overlap in the loop (large, and the part that gives any speed).** Today a second consumer would sit idle: the loop issues a word and waits. To use two consumers the loop must issue the next word while the first S-Core is still working, collect answers in order, and know which consumer a word went to. This changes the loop's states and the record format.

## Where it would pay

- Two independent streams (two tracks, or one track per S-Core): each consumer gets its own stream in order, and state stays with its consumer. The group rotation of wfgrp7-4 would not apply (it breaks order).
- NOT one GPS track spread over two S-Cores: the filter's state travels in the job window, so alternate fixes on two S-Cores would be two separate filters.

## Recommendation

Do not build a second S-Core input yet. The speed-up needs piece 3 (overlap), which is a rewrite of the loop, and the first uses (two tracks) can be tried with the single S-Core by sending the tracks in turn. Pieces 1 and 2 are only worth doing together with piece 3. What can be done now with what exists is the step 6 and key-rotation build for the card (the build that follows this scope).

## Not known

- The exact LUT cost on this configuration (estimate above).
- Whether the host loader can be given a chain number without changes elsewhere (not read).
- How many lines of the loop assume one S-Core (not counted).
