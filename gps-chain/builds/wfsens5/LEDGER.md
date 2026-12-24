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
