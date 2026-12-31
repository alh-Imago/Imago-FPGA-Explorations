# Build rw4: two lines at once

The Tang Nano 20K asks four Modbus units on one line and listens to a GPS receiver on another, both at the same time. Every good reading of either becomes a 32-bit word in **one** stream. The PC only watches.

    Modbus units -- line 1, 19200 baud --> ask, check --+
                                                        +--> one stream of readings --> PC over USB
    GPS receiver -- line 2,  9600 baud --> check -------+

The two halves are those of [`rw2`](../rw2/README.md) and [`rw3`](../rw3/README.md); new is what joins them. **No wirefab in it**: the smallest useful grid would not fit beside this on the Tang. The stream is taken at the pace joined wirefabs would take it.

## Wiring with the ESP32 playing both

One wire more than rw1. All USB cables out while wiring; then **Tang in first, ESP32 second**.

| | Tang: right-hand row, up from the HDMI end | ESP32: right-hand row, up from the USB end |
|---|---|---|
| **GPS text (new)** | **3rd** (71) | **IO4: 7th** |
| Modbus answers | 4th (72) | IO17: 9th |
| | 5th is 3.3 V: **nothing** | |
| ground | 6th | GND: top right corner |
| Modbus requests | 8th (86) | IO16: 8th |

## With the real modules (not tried yet)

GPS module: TX to the Tang's **3rd** pin (not the 4th as in rw3), VCC to 3.3 V, GND to GND, RX free. RS-485 module at the Tang: as in rw2 (RTS to the 2nd pin). Both need 3.3 V and ground: join them on a breadboard, or take the second pair at the foot of the Tang's **left-hand** row (up from the HDMI end: 1st GND, 2nd 3.3 V).

One can be real and the other played: put the GPS module on the 3rd pin and leave the ESP32's IO4 free.

## Run

    # ESP32: esp32/rw4_units_and_gps_v1/rw4_units_and_gps_v1.ino, "ESP32 Dev Module", upload, close the Serial Monitor
    cd ~/Imago-FPGA-Explorations/bridges/builds/rw4
    sh build/build_rw4_v1.sh
    sh card/run_rw4_v1.sh

    python3 card/rw4_monitor_v1.py          # live: one line a second with all readings

The real position is hidden unless `--show` is given; do not pass on what `--show` prints. If only one of the two is wired up: `--only modbus` or `--only gps`.

LEDs of the Tang: 0 blinks once a second (loaded), 1 good Modbus answer, 2 good GPS sentence, 3 the GPS has a fix, 4 something refused or no answer.

## The stream

`{channel[31:28], kind[27:25], 0, value[23:0]}`. Kind 2: Modbus, channel = unit - 1. Kind 3: GPS, channels as in rw3. Both keep their own order. When both have a reading at once, Modbus goes first and the GPS waits; nothing of the GPS is lost here. 16 readings can wait. A Modbus reading that found no room would be counted; with these lines that does not happen.

Simulation: `python3 tests/test_join_v1.py` (the joining alone), `python3 tests/test_rw4_v1.py` (all together, about ten minutes). Status: [`LEDGER.md`](LEDGER.md).
