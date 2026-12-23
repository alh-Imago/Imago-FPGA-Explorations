# wfsens2 ledger

### wfsens2-1 (23 Dec): 32 stored routes: generator gen_grid_v54 (`--rsel 5`), front end wf_id_front_v2 with member bits, tests PASS, whole-chip simulation PASS (MB 1 and MB 2, 40 words each); card build prepared, NOT built, NOT on the card

Alan (23 Dec 07:47): start with the 32 stored routes (scope: `../wfsens1/SCOPE_ROUTEMEM_v1.md`).

**Is the slot area free?** Read from the generated grid (v53 reproduced the grid sent for wfsens1 byte for byte, then listed every master of the grid RAM): the host state machine uses fixed addresses 0x00 to 0x03, 0x34 to 0x38 and a few more below 0x40, the slots at 0x40 + 4 x slot, and 0x200 (the source word); the header engine reads its script entries at addresses from the base 0 upwards (below 0x40 for the scripts in use); the table sweep reads 0xC0, 0x100 + cell and 0x200 + cell. So 0x80 to 0xBF is not used by the generator's own logic. The 32 slots end at 0xBF, one word before the config word 0xC0; the generator now asserts this. (Cards scripts write 0xC0, 0xC1, 0x34 to 0x37 and page-1 table words; none lies in 0x40 to 0xBF.)

Made (new in `wfsens2/`): `build/gen_grid_v54.py` (a copy of the core's gen_grid_v53.py, which is untouched: `--rsel` 2..5 and the slot-area assertion; takes wfgrid_prog_v1 from the core repository); `rtl/wf_id_front_v2.v` (parameter MB 0..3: key low 5 bits = {member, id}, one counter per id counts the words of that id and so rotates the member; MB 0 = v1); `build/wfk7_fused_top_v14.v` (MB 1) and `build/run_vivado_wfk7_fused_v14.tcl`; `card/wffsens_card_v2.py`; tests; copies of fused_image_v4.py and the idle GPS job; `build/GRID_COMMAND.txt`.

Checks run (results in `tests/RESULT_*`):
1. `regress_gen_v54.py`: the grid files of v54 and v53 are **byte for byte identical** for `--rsel` 2, 3 and 4 (option sets valid for each), the `--rsel 5` file differs and carries DSELW = 5, `--rsel 6` is refused. PASS. So every proven build's grid is unaffected.
2. `tb_front_equiv_v1.v`: wf_id_front_v2 with MB 0 against wf_id_front_v1, 400 random words with random pauses, every output signal equal in every clock (45,510 clocks): 0 differences.
3. `tb_front_rot_v1.v`: MB 1, 2 and 3, 300 random words each, key low 5 bits equal to {member, id} from a behavioural model, higher key bits zero, data frame equal to the word: 0 errors in all three. A deliberately wrong expectation gives 300 errors, so the test can fail.
4. Whole-chip simulation (`wfsens2_sim_v1.py`, real S-Core, grid made by gen_grid_v54 `--rsel 5` with 32 sink cells, key slot = member x 2^IDB + id): 40 words each (8 from the sensorpack scenario, ids 0 to 5, then synthetic words so every one of the 32 sinks is used). **MB 1 (16 ids x 2 sinks): PASS**, **MB 2 (8 ids x 4 sinks): PASS**: record done, not bad, count 40, testbench errs 0; every word delivered unchanged at the sink its id and member name (40 of 40 each), none via the S-Core, the 32 first arrivals of key slots searched, the 8 repeats replayed, 1,858 to 1,882 clocks per word (wfsens1: 1,858 to 1,879).
5. Card script v2 selftest (against a model card): 120 of 120.

Limits and honest points: round robin per id, not load balancing by how busy a sink is; the counters are not cleared between host runs (the card test must follow a fresh load, as the route memory also does); with MB 2 only ids 0 to 7 are meaningful (ids 8 to 15 alias onto 0 to 7); the simulations are 40 words each, one data set; no size or timing figure, the Vivado script v14 is untested; real sensorpack words appear only for ids 0 to 5. The build for the card is MB 1.
