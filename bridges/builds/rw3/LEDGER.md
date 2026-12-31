# Log of build rw3

### rw3-1 (31 Dec 2026): the Tang reads a GPS receiver; built and simulated, not yet run on the boards

The monitor tells the Tang (USB 0403:6010) from the programming cable of the Kintex card (0403:6014, same maker) and names the ports with `ports`.

Module: GY-NEO6MV2 with a NEO-6M, ordered by Alan, expected 6 January. New: `rtl/wf_gps_rx_v1.v` (reader), the top, the sketch that plays a GPS, the PC's monitor, `card/gps_nmea_v1.py` (what the reader must say, worked out on its own). Unchanged: `rw1_monitor_v1`, `board_uart_rx`, `board_uart_tx`.

- **Built** with the open tools: 3,328 of 20,736 LUT4 (16 %), highest clock 126 MHz against the 27 used.
- **The reader alone** (`tests/RESULT_core_2026-12-31.txt`): 24,000 made-up sentences, 22 edge cases, 9,590 with one bit turned over (all refused), and 57,793 recorded on a bicycle in 2021 (github ChrisvdHoorn/NMEA_message_GPS_data, MIT; not copied here). Each time the same words as the check on its own.
- **All together** (`tests/RESULT_sim_2026-12-31.txt`): 42 s with the sketch, across zero longitude: 332 good, the 4 damaged refused, 33 fixes, nothing wrong. Sender's clock 2 % fast and slow: right. With disturbances on the wire 50 sentences were refused and no wrong reading came.
- **From the last byte of a sentence to its first word: 0.1 to 1.9 microseconds** (simulated).
- **Noticed:** wire off, off for 2.3 s, upside down, two wrong speeds, six planted faults, and in the reader's own test a seventh.

**The first run missed three:** a wire off for two seconds, the sketch forgetting to damage sentences, and missing decimals not made up for. The monitor now counts silent seconds and insists on refusals from the sketch; the third belongs to the reader's own test, as the sketch never sends short numbers.

**The position is hidden** in everything the monitor writes unless `--show` is given, as results of this work are passed on and kept in a public place.

Not known until the module is here: whether it sends just what its papers say, and how long the first fix takes. The sketch was compiled against a stand-in, not by the Arduino IDE.

### rw3-2 (31 Dec 2026): on the boards with the ESP32 as GPS, PASS

`card/RESULT_esp32_as_gps_2026-12-31.txt`, 30 s on two wires: 240 sentences, 237 good, the 3 damaged ones refused, 222 words, all as the text on the wire says. 27 fixes across zero longitude. 0.11 to 1.89 microseconds from the last byte of a sentence to its first word, as simulated. The ESP32's count (232) runs from its first to its last line of the test.

Before that the Tang could not be loaded ("no device found"); see the README, "Plug in the Tang first".

**Not proved by this:** the real module. The sentences came from our own sketch.
