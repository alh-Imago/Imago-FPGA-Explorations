# Log of build rw4

### rw4-1 (31 Dec 2026): Modbus and GPS at once on the Tang; built and simulated, not yet run on the boards

New: `rtl/wf_two_in_v1.v` (joins two sources of words), `rtl/rw4_monitor_v1.v`, the top, the sketch (the two players of rw2 and rw3 in one), the monitor (which uses those of rw2 and rw3 as judges, copies in `card/`). Unchanged: `wf_modbus_ask_v1`, `wf_modbus_rx_v2`, `wf_gps_rx_v1`, the two serial blocks.

- **Built** with the open tools: 4,292 of 20,736 LUT4 (20 %), highest clock 153 MHz against the 27 used.
- **Together** (`tests/RESULT_sim_2026-12-31.txt`), 28 s: Modbus 279 asked, 223 good, 27 refused, 29 silent; GPS 222 good sentences, 2 refused, 21 fixes; nothing wrong. ESP32's clock 2 % fast and slow: right.
- **Trouble on one line does not touch the other:** either wire off, or disturbances on either: the other goes on without a fault, and no wrong reading comes from the disturbed one. A Modbus wire off for 3 s: it goes on by itself.
- **The joining alone** (`tests/RESULT_join_2026-12-31.txt`): 1.2 million words at random, both at once 248,000 times, none lost or out of order; in a flood on purpose every loss is counted.
- **Noticed:** wires changed over, four planted faults with all together, four in the joining alone.

**The test with all together missed one fault at first:** a reading lost when both come at the same moment. That is too rare on these lines for a run of 14 s; hence the test of the joining alone, which notices it.

**What the simulation does not show:** the sketch gives the ESP32 room for a second of GPS sentences (`setTxBufferSize`), so that writing them does not hold up the Modbus answers. A planted fault shows that this matters; that the call works on the real chip is for the board to show.

### rw4-2 (31 Dec 2026): on the boards, the ESP32 playing both, PASS

`card/RESULT_card_2026-12-31.txt`, 30 s, four wires: Modbus 301 asked, 241 good, 30 damaged refused, 30 silent; GPS 237 good sentences, the 3 damaged refused, 27 fixes; 463 readings in one stream, nothing wrong. The ESP32 kept up with its Modbus answers while it wrote the GPS text, which the simulation could not show.

The first run (12:26) had no GPS wire yet: FAIL, nothing came in on it, and Modbus ran without a fault beside it (240 good of 300 asked). So a missing line not touching the other has been seen on the boards too, in one direction.

Not proved: the real modules.
