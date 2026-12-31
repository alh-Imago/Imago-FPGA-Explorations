# The original MAN files, as they were

Brought across from the core project (Imago-Unicell, branch `S-Core_go`, commit `cb66d5f1`, last changed there in `47f8160`, 24 Dec 2026) on 31 Dec 2026. **Nothing in them has been changed**; `python3 man/test_original_v1.py` checks that by fingerprint (`SHA256SUMS`) and runs the generators again.

| here | what |
|---|---|
| `docs/man/README.md` | the explanation of the MAN files: what they hold, how the assembler reads them |
| `docs/man/tang-nano-20k.man.json`, `.cst`, `-getting-started.md` | Tang Nano 20K, MAN 1.2, with the cost of each flex cell |
| `docs/man/kintex7-ypcb00338.man.json`, `.xdc`, `-ddr3/` | the Kintex card, MAN 1.0, with the maker's files for its DDR3 |
| `docs/man/mustang-f100-a10.man.json`, `-v3.pin.txt` | the Arria card, MAN 1.0: PCIe pins, clock, places of the DSP blocks |
| `docs/man/archive/` | the Tang file before 1.2 |
| `tools/man_gen/` | the generators of the Tang (v1, v2) and Kintex files; the Arria file never had one, it was put together by hand |
| `tools/yosys_stat_v1.py`, `docs/measurements/flex_width_sweep_*/costs.json` | what the Tang generators need to run |

The folders are laid out as in the core project, because the generators find their files by that.

- **Do not edit these.** They will be expanded in `man/gen/gen_man_v1.py`, which writes `man/boards/`: that is the next task (list in `man/LEDGER.md`, man-4).
- **The core project keeps its own copy**: its assembler, front end and tests read it there. Should it change there, compare before copying again.
- **One command in the Kintex file is out of date:** `nix develop github:openxc7/toolchain-nix`. It is no longer used on Alan's PC; the Kintex card is built with Vivado, as `man/boards/kintex7-ypcb00338.json` says.
