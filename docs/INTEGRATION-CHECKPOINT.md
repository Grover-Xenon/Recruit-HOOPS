# RecruitHoops integration checkpoint (2026-12-17)

Master handle list merged into the bot's `cloud/handles.json`. Search was
still running at this checkpoint, so **no zip was packaged**. All numbers
below are from the master snapshot imported here; the master file had not
changed during the import (md5 `d95a22a716d7538cf14e573dd4cf1986` before and
after).

## Re-run as more batches land (one command)

From `recruithoops-bot/`:

```
python cloud/import_master.py ../work/master-handles.csv --apply --report-json ../work/import-report.json
```

That is the whole update step. It is idempotent: a second run over the same
master reported `13747 -> 13747` handles, 0 replaced, and wrote a
byte-identical `handles.json` (md5 `14e52cac75bdd0f0be30a841a7e8f77a` both
times). Drop `--apply` for a dry run. Placement boards default to
`../work/espn_byathlete.csv` + `../work/ncaa_box_players.csv`
(`--espn-seen` / `--ncaa-seen` to override); if the master looks cut short
(<100 found rows, e.g. mid-rebuild) it refuses.

## How it works

New `cloud/import_master.py`, using the bot's own placement path
(`sheet_match.assign`, extended to carry a per-row code; `load_rows` now
accepts the master format and filters it on confidence). Filter is on
**confidence, never status**: high rows land as code `l` (ready), medium
rows as `r` (check first, and on the ask list), all other rows ignored.
Placement is against 168,314 seen board players (ESPN by-athlete ids +
NCAA box team keys); each found row also lands under its master school
spelling, so a board spelling the school the master's way matches exactly.
Existing entries are never dropped; a bot likely/confirmed handle is never
silently overwritten (conflicts reported); high replaces sheet/review/
wrong-marked entries, medium replaces only wrong-marked (names: also
sheet). A by-handle sweep then forces every entry for a medium-only handle
to check-first and every entry for a high-only handle to ready, so no stale
key/spelling contradicts the master confidence. Full policy is in the
module docstring.

Warning: PC-side `build_bundle.py` / `new_list.py` still rebuild
`handles.json` from the PC database + `data/nash_handles.csv` (untouched
here). Do not run them over this index until sheet/database catch up, or
the master additions will be lost.

## Master snapshot and coverage

36,116 rows: 6,602 high, 648 medium, 28,866 blank.

| | Total | High | Medium | Blank | Found % |
|---|---:|---:|---:|---:|---:|
| D1 M | 6,700 | 2,031 | 252 | 4,417 | 34.1 |
| D1 W | 5,346 | 1,789 | 215 | 3,342 | 37.5 |
| D2 M | 5,077 | 849 | 54 | 4,174 | 17.8 |
| D2 W | 5,130 | 732 | 40 | 4,358 | 15.0 |
| D3 M | 7,204 | 697 | 45 | 6,462 | 10.3 |
| D3 W | 6,659 | 504 | 42 | 6,113 | 8.2 |
| Men | 18,981 | 3,577 | 351 | 15,053 | 20.7 |
| Women | 17,135 | 3,025 | 297 | 13,813 | 19.4 |

Found % is of every player who has played minutes, not of listed
standouts, so it is not comparable to the v3 13+ PPG coverage.

## Import result

- Placed on boards: 7,213 of 7,250 found rows. Unplaced 37: 30 name on no
  board, 5 no board clearly this school, 1 two schools fit (Carson Jones,
  Oklahoma Christian — still surfaces check-first via the name fallback),
  1 invalid handle (below). The other 35 valid unplaced rows land under
  their master school spelling.
- Entries produced: 7,852 by player key (ESPN/NCAA), 10,848 by name
  (7,526 board spellings + 7,247 master spellings, overlap merged).
- Index: handles 8,341 -> **13,747** (l 12,932 / r 804 / c 11; no `s`, no
  `x` left), names 2,155 -> **11,076** (l 10,048 / r 1,028), ask 54 -> 644.
  File 373,975 -> 1,024,116 bytes.
- Preservation audit vs the pre-import index
  (`work/handles-before-integration.json`): **0 keys dropped** in either
  table. Handles: 5,970 entries identical, 2,302 same handle with code
  changed (mostly sheet -> ready, mediums sheet -> check), 69 handle
  changed (68 review -> master high, 1 wrong-marked -> master high:
  BJ Davis, Creighton, `bj.davis3` x -> `beejmoneyy` l). Names: 2,154 code
  changes, 1 handle changed (the same Creighton entry, the only stale
  wrong name entry).
- Conflicts kept existing: 6, all master medium vs an existing review
  handle for the same ESPN id (Jake Hansen, Tyler Mason, DJ Brown, Xavier
  McKinney, Annika Corcoran, Circe Rubio Remolar). Both handles show as
  check-first; the by-id one wins on the page. No high conflict was kept
  over a master row, and no medium landed ready.
