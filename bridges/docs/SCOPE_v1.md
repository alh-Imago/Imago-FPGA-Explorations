# Translation bridges around the wirefab: scope (v1, 28 Dec 2026)

A plan. Nothing here is built. An idea at this stage (Alan).

## The idea

Alan (28 Dec): add-on translation bridges for differing protocols. The way in strips out what the wirefab does not need but keeps it; the word passes from source to sink; the other half of the adapter puts back what the external system needs. The wirefab does the almost physical part, with some processing or splitting where wanted. A small test over JTAG is worth exploring; with PCIe it could grow into a more robust and adaptable system.

    outside bytes -> IN half -> 32-bit word -> wirefab -> 32-bit word -> OUT half -> outside bytes
                        |                         |                       |
                  checks, strips        routes, splits, S-Core jobs   rebuilds from its table

Each protocol needs one IN half and one OUT half. Any IN can then feed any OUT, so five protocols are ten halves, not a converter for every pair.

## What happens to the stripped parts

| part | what to do | Modbus RTU | CAN (sensorpack's frame) | NMEA text |
|---|---|---|---|---|
| can be worked out again | check on the way in, drop, recalculate on the way out | CRC-16 | CRC-15, length | checksum, line end |
| fixed for each channel | a table at the OUT half, by channel | function (3 or 4), byte count (2 or 4) | identifier, if not 0x100 + channel | sentence name |
| changes every message | must travel | none | 16-bit sequence counter | time in GPGLL |
| the reading | the word | address and value | identifier and value | channel and value |

Modbus has nothing in the third row, which makes it the right first case.

For the third row there are two choices, not decided: a second word behind the first (the detector adapters already send a key word and a data word together), or a new value made at the OUT half (a fresh counter or clock). The second is simpler but the far side no longer sees the original.

## What exists

| piece | state |
|---|---|
| Modbus IN half, `gps-chain/builds/wfsens5/rtl/wf_modbus_rx_v1.v` | on the card as a small test chip, 0 wrong; not joined to the wirefab |
| routing by channel, host-loaded table, S-Core jobs (`wfsens4`) | on the card, 0 wrong |
| words picked up at the sinks (`xmem6`) | whole chip simulated; build running |
| Python models of the CAN, Modbus and NMEA frames, both directions (`sensorpack`) | tested; to check hardware against |
| any OUT half | not started |
| a live way in to the grid | **missing**: today the host uploads a list of words and the grid works through it. A parser's word needs its own way in, with a queue |

## Steps

**1. Modbus in, Modbus out, no wirefab.** The existing parser with a new OUT half behind it, in a small chip on JTAG register 4 like `wfsens5`. Frame in, frame out.
Pass: good frames come back byte for byte; damaged frames give nothing out and are counted; a value beyond 24 bits is reported, not passed as if exact.

**2. A different protocol out.** The same way in, with a CAN or NMEA OUT half chosen by the table. Checked against sensorpack. This is the first real translation. For CAN the sequence counter is made at the OUT half. These are the frame's bytes only, not a CAN bus on a wire.

**3. Through the wirefab.** Parser to grid, grid to OUT half at the sinks. Needs the live way in, which is the largest piece of new work here. The sink side can use the tap made for `xmem6`. Register 4 is taken by the memory there, so the two have to share it (a tag byte in front of each command).

**4. Split and process.** One input to two OUT halves and to the explorable memory; one channel through an S-Core job on the way.

**5. PCIe, when there is a PC for it.** See below.

## Rules proposed

- A bad frame never becomes a good one. A recalculated checksum would hide the damage, so a frame that fails its check stops at the IN half and is counted.
- Nothing is lost quietly. What an IN half strips and cannot rebuild is named in its header; a value cut to 24 bits raises a flag.
- The halves know nothing about each other. They meet only at the 32-bit word, so a protocol can be added without touching the rest.
- The byte side of a half is plain "byte, valid, ready". JTAG, a pin or PCIe can then drive it unchanged.

## Limits

- The word: 16 channels, 8 protocol codes (3 used), 24-bit value. Longer messages need several words, kept in order, or more channels need a wider word. Both touch the existing designs.
- Two readings in one message (a GPS position) become two words. The OUT half must wait for both and know that they belong together.
- Speed: a plain word takes about 1,870 clocks in the grid (measured on the card in `wfsens4`), so at most about 26,700 words a second at 50 MHz, one at a time; a word that visits the S-Core takes about 10,700 to 11,800, so at most about 4,200. Enough for Modbus, NMEA and modest CAN. Not Ethernet.
- Ask-and-answer protocols: a Modbus master expects a reply in milliseconds. The OUT half should answer from the last stored value, which the explorable memory could give. The parser made so far reads replies, not questions.
- The Kintex card has no free pins, so over JTAG the PC carries the bytes. That proves the translation, not bus timing. A Tang Nano 20K has pins, for a real serial line.

## What PCIe would change

JTAG is slow (4,800 to 9,800 far-RAM words a second were measured on the S-Core line) and the host has to ask for everything. PCIe should remove that limit for the bytes going in and out; no PCIe figure has been measured here. The grid's one word at a time would then be the limit, and the next thing to widen.

If the byte side is kept plain as above, the bridges themselves should not need to change. A PCIe endpoint and a driver on the PC are separate work, and none is designed. The core repository's position since 1 Dec (#1721) stands: nothing is built for PCIe until there is a tower PC to run it.

## To decide

1. Parts that change every message: carry them in a second word, or make new ones at the OUT half?
2. Second protocol for step 2: CAN or NMEA?
3. One table shared by both halves, or one at each? (Proposed: one at each, loaded together by the host.)
