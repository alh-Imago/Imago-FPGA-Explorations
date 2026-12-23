# Build wfsens4: a host-loaded id table (step 1: the link and the table)

Scope: [`../wfsens3/SCOPE_IDTABLE_v1.md`](../wfsens3/SCOPE_IDTABLE_v1.md). This step answers two questions before the front end and adapter are changed: does the card's JTAG user register 3 carry a byte link, and does a small table behind it keep what the host writes.

- `rtl/wf_idtable_v1.v`: 64 words of 32 bits (16 id entries, 16 x 3 job addresses). After reset every id entry is "drop".
- `rtl/wf_idtable_link_v1.v`: the byte protocol (`W` index + 4 bytes writes, `R` index reads back, bad bytes counted).
- `build/wfk7_t3_top_v1.v`: the smallest chip that shows it (register 3, the link, the table; nothing else).
- `card/wft3_test_v1.py`: the host test (selftest against a model with `--selftest`).

Status and results: [`LEDGER.md`](LEDGER.md).
