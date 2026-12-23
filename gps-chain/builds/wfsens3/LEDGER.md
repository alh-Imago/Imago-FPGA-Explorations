# wfsens3 ledger

### wfsens3-1 (23 Dec): a job per id: adapter v4 with an id-to-job table, two sensor jobs, front end v3; tests and whole-chip simulation PASS; card build prepared, NOT built, NOT on the card

Alan (23 Dec 09:11): yes, start the job-per-id stage (scope: `../wfsens1/SCOPE_JOBTABLE_v1.md`, stage 1).

**Made (new in `wfsens3/`):**
- `jobs/sens_peak_v1.s` (peak hold with decay 1/64 per sample) and `jobs/sens_ema_v1.s` (low-pass, shift = the job's arg): RV32I, state kept in the job window (words 1 and 2 of the inputs), answer word = the input word's top byte plus the 24-bit result. `model/sens_jobs_model_v1.py` is the same arithmetic in plain Python.
- `rtl/wf_sc_adapter_v4.v`: adapter v3 of the core repository with ONE change: the job is chosen by the id (bits 31:28) of the arriving word from a fixed table of parameters (id to job, and per job IN_BASE, LEN_A and script address). `build/sc_top_k7_fused_v5.v` is the core's sc_top_k7_fused_v4.v copied with only the adapter and its parameters changed.
- `rtl/wf_id_front_v3.v`: front end v2 plus two parameters: JOBMASK (which ids are job ids) and JSLOT (the key slot of the S-Core route). Job ids always get key slot 0; other ids are unchanged.
- `build/fused_image_v5.py`: one class and window per job (ids 0 to 3 = jobs 0 to 3; ids 2 and 3 share the code of id 1 as clones with their own window and shift), one script per job at 0x100 + 0x80 x job, results at 0x1000. 100 code words of the 1024, 4 windows of 14 words of the 256.
- `build/wfk7_fused_top_v15.v`, `build/run_vivado_wfk7_fused_v15.tcl` (same safety rule: .bit only if timing met), `card/wffsens_card_v3.py`, `build/GRID_COMMAND.txt` (same grid as wfsens2, `build/gen_grid_v54.py` copied unchanged).

**Checks run (results in `tests/RESULT_*`):**
1. `test_jobs_iss_v1.py`: both jobs under the S-Core reference interpreter against the Python model, state carried between words: 400 words (motor, temperature, pressure from the sensorpack, plus edge values), 0 differences.
2. `tb_front_v3_v1.v`: v3 with JOBMASK 0 equals v2 at every clock; with job ids 0 to 3, 73 job words all get key slot 7 (the test value) and the data frame is the word, the 227 other words get v2's key: 0 errors.
3. `tb_adapter_v4_v1.v`: v4 with a one-job table equals core v3 at every clock; with a four-job table each of 24 words lands in its job's window, the batch starts at its job's script, and the answer comes back: 0 errors. With the table deliberately wrong (id 1 mapped to job 2) part B reports 12 errors, so it can fail.
4. Rule check of the four scripts with the batch plan executor (no rule violated).
5. **Whole-chip simulation** (`wfsens3_sim_v1.py`, real S-Core, grid made by gen_grid_v54 `--rsel 5`, front end v3, adapter v4; the host writes only sink table words: ID 0x10 at the S-Core input cell 113 and ID 0x10 + slot at the other sinks). Two runs, words taken from the sensorpack workshop scenario: run a = ids 1, 1, 0, 0, 5; run b = ids 2, 3, 2, 4. All 9 words PASS: every job word's answer equals the Python model with the state carried (the second word of id 1 and of id 2 differ from their input and equal the model), arrived at 127 via the S-Core; the plain words (ids 4, 5) arrived unchanged at their sinks, not via the S-Core. Clocks: job words 10,686 to 11,829 (fewer than the 47,000 of the GPS job, because this code is smaller), plain words 1,858 and 1,864.

**What this shows:** one S-Core, one route, four different jobs chosen by the id, each with its own state. **What it does not:** it is not built, not on the card, no size or timing known; the table (which ids are job ids, which job each id uses) is fixed when the chip is built, not loaded by the host; one job at a time (the loop waits for each answer); two simulation runs of 4 and 5 words, not a long run; id 3 in the scenario is a constant (a switch), so its filter only shows a constant; the jobs are test filters, not tuned.

Next: package for Alan (grid folder, build, load, card test), then the host-loadable id table (target kind, job or sink, protocol bits).

### wfsens3-2 (23 Dec): built, timing met; not yet on the card

Alan ran the Vivado script (`run_vivado_wfk7_fused_v15.tcl`, 16:54): LUT as logic **51,310** (17.18 % of 298,600), slice registers 27,634 (4.63 %); WNS +2.440 ns, WHS +0.055 ns, 0 failing endpoints of 73,291, unrouted nets 0, so the script's own rule wrote the bitstream (SRAM load only). Against wfsens2 (50,527 LUTs, 27,605 registers): +783 LUTs and +29 registers for the id-to-job table in adapter v4, the job mask in the front end and the S-Core top's extra address muxes. Those three changes were not built separately, so the +783 is not split between them. Under the 80 % limit.

Not yet shown: the card test (`wffsens_card_v3.py --n 120`). Until Alan pastes it, nothing about the card is claimed.

### wfsens3-3 (23 Dec): card test PASS 120 of 120

Alan loaded `wfsens3.bit` (SRAM only, timing had been met) and ran `wffsens_card_v3.py --n 120` (16:55): **JOB PER ID CARD RESULT PASS words=120 bad=0**. S-Core image of 412 words written and read back (4 jobs). 104 sensorpack words (ids 0 to 5, of the 691 the scenario made) and 16 synthetic words (ids 6 to 9); 86 of the 120 were job words (ids 0 to 3), all answered via the S-Core at cell 127 (86 words) and equal to the Python model of their id with the state carried from word to word. The 34 plain words arrived unchanged at the sink their id and member name (cells 57, 59, 61, 63, 73, 75, 77, 79, 80, 82, 96, 98), none via the S-Core. 13 first arrivals searched = 13 key slots used (the job route counts as one); the rest replayed. Clocks: job words 10,685 to 11,822 (simulation 10,686 to 11,829), plain first arrival 1,858 to 1,879, repeat 1,861 to 1,882. Loop 0.055 s, 0.5 ms per word.

What it shows: the id table in the adapter works on the card as in simulation; four jobs on one S-Core each keep their own state, and the plain ids still route to their sinks in the same run. What it does not: real devices (the words are simulated by the sensorpack), tuned filters, a table loaded by the host (still fixed at build time), several jobs in flight at once. One run, one data set; the card was freshly loaded, so job state started at zero.
