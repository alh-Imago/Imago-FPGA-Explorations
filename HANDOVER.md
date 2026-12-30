# Handover (30 Dec 2026): where the work stands, for a new chat

Alan is not a programmer and often dictates; explain plainly. Read this, then `bridges/docs/PLAN_BUILDER_v1.md`, then `wirefab-stack/builds/wfstk3/README.md` and `LEDGER.md`. The rules of work are in `CLAUDE.md` of the core repository (Imago-Unicell, branch S-Core_go).

## Done
- Steps 1 and 2 of the order of work. `wfstk3` is on the Kintex card, PASS: protocol lines in and out, two joined wirefabs, an S-Core, an explorable memory.
- `bridges/picker/`: interface picker, protocol library, live page (`live_v3.py`), one-command build (`builder_v1.py`). They take the descriptions of wfstk2 and wfstk3.

- Step 3: `wfstk4`, a splitter at the entrance with a table, PASS on the card (30 Dec). 73,374 LUTs.

## Next
0. Proposed first: one real outside wire, into the Tang Nano 20K; the Kintex card has no free pins. It is also step 1 of the small box (`bridges/docs/SMALL_BOX_v1.md`).
1. Step 4: splitting inside the fabric together with internal functions. Needs a grid cell that both holds routes and splits; the present generator (`gen_grid_v54.py`) refuses `--hold` with `--fork`.
2. The designer front end (Alan, 30 Dec), and step 5, the scope of the full builder.
3. The live page does not know the splitter yet.

## Still open
See the last entry of `wirefab-stack/builds/wfstk3/LEDGER.md` for what is not checked.
- `wfstk1`, part 3 on the card gave 2,320 clocks where 1,873 were expected; a pause of the PC is suspected, not proven.

## Working with it
- Simulation needs Verilator 5 (`apt-get install verilator`), the core repository beside this one or `CORE` set to its `s-core`. A whole chip: 5 minutes to compile, 15 to 25 to run on a machine with two processors. Run at most two at a time.
- Whole chip: `wirefab-stack/builds/wfstk3/tests/chip_sim_v3.py --n 1`. Planted faults: `tests/broken_copies_v3.py`. Live page: `bridges/picker/test_live_v3s.py`.
- Alan runs Vivado and the card. Give him complete blocks that begin with `git pull`; the ones in the README of wfstk3 are right. The bitstream goes into SRAM only, never flash.
