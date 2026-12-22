# Imago FPGA Explorations

Speculative applications of the Imago systems on FPGA hardware, kept apart from the core architecture.

The core work (UniCell, the S-Core, the wirefab and their numbered ledger) lives in
[alh-Imago/Imago-Unicell](https://github.com/alh-Imago/Imago-Unicell), branch `S-Core_go`.
That repository stays the source of truth for the ledger, the shared tools (assemblers, simulators, card host code)
and the Vivado and card routines. This repository holds the applications built on top of it.

## Layout

One folder per design. Inside each design: `builds/` (one folder per build, holding the exact files that build used: `rtl/` Verilog, `jobs/` S-Core programs, `build/` top level and Vivado script, `card/` card tests, `tests/`), `model/` and `docs/`.
The root stays this README, the two licence files, `.gitmodules` and `external/`.

Licences: MIT for code (`LICENSE`), CERN-OHL-P for hardware files (`LICENSE-HARDWARE`), the same as the core repository, so it stays open.

| folder | what it is | state |
|---|---|---|
| [`gps-chain/`](gps-chain/) | Cleaning a GPS track with hardware: a front end in front of the Hex-N detector bank classes each fix, an S-Core job filters it | version 2 ran on the Kintex-7 card; version 3 (time codes) checked in simulation, card run pending |
| `external/imago-unicell` | the core repository as a pinned submodule (branch `S-Core_go`) | |

Files are copied as completed and are never edited in place: a new version is a new file, as in the core repository.
