# Ledger: build wfsens5 (UART side, Modbus RTU parser)

### wfsens5-1 (24 Dec): step 1 written and simulated: Modbus RTU parser and a card test with no wiring (not built in Vivado, not on the card)

Alan (24 Dec 12:46): start the UART side with Modbus, which has wider use than NMEA.

What was made: the parser `rtl/wf_modbus_rx_v1.v`, the port with its event queue `rtl/wf_modbus_port_v1.v`, a small test chip `build/wfk7_t4_top_v1.v` (JTAG user register 4 = the "Modbus wire", results back as events on the same link) with its Vivado script (same safety rule: the .bit is written only if WNS >= 0, WHS >= 0 and no unrouted nets), the host test `card/wfmb_card_v1.py`, and a Python model.

Behaviour chosen: frames are taken by length (address, function 3 or 4, byte count 2 or 4, data, CRC low byte first), so good frames may follow each other with no gap. After a bad frame the parser throws bytes away until the line has been quiet (GAP clocks, the RTU frame boundary), then looks for an address byte. A line that goes quiet in the middle of a frame is reported as truncated. The address must be 1 to 16 (id = address - 1, the 16 id slots); other function codes (including exception replies, function + 0x80) count as format errors. Counts are sign extended and saturated to 24 bit as sensorpack does (counted).

Checks run here (iverilog):
- Parser alone, `tests/test_modbus_rx_v1.py`: 16,190 byte and gap events from random good frames, bad CRC, bad function, bad byte count, bad address, truncated frames, noise, with and without gaps: 1,389 events, 0 differences from the Python model (632 good words, 196 CRC, 197 format, 209 address, 155 truncated), counters equal. Broken copy (CRC bytes swapped): 1,262 differences.
- Port with event queue, `tests/test_modbus_port_v1.py` (link busy 3 clocks after every byte): same stimulus, 0 differences, 0 events lost. Broken copy (event tag changed): 3,865 differences.
- Model against sensorpack's own encoder and `word()`: 2,000 frames, 0 differences.
- Card script `--selftest` against a model of the card: PASS (checks the script, not the card).

A fault the tests found and I fixed before this entry: the first queue pushed an event one byte per clock and lost 55 events when two arrived within a few clocks (a good frame followed at once by a junk byte). The queue now holds whole events; with it 0 are lost in the same test.

Limits, plainly: the test chip is not built; JTAG user register 4 has not been used on this card before (registers 1, 2 and 3 are proven); a frame written to the link must fit in one scan (the host script keeps writes to 27 bytes, the link takes 32 per scan) or the quiet between scans would cut it; GAP is 5,000 clocks (100 us) in the test chip; there is no pin, no baud rate and no real bus timing here, so this is the parser only. The counters (n_sat, n_gap and so on) are not read back by the card test; the events carry the result of every frame.

Next: Alan builds `wfk7_t4_top_v1` and runs `wfmb_card_v1.py`; then the real UART receiver on a pin with this parser behind it, then the parser's words into the id front end.

### wfsens5-2 (24 Dec): step 1 on the card: PASS

Alan built `wfk7_t4_top_v1` (name wfsens5t4) and ran `card/wfmb_card_v1.py` (pasted 13:06; saved as `tests/RESULT_card_2026-12-24.txt`).

Vivado: 987 LUT as logic (0.33 %), 1,400 registers (0.23 %), WNS +12.494 ns, WHS +0.059 ns, 4,289 endpoints, none failing; the script wrote the .bit because timing was met, and it was loaded to SRAM only.

Card: all six checks pass, 0 wrong: 16 good frames (one per id), 8 bad and edge frames (CRC, function, byte count, address 0 and 17, truncated, function 4 with 2 bytes, saturating value), 3 frames in one write, a bad frame followed by a good one (the good one is dropped by the hunt, as designed), 100 sensorpack workshop Modbus words (each equal to sensorpack's own word), nothing left over in the outbox. So JTAG user register 4 works on this card (registers 1 to 3 were already proven), and the parser behaves on hardware as in simulation.

Scope, plainly: the bytes came from the host through the JTAG link with a long quiet after every write, so this proves the parser and the event path, not UART timing. Not shown: the gap timer on its own at real bus speeds (the host's quiet is far longer than 100 us), behaviour with the parser output feeding the grid, counters (not read back).

Next, agreed with Alan: the Kintex card has no free header pins (JTAG and PCIe only), so no UART pin there. Plan: (a) real UART receiver (baud timing, framing, mid-bit sampling) simulated, behind this parser; (b) host bridge: bytes from a real serial source (an ESP32 acting as a fake Modbus sensor, or a USB-RS485 adapter) into user register 4; (c) the same receiver on a Tang Nano 20K pin if a hardware proof of the receiver is wanted.

### wfsens5-3 (24 Dec): step 2a written and simulated: a real serial line (ESP32 as a fake Modbus sensor) into the parser on the card (not yet run on the hardware)

Alan: the Kintex card has no free header pin (JTAG and PCIe only), so a UART pin cannot go on it; the ESP32 kit he already has (ESP32-WROOM-32E, ESP32-D0WD-V3 inside, CP2102 USB-serial, Arduino IDE, "ESP32 Dev Module", from the Hex-N work) stands in for a USB-serial adapter.

Made: `esp32/modbus_fake_sensor_v1/modbus_fake_sensor_v1.ino` (sends one Modbus RTU response every 100 ms at 115200 baud, ids 0..3 in turn, ids 0 to 2 function 3 with int32, id 3 function 4 with int16, value a saw-tooth in -2000..2000, every 10th frame with a deliberately damaged CRC; prints nothing else); `card/wfmb_bridge_v1.py` (reads the PC serial port with termios, ends a frame at a 5 ms pause, writes it into the card's JTAG user register 4, reads the events, compares each with the Python model run on the same bytes; `--selftest` uses a pseudo serial port fed by a Python copy of the sketch, and the card model); `esp32/stub_arduino_test_v1.sh` (compiles the sketch on the PC with a stand-in Arduino.h and compares its output with the Python frame rule).

Checks run here: the compiled sketch gives the same 40 frames as the Python frame rule, 0 differences (`tests/RESULT_esp32_sketch_stub_2026-12-24.txt`); bridge selftest 8 s: 125 frames, 113 good words, 12 reported as CRC errors (exactly the damaged ones), 0 frames where card model and parser model differ, PASS six runs in a row (`tests/RESULT_bridge_selftest_2026-12-24.txt`). A fault in my selftest, not in the bridge: the first frame was written before the pseudo port was switched to raw mode and was lost (1 frame short, 4 failures in 7 runs); the port is now opened first.

Limits, plainly: the sketch has been compiled only against a stand-in header, not by the Arduino toolchain, and has not run on the ESP32; the bridge has not run against a real serial port or the card; frame boundaries come from a 5 ms pause on a USB serial port (far coarser than Modbus's 3.5 characters), and the card sees each frame followed by a long quiet; the ESP32's boot messages after a reset come in as bytes and will show as bad frames; frames from the host are cut at 27 bytes if longer.

Next: Alan loads the sketch with the Arduino IDE (ESP32 Dev Module), closes the Serial Monitor, loads the wfsens5t4 bitstream and runs the bridge; then the simulated UART receiver.
