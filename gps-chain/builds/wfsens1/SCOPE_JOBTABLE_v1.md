# Scope: an id table (protocol, job, sink group) and more than one S-Core job

Scope only (23 Dec 2026): nothing built, nothing simulated. Alan's ideas (23 Dec 07:33): (1) an id tied to a protocol, the protocols loaded into a table by id; (3) more S-Core compute, split into lots (4 lots, 2 lots, or one complete block). Group sinks (2) are in SCOPE_ROUTEMEM_v1.md.

## What exists (read from the files)
- The S-Core is `ht2s8u32n2i1024`: 2 blocks x 8 slices, 2 fusion units per block, so 4 fused jobs at once; fusion never crosses blocks; each block has its own code store, data RAM and dispatcher. Two blocks in parallel ran on the card (500 of 500, ledger #1716, #1718). Cross-block fusion is not designed.
- A **batch script** (batch.py) is a list of steps: LOAD_CODE, LOAD_DATA, SUBMIT (one job), WAIT (until every job submitted since the last WAIT is finished), SAVE, JUMP, END. So ONE batch can submit several jobs and wait for all: they run at the same time on the free groups.
- The **adapter** (wf_sc_adapter_v3.v) has the addresses as constants: IN_BASE (where input words go), LEN_A (header: how many words start a batch), OUT_BASE, SCRIPT_A. One word in, start the batch, one answer out. So today there is exactly one job type and one batch shape, and the grid loop waits for each answer (47,000 clocks through the S-Core) before the next word: most slices idle. The limit is the feed, not the compute.

## Stage 1: a job per id, one at a time (adapter change only)
- **Id table in the front end** (16 entries, written by the host through a config word: bit 24 of the word, which the sensorpack format keeps 0, can mark a config word, so no id is lost): entry = {job number, protocol code, member bits}. The protocol code is informational on route 1 (the host already decoded) and becomes the parser select on route 2.
- **Adapter v4**: the constants become a small table indexed by job number: (IN_BASE, LEN_A, SCRIPT_A, OUT_BASE) per job. The job number comes in the word (the id, bits 31:28, is already there). Different ids can then run different S-Core jobs (e.g. an alpha filter for motor speed, a low-pass for temperature, the GPS filter) one after another. No concurrency yet.
- The host image holds all job programs and windows (fused_image gets several jobs: `J.build_link` takes a list of jobs, to be confirmed for separate windows and classes in one image).
- Checks first: code store 1024 words (do the programs fit together?), the shared RAM per block (256 words), far RAM layout. Test in the whole-chip simulation with two job types before any Vivado build.

## Stage 2: several jobs at once (needs the loop to overlap)
- The loop must send K words (for K different jobs) before it collects K answers (grid generator change; the "loop overlap" already named in the second S-Core input scope). The adapter collects K input words, starts ONE batch whose script SUBMITs K jobs then WAITs, and returns K answers in order (OUTMAX 32 words is enough for small K).
- This is where "4 lots of 8x2 or 2 lots or one complete block" is used: with K = 4 the four jobs take four groups; wider jobs (lw up to 3) take a whole block.
- A GPS-style filter keeps state and needs its fixes in order, so one stream stays on one job; concurrency comes from different ids.

## Stage 3: more S-Core
Only after stage 2 shows the 2 x 8 pack is full. Adding blocks is a build setting (one chain, one adapter): measured sizes of the 2-block builds are 24,704 (one unit per block) and 28,514 LUTs (two units); two more blocks would add roughly the same again (scaled from those, not measured for 4 blocks). The whole fused build is 48,586 LUTs (16.27 %); four blocks would be well under the 80 % limit. A second pack with its own input is the scope in wfgrp7/SCOPE_S2_v1.md and is not needed before stage 2.

## Route 2 (UART): the protocol part
The id sits in a different place per protocol: CAN identifier (11 bits), Modbus slave address (first byte), NMEA sentence name. One wire carrying all three would be ambiguous (a CAN frame and a Modbus frame cannot be told apart reliably from the first byte), so the first UART version takes ONE protocol per port: the port picks the parser, the id from the frame picks the table entry. Parsers needed: a small state machine each (byte count, check value, id field). The S-Core could also check frames as a job (CRC), which is a later option.

## Order I would take
1. wfsens1 on the card (id routing). 2. Route memory 5 bits (SCOPE_ROUTEMEM_v1.md). 3. Stage 1. 4. Loop overlap and stage 2. 5. UART with one protocol. 6. More blocks if needed.

## Unknowns (to measure, not to guess)
Code and data sizes of the job programs against 1024 code words and 256 shared words; the cost of adapter v4 and the table in LUTs; whether the loop overlap is a small or a large generator change; the clocks per job for non-GPS jobs.
