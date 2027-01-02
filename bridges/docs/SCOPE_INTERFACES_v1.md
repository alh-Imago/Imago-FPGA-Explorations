# Scope: more interfaces, each with its test

*1 January 2027. For Alan's wish: after the NMEA line out, "expand to include different interfaces, like the async serial used in PIC systems, mainly legacy, or I2C, and other ones ... something we can test". Proposal; of the table only the first row is made.*

## What an interface is here

A block with a wire on one side and words on the other. What lies inside the card does not notice which it is: a pressure from an I2C chip can be scaled, joined and sent out as NMEA like one from Modbus. So each new interface is one block, one entry in step 2 or 3 of page 1, and one part of the ESP32 sketch.

**Rule for every one of them, as for Modbus and GPS now:** the card also tells the PC the bare bytes of the line, and the PC works the value out again by itself. Otherwise we would only know that a number came, not that it is the right one.

Four steps of testing, in this order: on the bench with planted faults; in simulation with the real ESP32 sketch; on the Tang with the ESP32 playing the device; with a real device.

## The list

| | wires | Tang pins | who plays it in the test | to buy | made so far |
|---|---|---|---|---|---|
| **1. NMEA text out** | 1 | 1 | the ESP32 listens, the PC compares | nothing | **done: PASS on the Tang, 1 January** (front-20) |
| **2. Modbus out**: the card answers as a unit | 2 (3 with RS-485) | 2 to 3 | the ESP32 asks | nothing | the text half, run on the Kintex with the PC |
| **3. Async serial, any format** (old PIC kit) | 1 or 2 | 1 to 2 | the ESP32 sends each format | nothing; for real old kit a level changer | 8 bits without parity only |
| **4. I2C**: the card asks chips | 2 | 2 | **the PCA9685 that comes on 6 January**: its settings can be written and read back | nothing more | nothing |
| **5. Pulses**: count, frequency, width; and PWM out | 1 each | 1 each | the ESP32 makes and measures them | nothing | nothing |
| **6. 1-Wire** (DS18B20 thermometers) | 1 | 1 | a real DS18B20 | one DS18B20 | nothing |
| **7. SPI** (fast converters, thermocouples) | 4 | 4 | a real chip, later the ESP32 | say a MAX31855 or MCP3008 | nothing |
| **8. CAN** | 2 to a transceiver | 2 | the ESP32 has CAN built in | two 3.3 V transceivers | the fields, not the wire |
| **9. LIN and K-line** (cars) | 1 to a transceiver | 2 | the ESP32 behind a transceiver | LIN / K-line transceivers, 12 V | nothing; both are async serial underneath, so number 3 comes first |

The Tang has 7 pins free to wire, and a Modbus line with a GPS and a line out takes 5 with the talk line (pin 53, which is not among the 7). So a design takes a few of these, not all. The Kintex has more room, but no wires at the moment.

## 3. Async serial, in two layers

The word "async serial" says only how bits become bytes. What the bytes mean was each maker's own idea. So two layers, and the first is useful at once:

**Layer one, the format.** Speed 300 to 115,200; 7, 8 or 9 bits; parity none, even or odd; 1 or 2 stop bits; **upside down or not**. The last matters for old kit: a PIC or a BASIC Stamp wired to a PC's serial port through nothing but a resistor sends its bits inverted, and the BASIC Stamp has that as a setting of its own. The PIC's serial port can also send a ninth bit that marks a byte as an address, so that several PICs share one line.

*This also closes a gap we have:* Modbus devices with even parity, which is the standard's own default, can not be read today.

**Layer two, what the bytes mean,** described by the user and not programmed:

| kind | what the user says | example |
|---|---|---|
| text | what a line begins with, what separates the fields, which field is which value | `T=23.5,H=40` and a line end |
| bytes | the start byte or bytes, how long, where each value stands, 1 to 4 bytes, high or low byte first, with sign or not, which check sum (none, sum, XOR, CRC) | `55 | 01 2C | 00 FA | sum` |
| asked for | the same, and what has to be sent first to get it | send `R`, get a line |

