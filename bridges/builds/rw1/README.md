# Build rw1: the first real wires

An ESP32 plays four Modbus sensors on a real wire. The Tang Nano 20K checks each frame, turns it into the 32-bit word and sends the reading back as text on a second real wire. The ESP32 checks what comes back, and a program on the PC watches both wires.

    ESP32 -- Modbus RTU --> Tang: check, 32-bit word, text --> $PSNS,<channel>,<value>*HH --> ESP32
                              |
                              +-- USB --> PC: every byte, reading, refusal

No wirefab, S-Core or memory in it: only a line in, a translation and a line out. It is step 1 of the [small box](../../docs/SMALL_BOX_v1.md).

## Wiring, three wires

| ESP32 | | Tang Nano 20K |
|---|---|---|
| IO17 | sends to | pin 72 |
| IO16 | listens to | pin 86 |
| GND | joined to | GND |

The same three as in the tests of October (`fpga/board_tests_c1` in the core repository); the fourth wire of those, Tang 53 to IO21, is not needed and does no harm. Both boards work at 3.3 V. Each gets its power from its own USB cable: **do not join the 5V or 3V3 pins.** Wire with both USB cables out.

**The Tang has no numbers printed.** Hold it with the chip towards you, USB-C at the top, HDMI at the bottom. All three wires go to the **right-hand row**; count **up from the HDMI end** ([Sipeed's picture](https://wiki.sipeed.com/hardware/zh/tang/tang-nano-20k/assets/nano_20k/tang_nano_20k_pinlabel.png)):

| place | pin | wire |
|---|---|---|
| 1, 2, 3 | 52, 53, 71 | |
| **4** | **72** | **ESP32 IO17** |
| 5 | 3.3 V | nothing; keep wires off it |
| **6** | **GND** | **ESP32 GND** |
| 7 | 79 | |
| **8** | **86** | **ESP32 IO16** |

On some ESP32 boards IO17 is marked TX2 and IO16 RX2.

**No frame comes in?** Look at the ESP32 alone in the Serial Monitor (115200): "sent" must go up. Then, with USB out, take its two wires off and join IO16 to IO17 with one jumper: "wrong" must climb slowly. If it does, the ESP32 is right and the fault is at the Tang's end or in a jumper.

**ESP32 (the 38-pin board with ESP-WROOM-32 and CP2102), USB socket at the bottom, right-hand row, counted up from the USB end:** IO16 is the 8th, **IO17 the 9th**, IO21 the 14th. GND: the top right corner. Bottom left is 5 V: keep off it. Check: IO17 stands between 5 (above) and 16 (below).

**Plug in the Tang first, then the ESP32; take out the ESP32 first.** On 31 Dec the Tang's FPGA did not answer the loader ("no device found", the lights of its stored demo running all the same). With both boards unplugged and the Tang plugged in first it worked again. The cause is not proved. A likely one: an ESP32 that is on feeds a Tang that is off through the signal wire, so that the Tang does not start cleanly. It is not the numbers of the ports: the loader does not use them. Which board is on which port: `python3 tools/ports_v1.py` at the root.

## Run

    # ESP32: open esp32/rw1_modbus_box_v1/rw1_modbus_box_v1.ino in the Arduino IDE, board "ESP32 Dev Module", upload, close the Serial Monitor
    cd ~/Imago-FPGA-Explorations/bridges/builds/rw1
    sh build/build_rw1_v1.sh          # a minute or two
    sh card/run_rw1_v1.sh             # loads the Tang, watches for 30 s, says PASS or FAIL

    python3 card/rw1_monitor_v1.py          # live view
    python3 card/rw1_monitor_v1.py bytes    # every byte
    python3 card/rw1_monitor_v1.py ports    # which serial port is what

LEDs of the Tang: 0 blinks once a second (loaded), 1 a good frame, 2 a refused frame, 3 a sentence sent, 4 the wire from the ESP32 is low.

Ten frames a second, 19200 baud. Every tenth frame has a damaged check sum on purpose; the Tang must refuse it.

## Simulation

`python3 tests/test_rw1_v1.py` runs the sketch, the Tang design and the PC's monitor together, then with wires cut and faults planted (Verilator; about five minutes).

Status: [`LEDGER.md`](LEDGER.md).
