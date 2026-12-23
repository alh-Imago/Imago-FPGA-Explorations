# Build wfgps6: sink-defined rules with rotating groups (steps 6 and 7)

The GPS classes sent to different sinks by rules the host writes at the sinks, the routes learned by the route memory, and the unordered classes (suspect, garbage, none) spread over two sinks each by a rotating member number in the key. The plausible fixes go to the S-Core in order. Simulation PASS; built (timing met, 16.27 %) and run on the Kintex card, PASS 120 of 120 (wfgps6-3). History: [`LEDGER.md`](LEDGER.md).

Build and card commands (Alan's machine): see the ledger entry wfgps6-2 and `build/GRID_COMMAND.txt`.
