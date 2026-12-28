# Ledger: build xram1 (depth of 32-bit block RAM on the Tang Nano 20K)

### xram1-1 (28 Dec): written, simulated and built; not yet on the card

Alan (28 Dec): the builds are getting large; adjust the buffers, block RAM or LUT RAM sizes.

What was known (core repository, `s-core/latest.md`, block-RAM probe results 1 to 3, and ledger #1937, #1938): 32 bits x 32 words is right; every narrower shape tried (1, 4, 9, 16, 18 bits) reads wrong, as if address bits did not reach the memory; feeding the RAM at the falling clock edge did not cure the narrow ones; the cause was not found. A 32-bit RAM deeper than 32 words was never tried. That is what this tests: 64, 128, 256 and 512 words, one address for read and write, fed at the falling edge (needed for the hold time, as in xmem_store_v1).

Checks here: the PC program against the whole design in simulation, all units right and the one with a cut address bit caught, with the right bit named. Simulation cannot show the fault being looked for, which is in the real card or the toolchain. Build: 1,479 LUT4, 6 block RAMs, 94 MHz, no hold violations.

What depends on it: if 512 words read right, the 24 blocks of xmem3 (984 words) need 2 block RAMs instead of 31 and the sector buffer 1 instead of 4, so 3 in place of 35.