- Reachability audit: looking up every found row by master name+school,
  6,598 high return ready, 648 medium return check, 3 high return check
  (Jadon Burgess and Jamail Garland, whose handles also have a medium row
  at another school, so weakest code wins; Carson Jones above), and 1 high
  returns nothing: **Kareem Thomas, Seton Hall, `reemthomas_.`** — trailing
  period is not a valid Instagram handle, so it was not imported and not
  guessed at. Needs a search-side fix.
- Ask list: all 643 unique medium handles, plus `bj.davis3` retained from
  the old list (master has no found row for it; it is B.J. Davis-Ray's
  ready handle, so his row still carries the check note). 6 handles are
  high for one player and medium for another; they stay on ask.
- 2 master handles are on `retired_handles.json` (`neeg7._` high,
  `parisrenee__` medium); kept, master is newer, noted in the report.
- Full first-run report: `work/import-report-first-run.json`
  (`work/import-report.json` is the idempotent second run).

## December 16 verification

Original night: 1,292 listed, 608 with handle, 26 check, 658 none
(List 1). Simulation of List 1 by name+school against old vs new index
(old index: all 658 none, as expected):

| List 1 (658) | Ready | Check | None |
|---|---:|---:|---:|
| D1 M (89) | 82 | 5 | 2 |
| D1 W (85) | 74 | 8 | 3 |
| D2 M (109) | 93 | 5 | 11 |
| D2 W (144) | 118 | 14 | 12 |
| D3 M (90) | 67 | 13 | 10 |
| D3 W (141) | 102 | 23 | 16 |
| **Total** | **536** | **68** | **54** |

Live re-run `python cloud/run_cloud.py --day 2026-12-16 --out /tmp/report.html`
(exit 0, PUBLISH, problems []): 233 games, 232 finals, **1,296 scorers —
1,146 ready, 0 sheet, 89 check, 61 none**, 3 held, 1 waiting, 17 one-sided.
Sheet is 0 because highs now land ready and mediums check-first. Scorer
total differs from both the original 1,292 and the code-review re-run
(1,265; 350 ready / 242 sheet / 26 check / 647 none) — source-side drift
in held games, as noted in `CODE-REVIEW.md`, not matching. Page data
parsed back out of the HTML to verify it renders with these rows;
80 of the 89 check rows carry the ask flag, 1 ready row does (`bj.davis3`).

| Live Dec 16 | Total | Ready | Check | None |
|---|---:|---:|---:|---:|
| D1 M | 298 | 287 | 9 | 2 |
| D1 W | 264 | 248 | 13 | 3 |
| D2 M | 184 | 164 | 10 | 10 |
| D2 W | 207 | 169 | 18 | 20 |
| D3 M | 154 | 130 | 14 | 10 |
| D3 W | 189 | 148 | 25 | 16 |

List 2 (11,203 season missing) by name+school, new index: 2,349 ready,
446 check, 8,408 none (old index: 1 sheet, 1 check, 11,201 none). The
remaining none are mostly D2/D3 players the search has not reached yet.

## Tests and benchmark

- `python -m unittest discover -s tests`: **103 pass** (96 before + 7 new
  in `tests/test_import_master.py`: confidence-not-status filtering,
  master-format `load_rows`, ambiguous spelling, weakest-code placement,
  merge policy incl. sweep and ask rebuild, end-to-end import +
  idempotent re-import, coverage on the master).
- `match.prepare` on the new index: 42.7 ms once. `find` x1,292 (List 1 +
  List 2 players, best of 20): **5.6 ms**; x1,292 master-found players:
  5.2 ms, all hit. (Pre-import benchmark was 6.6 ms on the smaller index.)
- `python cloud/coverage.py --sheet ../work/master-handles.csv` reports
  the master table above; placed-in-names-index equals found per group
  except D1 M (2,282 of 2,283; the invalid handle).

## Files changed

- `cloud/import_master.py` (new), `cloud/handles.json` (merged index)
- `cloud/sheet_match.py` (assign carries codes; `load_rows` accepts master
  format, confidence-filtered)
- `cloud/coverage.py` (`--sheet` / `--index`)
- `tests/test_import_master.py` (new, 7 tests)
- `README.md`, `START-HERE-MUSE.md` (import command, checkpoint banner,
  build_bundle overwrite warning)
- `work/INTEGRATION-CHECKPOINT.md` (this file),
  `work/import-report.json`, `work/import-report-first-run.json`,
  `work/handles-before-integration.json` (pre-import index backup)

Generated `cloud/work/` cache from the live run was deleted. No zip
packaged; search still running.
