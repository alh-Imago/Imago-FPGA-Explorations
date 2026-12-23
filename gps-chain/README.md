# GPS chain

Cleaning a stream of GPS fixes with hardware only, on the Kintex-7 card (YPCB-00338).
Licences: code MIT, hardware files CERN-OHL-P (`LICENSE`, `LICENSE-HARDWARE` at the root, copied from the core repository).
Status and numbers are those of the ledgers (one per build, one for the models; index in [`docs/README.md`](docs/README.md)); read them for the honest limits.

## How it works

1. A fix is one 32-bit word: type nibble (the time since the previous fix, as a code), 14 bits north and 14 bits east, in units of 1e-5 degree from a base point the host picks (about +-9 km north, +-5.5 km east).
2. The **front end** (`rtl/wf_hexn_gps_v3.v`) keeps a reference fix and the seconds since it, turns the distance to the reference into 12 yes/no wires (plausible, suspect, garbage at several speed limits) and lets the real **Hex-N detector bank** class them. After a gap it goes on probation until three fixes in a row agree.
3. The class travels with the fix to the **S-Core** (the wirefab grid routes every fix there).
4. The S-Core runs a small filter program (`jobs/gps_filter_v3.s`, add and shift only, one fix per job, state kept in far RAM) and returns one answer word: filtered position and rate buckets of the last 32 fixes.

## What has been shown (see the ledger for the details)

- Models (`model/`) on synthetic tracks and on real recorded bicycle GPS data (github ChrisvdHoorn/NMEA_message_GPS_data, MIT): output within a few metres of the recorded track with up to one fix in five bit-flipped; weaknesses: time gaps and the 14-bit range.
- Version 2 (no time codes) built (16.3 % of the card, timing met) and run on the card: 120 of 120 answers equal to the model.
- Version 3 (time codes): bench, reference interpreter and a full simulated chip pass; built (16.31 % of the card, timing met) and run on the card, 120 of 120 answers equal to the model (#2218).

## Builds

Each folder in `builds/` holds the exact files that one build used, as copies, so it stays the version of record for that build even when the core repository moves on. A new build gets a new folder.

| build | front end | S-Core job | top level / Vivado | state |
|---|---|---|---|---|
| `builds/stage1_bench_only` | v1 | v1 | none | bench and reference interpreter only (#2209, #2210) |
| `builds/wfgps` | v2 | v2 | `wfk7_fused_top_v10`, `run_vivado_wfk7_fused_v10.tcl` | built (16.30 % of the card, timing met) and run on the card, 120 of 120 equal to the model (#2211, #2214) |
| `builds/wfgps3` | v3 (time codes) | v3 | `wfk7_fused_top_v11`, `run_vivado_wfk7_fused_v11.tcl` | built (16.31 % of the card, timing met) and run on the card, 120 of 120 equal to the model (#2215, #2218) |
| `builds/wfgps6` | v3, keyed by the real class | v3 | none yet | step 6, sink-defined rules: whole chip in simulation, 8 of 8 fixes at the right sink (see its ledger) |
| `builds/wfgrp7` | none (unchanged grid) | none | none | step 7, sink groups: experiments in simulation, a scope and a key-rotation group that works (wfgrp7-1 to 4) |

Each build also has its own `LEDGER.md` (its history). Inside a build: `rtl/` front end, `jobs/` S-Core program, `build/` image builder, top level and Vivado script, `card/` card test, `tests/` benches and checks. Besides the builds: `model/` (the Python models and the real-data runs, shared by all builds, with its own `LEDGER.md`) and `docs/`.

The files are copies and the scripts expect the directory layout of the core repository. In the core repository they sit at: rtl in `s-core/wirefab/rtl/`, jobs in `s-core/programs/`, `fused_image_*` and `test_gps_filter_*` in `s-core/`, tops and Vivado scripts in `s-core/wirefab/k7/`, everything else in `s-core/wirefab/tang/`. Needed from there and not copied: the grid generator `gen_grid_v53.py`, the Hex-N layer clones in `s-core/wirefab/rtl/hexn_l1/`, the S-Core adapter, simulator and card host code.

## Run it (from the core repository, branch `S-Core_go`)

```
# model on real recorded data (unpack the three zips into /tmp/nmea first)
cd s-core/wirefab/tang && python3 gps_real_v2.py processed_2021_26_06_10_58
# S-Core job against the model on the reference interpreter
cd s-core && python3 test_gps_filter_v3.py 450
# card test of the model chain without hardware
cd s-core/wirefab/tang && python3 wffused_card_v21.py --selftest --n 120
```

The build and card routine (Vivado, loading SRAM only, never a bitstream that failed timing) is in the core repository's session notes and the ledger entries #2214 and #2215.

Part of [Imago-FPGA-Explorations](../README.md); related repositories are listed there.
