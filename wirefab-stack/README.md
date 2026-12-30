# Joined wirefabs

Several wirefabs on one chip, one behind the other, for more outs (Alan, 29 Dec 2026). The first has the entrance. Some of its outs are direct, others lead into further wirefabs, which can have another size. Plan and the case for it: core repository, `s-core/wirefab/WIREFAB_STACK_SCOPE_v1.md`.

| build | what | log |
|---|---|---|
| [`wfstk1`](builds/wfstk1/README.md) | the joint, the live way in, names of 8 bits | [log](builds/wfstk1/LEDGER.md): on the card, PASS |
| [`wfstk2`](builds/wfstk2/README.md) | protocol lines on both sides | [log](builds/wfstk2/LEDGER.md): on the card, PASS |
| [`wfstk3`](builds/wfstk3/README.md) | S-Core and explorable memory on them | [log](builds/wfstk3/LEDGER.md): on the card, PASS |
| [`wfstk4`](builds/wfstk4/README.md) | a splitter at the entrance: one reading to several places | [log](builds/wfstk4/LEDGER.md): simulated, card pending |
