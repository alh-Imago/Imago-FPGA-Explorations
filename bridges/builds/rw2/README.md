# Build rw2: the Tang asks, over RS-485

The Tang Nano 20K is the Modbus master on a two-wire RS-485 line. It asks four units in turn, ten requests a second, checks each answer and turns it into the 32-bit word. An ESP32 plays the four units and speaks only when asked. The PC only watches.

    Tang -- module == A, B, G == module -- ESP32
      |
      +-- USB --> PC: every byte, reading, refusal, silence

In [`rw1`](../rw1/README.md) the ESP32 talked all the time on a wire of its own. Here both use the same pair, so each must let go of it in time. No wirefab in it.

**Of every ten requests, on purpose: one gets no answer, one a damaged one.** The Tang must refuse the damaged one, and go on after the silence.

## Try it first without the modules

Fits the wires of rw1 exactly: ESP32 IO17 to Tang 72, IO16 to Tang 86, GND to GND. Nothing to change on the bench. It proves the asking and answering; the pair is proved only with the modules. **PASS, 31 Dec.**

## With the modules

Two SP3485 modules (3.3 V). **Not tried yet.** All USB cables out while wiring. Tang: chip towards you, HDMI at the bottom, the **right-hand row, counted up from the HDMI end**:

| module at the Tang | Tang place | pin |
|---|---|---|
| RTS | 2 | 53 |
| TX-O | 4 | 72 |
| 3-5V | 5 | 3.3 V |
| GND | 6 | GND |
| RX-I | 8 | 86 |

| module at the ESP32 | ESP32 |
|---|---|
| RTS | IO21 |
| TX-O | IO16 (RX2) |
| 3-5V | **3V3**, not 5V |
| GND | GND |
| RX-I | IO17 (TX2) |

Between the modules: A to A, B to B, G to G. The names on the module are its own: TX-O goes **out** of it, to the pin that listens. Load both boards before joining A and B: before that, their RTS pins are not under control.

**ESP32 (the 38-pin board with ESP-WROOM-32 and CP2102), USB socket at the bottom, right-hand row, counted up from the USB end:** IO16 is the 8th, **IO17 the 9th**, IO21 the 14th. GND: the top right corner. Bottom left is 5 V: keep off it. Check: IO17 stands between 5 (above) and 16 (below).

**Plug in the Tang first, then the ESP32; take out the ESP32 first.** On 31 Dec the Tang's FPGA did not answer the loader ("no device found", the lights of its stored demo running all the same). With both boards unplugged and the Tang plugged in first it worked again. The cause is not proved. A likely one: an ESP32 that is on feeds a Tang that is off through the signal wire, so that the Tang does not start cleanly. It is not the numbers of the ports: the loader does not use them. Which board is on which port: `python3 tools/ports_v1.py` at the root.

## Run

    # ESP32: Arduino IDE, esp32/rw2_modbus_units_v1/rw2_modbus_units_v1.ino, "ESP32 Dev Module", upload, close the Serial Monitor
    cd ~/Imago-FPGA-Explorations/bridges/builds/rw2
    sh build/build_rw2_v1.sh
    sh card/run_rw2_v1.sh

    python3 card/rw2_monitor_v1.py          # live view
    python3 card/rw2_monitor_v1.py bytes    # every byte

LEDs of the Tang: 0 blinks once a second (loaded), 1 good answer, 2 refused, 3 no answer, 4 the Tang is talking.

"Stray bytes" are what the receivers show while nobody drives the line. They do no harm and are no fault.

## No answer

The monitor says which half to look at, from what the ESP32 heard:

- **The ESP32 does not hear the Tang:** Tang 86 to RX-I, Tang 53 to RTS, the pair, the ESP32's TX-O to IO16. Then change A and B over at one end only.
- **It hears, but nothing comes back:** IO17 to RX-I, IO21 to RTS, the Tang's TX-O to 72.
- **It says nothing at all:** the sketch is not running, or the Serial Monitor holds the port.

## Limits

- **Noise on the idle line.** With nobody talking an RS-485 pair has no defined level. Both ends here hold it still for 3 ms before they speak, so that the other can throw away what it heard. A bought unit need not do that; then the line needs bias resistors, which the modules may not have.
- Units, registers and formats are fixed in the top (`build/rw2_top_v1.v`), for the four units of the sketch.
- 19200 baud. No second attempt after a silence: the unit gets its next turn.

Simulation: `python3 tests/test_rw2_v1.py` (about eight minutes on two cores). Status: [`LEDGER.md`](LEDGER.md).
