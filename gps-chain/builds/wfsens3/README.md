# Build wfsens3: a job per id (stage 1 of `SCOPE_JOBTABLE_v1.md`)

The id routing of wfsens1/2 with an S-Core **job per sensor id**. The front end `wf_id_front_v3` sends words of the job ids (0 to 3) down one route to the S-Core input; the adapter `wf_sc_adapter_v4` reads the id of the arriving word and picks that id's job: its own window (so its own state), its own script. The answer comes back through the grid like any other result. Ids 4 and up still go to their sinks (two sinks per id, round robin) as in wfsens2.

| id | sensor (workshop scenario) | job | file |
|---|---|---|---|
| 0 | motor speed | peak hold with slow decay (1/64 per sample) | `jobs/sens_peak_v1.s` |
| 1 | temperature | low-pass filter, shift 2 | `jobs/sens_ema_v1.s` |
| 2 | pressure | low-pass filter, shift 3 (same code, own window) | `jobs/sens_ema_v1.s` |
| 3 | switch | low-pass filter, shift 1 | `jobs/sens_ema_v1.s` |

The jobs are test jobs (a low-pass and a peak hold), written to show the table, not tuned for any sensor. Their answers are checked against a plain Python version (`model/sens_jobs_model_v1.py`).

Status, tests, sizes and what is and is not shown: [`LEDGER.md`](LEDGER.md). Grid: [`build/GRID_COMMAND.txt`](build/GRID_COMMAND.txt) (the same grid as wfsens2). Scope of the next stages: [`../wfsens1/SCOPE_JOBTABLE_v1.md`](../wfsens1/SCOPE_JOBTABLE_v1.md).
