# Ledger: build xmem5 (the memory behind the wirefab's sinks)

### xmem5-1 (28 Dec): sink adapter and 24-bit memory, simulated

Alan (28 Dec): the wirefab and S-Core are 1-bit serial, so there has to be a buffer before the memory's 32-bit cells, perhaps a double one; the sink can set the ID in the memory. Values: keep the 24 bits of the existing words, so that it matches the other designs.

Made:
- `rtl/xmem_sink_v1.v`: 16 sinks, each with a double buffer. Bits come in as from any port-form sink (lowest first, valid, tail, ready). `in_ready` goes low only when one word waits and the next is complete too; the path then waits and nothing is lost. Words cut short by an early tail are dropped and counted.
- The row is the low four bits of the ID the sink holds (`kid`, the same 9 bits as `cfg_kid` of `wf_mut2`: 0x10 + channel, or + 16 for a second sink of a group). So it follows the sink table: if the host gives a dead sink's ID to another sink, the readings still go to the same row. A sink without an ID uses the channel in the word.
- `rtl/xmem_live_v4.v`: 16 rows, cell = 8-bit gap + 24-bit value = one 32-bit RAM word. A block is 13 rows (104 readings, 118 words), so that a block and a 5-word label fit one SD sector.

S-Core answers come back over the wirefab as 32-bit words (adapter `wf_sc_adapter`), so they would use the same way in. Not tried here.

Checks here (`tests/RESULT_sim_2026-12-28.txt`), with 16 real `wf_sinkp_v5`: the 691 words of the sensorpack workshop with the ID from the sink, with the ID from the word, and with pauses in the stream; 6,549 random words over 16 sinks at once, with 82 cut short; the same with ticks that do not wait for the words. Every value, order, time and link right. The ready line was used (sinks held up for 632 clocks in the busy run). Three broken copies caught.

Cost: 36.3 bits a reading, against 60 for a plain list of the same data (32-bit time, 4-bit channel, 24-bit value). Size with a small test wrapper: Tang 5,011 LUT4 (24 %), 4 block RAMs for 17 blocks, 145 MHz (placed and routed). Kintex-7: about 2,200 LUTs, 1,500 flip-flops and 4 half block RAMs (yosys synthesis only, not Vivado), under 1 % of the card. About half is the 16 double buffers.

Limits: simulation only. The sinks are real but the grid around them is not there. The protocol code of the word (bits 27:25) is not stored; it is fixed for each ID in the host's table. The time is that of the arrival at the memory, not of the sensor. No link to the PC and no SD layer for this block size yet.

Next, proposed: put it behind the sinks of the wfsens4 chip on the Kintex, with the blocks read over JTAG.