No check sum in the old device means: a damaged value can not be told from a good one. The page should say so, not hide it.

**Test:** the ESP32 plays two "old devices", one of each kind, with damaged and cut-off messages among them. Its serial ports do 7 and 8 bits, parity, and inverted signals by themselves; the ninth bit it has to make by hand, so that comes last.

**Voltages, before any old kit is wired:** RS-232 swings to minus and plus 12 V and needs a MAX3232 or the like; a 5 V PIC needs a level changer. Neither goes to a pin of the Tang, which takes 3.3 V.

## 4. I2C

Two wires shared by up to a hundred or so chips, each with its address; the card asks. The user gives per reading: address, register, number of bytes, byte order, sign. That is the Modbus form with other words, so page 1 can use the same table. Both wires need a resistor to 3.3 V (4.7 kOhm is usual; most modules have them).

- **Why the PCA9685 first:** the ESP32 is a poor actor here. [Espressif's own notes](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/i2c.html) say that on the plain ESP32 the answer must be put ready beforehand, so it can not first look at which register is asked for. The PCA9685 is ordered anyway, and it is a real chip.
- **Setting up:** most chips want a few bytes written before they measure. So the block also gets a short list "write this at the start".
- **Where it ends:** some sensors (BMP280, BME280) give raw numbers that need a formula with a dozen constants read from the chip. One multiplication and one addition are not enough. Such a formula is work for an S-Core, or for page 2 on the PC. Chips that give plain numbers (LM75, TMP102, ADS1115, INA219) fit the scale as it is.

## 5. Pulses

Not a protocol, but probably the most common thing in old plant: a flow meter that closes a contact for each litre, an electricity meter that blinks, a fan that gives two pulses a turn. Count, frequency, and width become words like any other. An FPGA does this better than a small processor, because it misses none. The ESP32 can make exact pulse trains, and count ours.

## What has to change underneath

The report to the PC and the frame of the design know **two lines in and one line out**. Modbus, GPS and serial can take one of the two places each. Before a third input (say Modbus, GPS and I2C together) the report needs a new version. That is best done with number 4, when it is clear what I2C wants to tell.

## What it is for: a robot, or the idea of one (Alan, 1 January)

Sensors in, signals out to control; at first the ESP32 is the robot. Steps: 1. a servo moved by a joystick through the Tang (PASS on the Tang, 2 January, front-25). 2. The loop closed: a potentiometer on the shaft says where it is; an alarm, and the safe place (made, front-33, waits for the board; the potentiometer turned by hand at first). 3. Two joints with the PCA9685; the angles for a point worked out with CORDIC. 4. The arm drawn on a page. This goes before number 2 and 3 of the order below.

## Order, as I would do it

1. **NMEA out on the board**: done.
2. **Modbus out**, as agreed before; its text half exists.
3. **Serial, layer one**, with parity for Modbus as its first use. Then layer two: text, then bytes.
4. **I2C** with the PCA9685, and the report for more than two lines.
5. **Pulses.**
6. 1-Wire, SPI, CAN, LIN, K-line: each when a part is there to talk to.

If there is an old PIC system that is meant to be read in earnest, its manual or a recording of its line should decide how layer two looks, before it is made.

## Questions for Alan

1. Is there a certain old PIC system in mind? Its speed, and whether it sends text or bytes, would settle much.
2. Should the card only listen to such systems, or also ask and set? Setting needs more care: a wrong byte there moves something.

Sources: [Microchip on the PIC's serial port](https://developerhelp.microchip.com/xwiki/bin/view/products/mcu-mpu/8bit-pic/peripherals/eusart-ausart/), [Parallax, SEROUT](https://www.parallax.com/go/PBASICHelp/Content/LanguageTopics/Commands/SEROUT.htm), [Espressif, I2C](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/i2c.html), [DS18B20 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf). Pins and what has run: [front/LEDGER.md](../../front/LEDGER.md). CAN: [SCOPE_v2_CAN.md](SCOPE_v2_CAN.md).
