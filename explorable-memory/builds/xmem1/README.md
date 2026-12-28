# Build xmem1: live rows, row freezing, block store (simulation only)

- `rtl/xmem_live_v1.v`: the design. The exact block layout is at the top of the file.
- `tests/run_sim_v1.sh`: runs all six tests (Icarus Verilog and Python 3, about 90 seconds).
- `tests/check_blocks_v1.py`: decodes the blocks from the layout alone and compares every time, value and link with the events that went in.
- `tests/events_*.txt`: one `time sensor value` per line. `events_sim.txt` comes from the simulator page's sensors.
- `tests/gen_events_v1.js`: how the event files were made (`node gen_events_v1.js ../../../model/explorable_memory_table_v1.html`).

Status: [`LEDGER.md`](LEDGER.md). **Do not build this one for the Tang**: see the ledger, block RAM shape.
