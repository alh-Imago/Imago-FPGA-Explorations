# Log of build rw2

### rw2-1 (31 Dec 2026): the Tang as Modbus master on RS-485; built and simulated, not yet run on the boards

Modules: DollaTek SP3485, two, ordered by Alan, expected 6 January. New: `rtl/wf_modbus_ask_v1.v` (request, check sum, switching of the line), `rtl/rw2_monitor_v1.v` (clone of rw1's with one more kind of line), the top, the sketch, the PC's monitor. Unchanged: `wf_modbus_rx_v2`, `board_uart_rx`, `board_uart_tx`. An answer is taken only from the unit that was asked.

- **Built** with the open tools: 2,202 of 20,736 LUT4 (10 %), highest clock 167.8 MHz against the 27 used.
- **Simulated together** (`tests/RESULT_sim_2026-12-31.txt`): sketch, a model of two modules with the pair between them, Tang design and PC monitor. 30 s each: without modules, and with modules whose receivers show rest, the opposite or noise while nobody talks. Each time 299 requests: 240 good, 29 damaged refused, 30 silent, nothing wrong; both ends never drove the line at once. With noise 2,530 stray bytes came in and did no harm. ESP32's clock 2 % fast and slow, with noise: right.
- **From the end of a request to its good answer: 8.6 to 10.6 ms** (simulated): 2 ms pause, 3 ms rest on the line, about 4 ms for the bytes, up to 1 ms in the ESP32.
- **Noticed:** eight wiring mistakes and ten planted faults, among them leaving out the 3 ms rest at either end on a noisy line. That rest is needed: without it at the Tang 83 of 99 requests went without an answer.

The modules are a model from what is known of the SP3485 (receiver let go while it talks, undefined level on an idle pair with an end resistor); the real ones have not been measured. The sketch was compiled against a stand-in, not by the Arduino IDE. That the Tang's 3.3 V pin can feed a module was not checked against its datasheet; the need is estimated at some tens of mA while it talks.

### rw2-2 (31 Dec 2026): on the boards without the modules, PASS

`card/RESULT_no_modules_2026-12-31.txt`: Tang Nano 20K and ESP32 on the three wires of rw1, 30 s. 300 requests: 240 good answers, the 30 damaged ones refused, 30 silences, nothing wrong, no stray byte. The ESP32 counted 290 requests with the same shares; its count runs from its first to its last line of the test. From the end of a request to its good answer 7.7 to 9.8 ms (simulated: 8.6 to 10.6).

This proves the asking, the answering, the refusing and the going on after a silence. **It does not prove RS-485:** the last line of the monitor says "RS-485 LINE" in any case, but there was no pair, no switching between talking and listening that mattered, and no undefined idle level. That waits for the modules.
