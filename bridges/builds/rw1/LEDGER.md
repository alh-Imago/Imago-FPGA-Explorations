# Log of build rw1

### rw1-1 (31 Dec 2026): built and simulated; not yet run on the boards

ESP32 (sketch) to Tang Nano 20K on a real wire, Modbus RTU at 19200 baud; back as NMEA text on a second wire. Blocks of the picker, unchanged: `wf_modbus_rx_v2`, `wf_nmea_tx_v1`, `board_uart_rx`, `board_uart_tx`. New: the top, and `rw1_monitor_v1.v`, which tells the PC every byte, reading and refusal as text.

- **Built** with the open tools (yosys, nextpnr): 2,457 of 20,736 LUT4 (11 %), highest clock 139 MHz against the 27 used.
- **Simulated together** (`tests/RESULT_sim_2026-12-31.txt`): the sketch as it is, the Tang design as it is and the PC's monitor as it is. 36 s: 358 frames, the 35 damaged ones refused, 323 sentences, none wrong. Also with the ESP32's clock 2 % fast and slow. Three cut wires and six planted faults noticed.
- **Time for the translation: 1.1 to 1.2 microseconds** from the end of a frame to the first byte of its sentence (simulated). There is no wirefab in it. The bytes themselves take far longer on the wire: a frame of 9 bytes 4.7 ms at this speed.
- The sketch was compiled against a stand-in for the Arduino core, not by the Arduino IDE.
- Wiring as in the tests of October, whose pins (Tang 72, 86, ESP32 IO16, IO17) worked on the boards.

Not in it: RS-485 or any other electrical level (this is 3.3 V, short wires), requests of a Modbus master (only the answers of the units), a wirefab.
