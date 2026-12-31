# Build rw3: a real GPS receiver

The Tang Nano 20K listens to the text of an ordinary GPS module (NEO-6M, module GY-NEO6MV2), checks every sentence and turns position, time, speed, height and satellites into 32-bit words. The PC only watches. Until the module is there, an ESP32 can play it.

    GPS module -- NMEA text, 9600 baud --> Tang: check, 32-bit words
                                            |
                                            +-- USB --> PC: every byte, word, refusal

No wirefab in it. The positions are in the unit of the [GPS chain](../../../gps-chain/README.md) (1e-5 degree, about 1.1 m north), so that the filter there can take them later.

## Your position stays private

A GPS says where you are, and these results get passed on. So the monitor shows **only the distance from the first fix**. `--show` shows the real position: do not paste that. The result file never has it.

## Wiring

All USB cables out. Tang: chip towards you, HDMI at the bottom, the **right-hand row, counted up from the HDMI end**. Three pins side by side:

| Tang place | pin | GPS module | or, to try it now: ESP32 |
|---|---|---|---|
| **4** | 72 | TX | IO17 |
| **5** | 3.3 V | VCC | **nothing** |
| **6** | GND | GND | GND |

The module's RX stays free: nothing is sent to it. Clip on the antenna, flat side (ceramic) to the sky, outside or at a window. **The first fix can take many minutes.**

**ESP32 (the 38-pin board with ESP-WROOM-32 and CP2102), USB socket at the bottom, right-hand row, counted up from the USB end:** IO16 is the 8th, **IO17 the 9th**, IO21 the 14th. GND: the top right corner. Bottom left is 5 V: keep off it. Check: IO17 stands between 5 (above) and 16 (below).

**Plug in the Tang first, then the ESP32; take out the ESP32 first.** On 31 Dec the Tang's FPGA did not answer the loader ("no device found", the lights of its stored demo running all the same). With both boards unplugged and the Tang plugged in first it worked again. The cause is not proved. A likely one: an ESP32 that is on feeds a Tang that is off through the signal wire, so that the Tang does not start cleanly. It is not the numbers of the ports: the loader does not use them. Which board is on which port: `python3 tools/ports_v1.py` at the root.

## Run

    cd ~/Imago-FPGA-Explorations/bridges/builds/rw3
    sh build/build_rw3_v1.sh
    sh card/run_rw3_v1.sh             # 30 s; a number behind it watches longer:  sh card/run_rw3_v1.sh 600

    python3 card/rw3_monitor_v1.py                  # live view, position hidden
    python3 card/rw3_monitor_v1.py bytes --show     # every sentence, WITH the position

With the ESP32 as GPS: upload `esp32/rw3_fake_gps_v1/rw3_fake_gps_v1.ino` first ("ESP32 Dev Module"), close the Serial Monitor. It starts without a fix, then walks to and fro over the line of zero longitude at Greenwich, and damages one sentence every ten seconds on purpose.

It says one of: **PASS**; **WIRE PASS, NO FIX YET** (the sentences are read right, the GPS does not know where it is yet); **FAIL** with the reasons.

LEDs of the Tang: 0 blinks once a second (loaded), 1 good sentence, 2 refused, 3 **the GPS has a fix**, 4 the wire is low.

## The words

| channel | what | unit |
|---|---|---|
| 0, 1 | latitude, longitude; north and east positive | 1e-5 degree |
| 2 | speed | 0.001 knot |
| 3 | height over sea level | 0.1 m |
| 4 | quality x 100 + satellites used; also without a fix | |
| 5 | time of day, UTC | 0.1 s |
| 6 | date, ddmmyy | |
| 7 | HDOP, how good the satellites stand | 0.01 |

## Limits

- **Longitudes beyond 83.88607 degrees do not fit the word** (24 bits) and are refused, not cut. Fine for Britain, not for Japan or California.
- Read are the sentences GGA and RMC; the others are checked and passed by.
- 9600 baud, fixed in the top.
- Without a fix no position is given at all.

Simulation: `python3 tests/test_core_v1.py [FOLDER]` (the reader alone), `python3 tests/test_rw3_v1.py` (all together, about ten minutes). Status: [`LEDGER.md`](LEDGER.md).
