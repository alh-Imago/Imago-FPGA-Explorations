# Cards gathered from the net

275 cards and boards that others have described and published under open licences ([`LICENCES.md`](LICENCES.md)). **None of these has been tried by us.** The ones we have and have worked with are in `../boards`.

    python3 man/man_v1.py cards              all of them
    python3 man/man_v1.py cards arty         those with that word in name, chip or maker
    python3 man/kit_v1.py digilent-basys3    the card on one page, and a first project where there can be one

What was done with them:

- **Held against the chip.** Where the open tools have a table of the chip, every pin was looked up in it. A card with pins that are not in the table says which. Often those are pins of a fixed use (fast links, the processor of a Zynq); sometimes the published file serves two sizes of a card.
- **Two sources** where there are two: then the card says how many pins they share.
- **Built.** [`SWEEP.md`](SWEEP.md): the first project of 58 cards was built and placed with the open tools; for 103 it is written for Vivado or Quartus; 114 are a description only, because the clock comes as a pair, no light is named, or the maker's tool is not one we write for.
- **Not made up:** which level lights a lamp is often not said. Then `high` is taken, and the card says so. A first project blinks either way.
- **Compared with what we know:** four of our own boards are in LiteX-Boards too. All 328 signals of the Kintex card are the same there; so are clock, lights, buttons and serial pins of the Tang, the iCEBreaker and the QMTECH board.

A gathered card becomes one of ours when someone has built its first project, loaded it and seen the lights count.

Made by `man/gen/gather/`. Do not edit the files; a mistake in one is best told to its source as well.
