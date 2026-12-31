# Log of build rw1

### rw1-1 (31 Dec 2026): built and simulated; not yet run on the boards

ESP32 (sketch) to Tang Nano 20K on a real wire, Modbus RTU at 19200 baud; back as NMEA text on a second wire. Blocks of the picker, unchanged: `wf_modbus_rx_v2`, `wf_nmea_tx_v1`, `board_uart_rx`, `board_uart_tx`. New: the top, and `rw1_monitor_v1.v`, which tells the PC every byte, reading and refusal as text.

- **Built** with the open tools (yosys, nextpnr): 2,457 of 20,736 LUT4 (11 %), highest clock 139 MHz against the 27 used.
- **Simulated together** (`tests/RESULT_sim_2026-12-31.txt`): the sketch as it is, the Tang design as it is and the PC's monitor as it is. 36 s: 358 frames, the 35 damaged ones refused, 323 sentences, none wrong. Also with the ESP32's clock 2 % fast and slow. Three cut wires and six planted faults noticed.
- **Time for the translation: 1.1 to 1.2 microseconds** from the end of a frame to the first byte of its sentence (simulated). There is no wirefab in it. The bytes themselves take far longer on the wire: a frame of 9 bytes 4.7 ms at this speed.
- The sketch was compiled against a stand-in for the Arduino core, not by the Arduino IDE.
- Wiring as in the tests of October, whose pins (Tang 72, 86, ESP32 IO16, IO17) worked on the boards.

Not in it: RS-485 or any other electrical level (this is 3.3 V, short wires), requests of a Modbus master (only the answers of the units), a wirefab.

### rw1-2 (31 Dec 2026): works on the boards; the wire was pulled and put back while it ran

ESP32 and Tang Nano 20K, both on USB, three jumper wires, Alan's bench. `card/RESULT_wire_pulled_2026-12-31.txt`, 28 s of the live view:

- **222 frames came in: 200 good, 22 refused**, all 22 for the check sum (every tenth frame is damaged on purpose). **200 sentences went out, each as the bytes that came in say.** The ESP32 counted none wrong.
- **Time for the translation, measured by the Tang: 1.11 to 1.22 microseconds**, the same as in the simulation (rw1-1).
- **Wire from the ESP32 pulled for about 6 s:** 53 readings missing, which is what the ESP32 sends in that time. No false reading, the monitor said that nothing came, and the readings went on by themselves when the wire was back; missing stood still at 4,597 from then on.
- The file ends with FAIL, as it should with a wire pulled: 5 seconds without anything on the wire and 53 missing are its only two reasons.
- The sketch was loaded with the Arduino IDE and runs.

**Before that, three things in the way.** First run (09:29): the ESP32 said nothing on its USB port; at the next look it was sending. Second run (09:35): it sent, but the Tang got no byte. With IO16 joined to IO17 on the ESP32 its count moved, so its pins were right and the Tang's end was not. The Tang has no pin numbers printed; the README gave numbers only. With the places counted from the HDMI end it worked. That table is now in the README.

Open: the undisturbed test of 30 s (`card/run_rw1_v1.sh`), whose result would be the PASS. A long run, long wires and RS-485 have not been tried.

### rw1-3 (31 Dec 2026): the undisturbed test, PASS

`card/RESULT_card_2026-12-31.txt`, 30 s, wires left alone; closes the open point of rw1-2. 301 frames: 271 good, the 30 damaged ones refused. 270 sentences, all right (the last good frame's was still on its way when the test ended). The ESP32 counted 261 sent and 261 back right, 0 wrong, 0 missing; its count runs from its first to its last line of the test, so it is a little shorter. Translation 1.11 to 1.19 microseconds.

Still not tried: a long run, long wires, RS-485.
