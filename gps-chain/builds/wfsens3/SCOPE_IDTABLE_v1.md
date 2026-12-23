# Scope: a host-loaded id table (stage after wfsens3; scoping only, nothing built)

Alan (23 Dec 16:58): the table is a loadable structure; its shape is on the card, the host fills it at initialisation. Kept small. Question: small and fixed in shape, or general from the start?

## What is fixed in wfsens3 today (build time)
- Which ids are job ids: `JOBMASK` in `wf_id_front_v3`; their key slot: `JSLOT`.
- Which job each id uses, and each job's window and script addresses: parameters `IDJV`, `INBV`, `LENV`, `SCRV` of `wf_sc_adapter_v4`.
- The sink group size (members per id): `MB` in the front end.
- Already host-set (at run time): the sink table words at the sink cells, and the far-RAM image (code, windows, scripts).

## Proposal: one id table, 16 entries, 32 bits each, in small on-chip RAM, written by the host over the existing host link before the first word
Entry fields (shape fixed on the card):
| field | bits | meaning |
|---|---|---|
| kind | 2 | 0 = sink (route by the id, with members), 1 = S-Core job, 2 = wirefab function node (reserved, not built), 3 = drop (counted) |
| job | 4 | job number, for kind 1 |
| member bits | 2 | sink group size 1, 2, 4, 8 (replaces the build-time MB), for kind 0 |
| protocol | 3 | the expected protocol code of the word (bits 27:25); a word that does not match is counted as bad, not routed |
| key slot | 5 | the route slot, for kind 1 and for kind 0 as the base |
| reserved | 16 | |

An entry never loaded = kind 3 (drop, counted), so a card without a table cannot misroute a word.
A second small table of up to 16 jobs holds the per-job addresses (IN_BASE, LEN_A, script) now fixed in the build; the host already writes the images they point to, so adding a job then needs no rebuild up to the 1024 code words and 256 shared words of the S-Core.

## Small and fixed shape, or general from the start?
My view: small and fixed shape, with the fields and the kinds reserved from the start. Reasons: (1) the table costs a few hundred LUTs of RAM and lookups, the front end and the adapter stay as simple as now; (2) the real generality is in the kind and the job number, which the host can change at will; (3) a general rule engine (match on several fields, chains of actions) would be large and nobody has yet needed it. Kind 2 (function node) is reserved so that adding it later changes no host-visible layout.

## Open
- The host command or address range for the table: to be read from the host bridge before design (not checked yet).
- Reload while running: allowed only between words (host idle); a word in flight is not affected.
- Bad and dropped counts: where read (the front end already has n_bad).
- Size and timing: unknown until built; expect a few hundred LUTs (not measured).

## Tests planned (before any build)
Front end and adapter against their wfsens3 versions with the table loaded as wfsens3's build-time values (equal at every clock); table not loaded (every word dropped and counted); reload between words; a protocol mismatch; whole-chip simulation with a different table than wfsens3's (e.g. id 4 as a job, id 0 as a sink) to show a change without a rebuild.
