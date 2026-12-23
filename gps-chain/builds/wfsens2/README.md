# Build wfsens2: two sinks per id (32 stored routes)

The id routing of wfsens1 with a second sink for every id: the grid's route memory is widened from 16 to 32 stored routes (`build/gen_grid_v54.py --rsel 5`), and the front end `wf_id_front_v2` adds a member to the key (16 ids x 2 sinks, or with MB 2: 8 ids x 4 sinks). The words of one id go to its sinks in turn. Simulation PASS for both; the card build (MB 1) was built (timing met, 16.92 %) and run on the Kintex card, PASS 120 of 120 (wfsens2-2). History: [`LEDGER.md`](LEDGER.md).

Commands (Alan's machine): see the ledger entry wfsens2-1 and `build/GRID_COMMAND.txt`.
