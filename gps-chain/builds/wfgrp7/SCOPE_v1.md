# Sink groups, per-word choice of the sink: scope v1 (wfgrp7)

Written 22 Dec 2026. Scope only: nothing here is built. Sources: the generator notes in `gen_grid_v53.py` (route memory #2188, S-Core route #2194, held routes #2084, scout ID #2035), the adapter `wf_sc_adapter_v3.v`, the plan `WIREFAB_DETECTOR_FRONT_PLAN_v1.md` (step 7), and the experiment wfgrp7-1. Read from those notes, not re-measured, unless marked.

## The question

Step 7: a group of physical sinks acts as one logical destination, so a word goes to whichever member is free. The first experiment (wfgrp7-1) showed that with the grid as it is, a group does not spread anything: the scout finds one member and the route memory keeps replaying it.

## What the grid already has, and what it lacks

Already there:
- **A busy rule in the cell.** A sink that already holds a path does not answer another scout (gen_grid_v12 note); held sinks are not offered again to ID or any-sink waves (khold, #2084). So "skip a member that is taken" exists, as a property of held routes.
- **The ID search** finds one sink among several with the same ID (wfgrp7-1: delivery works, the lower-numbered of the pair won each time).
- **Free choice of key** by whoever feeds the loop: the sink is chosen by the key's low bits (`--rsel 4`: 16 slots, each slot = one route, each sink ID = 0x10 + slot).

Lacking:
- **The loop is strictly one word at a time.** Per word the grid runs the route, and for the S-Core it waits for the answer (about 47,000 clocks) before the next word (#2194). The loop uses plain runs, so every word has finished and released before the next starts. No member is ever "busy" when the next word arrives, so a free-member rule would have nothing to decide.
- **One stored sink per slot.** The route memory replays it for ever (wfgrp7-1).
- **Only one consumer that is slow.** Delivery to a plain sink takes about 1,900 clocks, to the S-Core about 47,000. A group of plain sinks gains nothing in time. The bandwidth problem the plan mentions is the S-Core, and the card has one S-Core block; a group of S-Core inputs would need a second S-Core input (a second adapter or block). Its cost in LUTs has not been measured here.

So two separate things are called "sink groups": (a) choosing among members (selection), and (b) several words in flight at once (overlap). Selection alone gives no speed-up; the speed-up needs overlap and a second consumer.

## Options

**O3, rotate the key in front (needs no grid change).** The key's low 4 bits already pick the slot and the sink. Let the front end form the key as {class, member}: for 4 classes with a group of up to 4 members each, the 16 slots are all used, the sink table words give each member its own ID, and the front end (or any key source) steps `member` for every word of that class. The group is then a set of keys, the "logical destination" is the class, and the grid is unchanged. This is the mechanism step 6 already demonstrated (wfgps6: different keys to different sinks); only the key generator is new. Costs: a small counter per class in the front end; sixteen slots are used up; the choice is a plain rotation, so it does not know which member is free; word order across members is lost (fine for unordered data, wrong for a stream that must stay in order). Not tested as a group.

**O1, rotate inside the route memory.** A slot holds a list of cells and the loop steps through it. A change to the generator (a few more loop states, a new version, `--grp`), no new cell. Same behaviour as O3 but done in the grid, so the key source need not know about groups. Not needed if O3 is enough.

**O2, a real "whichever is free".** Held routes plus a search for every word of a group class (no stored route), and the loop must be able to leave a word in flight: it would issue the next word before the S-Core has answered, and release a member when its answer has been read. This uses the existing busy rule, but it needs the loop restructured (issue, poll, release), a flag per slot "search every time", and a second consumer to be worth it. The largest change and the only one that answers "free". Not started, and not justified until a second consumer exists.

## Recommendation

Do O3 first in simulation: it needs no grid change, it composes existing parts, and it settles whether a group of keys behaves as one logical destination (words delivered intact, none lost, members used in turn). Test T2 below. Leave O1 and O2 until there is a second consumer to feed, which is a decision about the hardware (a second S-Core input), not about the grid. Overlap (several words in flight) is the real prerequisite for any speed-up and is worth its own scope.

## Tests proposed

- **T1 (busy rule, existing hardware).** Two sinks with the same ID, the first taken by a held route (a HOLD run), then a second scout run by that ID: does it find the other member? Needs a host-driven run; not done.
- **T2 (O3).** The existing grid, four members for class 0 with IDs 0x10 to 0x13 on four sinks, words keyed by a rotating member number; check every word arrives intact at the member its key names and that all four are used. Simulation first.
- **Second experiment (done, wfgrp7-3 in the ledger):** which member of a same-ID pair the scout finds when the lower-numbered cell is the farther one. It informs O2 only.

## Not known

- Why the lower-numbered cell wins: wfgrp7-3 shows the lower number won in all four pairs tried, also where it is the farther cell if the cells are numbered in rows of 16 from the source at cell 0 (not checked against the generator); the cause is not analysed.
- The cost in LUTs of a second S-Core input.
- Whether a front end can know a member is free (no busy signal reaches it now).
- Whether word order matters for the GPS use: the S-Core filter keeps state, so GPS fixes must stay in order and must not be spread over several S-Cores; groups suit the unordered classes (counting rejects, logging) only.
