# Build xmem5: the explorable memory behind the wirefab (simulation)

The memory made to fit the words the wirefab, the S-Core jobs and sensorpack already use: 16 channels, 24-bit values, fed by the wirefab's 1-bit sinks.

- `rtl/xmem_sink_v1.v`: a double buffer per sink (a shift register filling, a word waiting), and the choice of the row by the ID the sink holds.
- `rtl/xmem_live_v4.v`: the memory with 32-bit cells (8-bit time gap, 24-bit value). The block layout is at the top of the file. `rtl/xmem_store_v2.v`: a copy from xmem4.
- `tests/run_sim_v2.sh`: all six runs, about 5 minutes (Icarus Verilog, Python 3). 16 copies of the real sink `wf_sinkp_v5.v` (core repository, unchanged), their routes set up by a scout wave.
- `tests/events_workshop.txt`: the words of the sensorpack scenario `workshop_v1`; `tests/events_busy.txt`: all 16 sinks at once. Made by `tests/gen_events_v2.py`.

Status: [`LEDGER.md`](LEDGER.md).
