# Ledger: the explorable memory model (simulator page)

### model-1 (28 Dec): simulator page v1

`explorable_memory_table_v1.html`, one self-contained page, open it in a browser. Eight made-up sensors. It was built up in steps on 28 Dec from Alan's ideas:

1. An 8 x 8 table (sensor by order of arrival) with a separate time log: one base time, then each time as the difference from the record before it. Search by value or by time, then step to the neighbours.
2. Depth: rows frozen into four blocks, which also act as the buffer for a slow disk.
3. Reading back: permanent block numbers, a small index in memory (72 bits a block) and a read window, so old blocks come back from the disk without using the save buffer.

Checks: stored times, values and links against the events that went in at several disk speeds; 160 random time searches, and steps in every direction from each, all at the right reading.

Findings: reading back and saving share one disk, so constant reading at 40 s a block lost 95 readings in 4,000 s of simulated time, and none at 30 s or less.

Limit: the page uses the earlier block format (rows frozen by start time, some of them part full, about 23 bits a reading). The Verilog in `builds/` uses the later one (full rows only, timed by their finish, 20.5 bits). The page has not been changed to match.
