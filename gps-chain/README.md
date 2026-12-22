# GPS chain

Cleaning a stream of GPS fixes with hardware only, on the Kintex-7 card (YPCB-00338).
Status and numbers are those of the core ledger entries #2203 to #2215 (copied in [`docs/LEDGER_EXTRACT.md`](docs/LEDGER_EXTRACT.md)); read them for the honest limits.

## How it works

1. A fix is one 32-bit word: type nibble (the time since the previous fix, as a code), 14 bits north and 14 bits east, in units of 1e-5 degree from a base point the host picks (about +-9 km north, +-5.5 km east).
2. The **front end** (`rtl/wf_hexn_gps_v3.v`) keeps a reference fix and the seconds since it, turns the distance to the reference into 12 yes/no wires (plausible, suspect, garbage at several speed limits) and lets the real **Hex-N detector bank** class them. After a gap it goes on probation until three fixes in a row agree.
3. The class travels with the fix to the **S-Core** (the wirefab grid routes every fix there).
4. The S-Core runs a small filter program (`jobs/gps_filter_v3.s`, add and shift only, one fix per job, state kept in far RAM) and returns one answer word: filtered position and rate buckets of the last 32 fixes.

## What has been shown (see the ledger for the details)

- Models (`model/`) on synthetic tracks and on real recorded bicycle GPS data (github ChrisvdHoorn/NMEA_message_GPS_data, MIT): output within a few metres of the recorded track with up to one fix in five bit-flipped; weaknesses: time gaps and the 14-bit range.
- Version 2 (no time codes) built (16.3 % of the card, timing met) and run on the card: 120 of 120 answers equal to the model.
- Version 3 (time codes): front end bench, S-Core job on the reference interpreter and a full simulated chip all pass; build and card run pending.

## Files and where they run

These are copies. The scripts expect the directory layout of the core repository, so run them there, from the paths in the last column.

| folder here | files | in the core repository (`S-Core_go`) |
|---|---|---|
| `rtl/` | `wf_hexn_gps_v1.v`, `_v2.v`, `_v3.v` | `s-core/wirefab/rtl/` |
| `jobs/` | `gps_filter_v1.s`, `_v2.s`, `_v3.s` | `s-core/programs/` |
| `model/` | `gps_chain_model_v1..v9.py`, `gps_vectors_v*.py`, `gps_real_v*.py` | `s-core/wirefab/tang/` |
| `build/` | `fused_image_v3.py`, `_v4.py` | `s-core/` |
| `build/` | `wfk7_fused_top_v10.v`, `_v11.v`, `run_vivado_wfk7_fused_v10.tcl`, `_v11.tcl` | `s-core/wirefab/k7/` |
| `card/` | `wffused_card_v20.py`, `_v21.py` | `s-core/wirefab/tang/` |
| `tests/` | `tb_wf_hexn_gps_v*.v`, `tb_wfgps_v*.v`, `wfgps_sim_v*.py` | `s-core/wirefab/tang/` |
| `tests/` | `test_gps_filter_v*.py` | `s-core/` |

Needed from the core repository and not copied: the grid generator `s-core/wirefab/tang/gen_grid_v53.py`, the Hex-N layer clones in `s-core/wirefab/rtl/hexn_l1/`, the S-Core adapter, the S-Core simulator and the card host code.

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
