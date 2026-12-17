> Sync-package note (2026-12-17): this is the bot's original README, kept as
> record. In this repo layout the master is `data/master-handles.csv` (not
> `../work/…`); use the root `README.md` + `SYNC-PROTOCOL.md` for commands.

# Recruit Hoops bot

Collects finished men's and women's college games (Divisions 1–3), picks the
standouts from each one, attaches Instagram handles from the handle list, and
writes one private report page. A person opens each profile, copies the
message and sends it. **The bot never sends anything and never guesses a
handle.**

Who makes the list (`cloud/picks.py`, the only place this is set): the top 5
scorers in each game, plus anyone else with 10+ rebounds, 7+ assists,
4+ steals or 4+ blocks. There is no season-average or minimum-points limit,
which is why the list is much bigger than the old 13+ PPG handle package.

## Commands

Python 3.11+, from this folder. The only add-on is `requests`.

```
pip install requests
python -m unittest discover -s tests          # 103 tests
python cloud/import_master.py ../work/master-handles.csv --apply --report-json ../work/import-report.json
                                              # merge the master handle list into cloud/handles.json
                                              # (idempotent; re-run as search batches land)
python cloud/coverage.py                      # sheet/index/queue coverage, no network, no database
python cloud/coverage.py --sheet ../work/master-handles.csv
                                              # master coverage by division/gender
python cloud/coverage.py --json               # same, machine-readable
python cloud/coverage.py --queue lists/1-fill-first-last-night.csv --out reports/queue.csv
                                              # missing queue deduped, most-listed first
python cloud/run_cloud.py --day 2026-12-16 --out report.html
                                              # collect that night again, write the page (1-2 min)
```

PC-only tools (need the PC game database, not in this package):
`cloud/missing_list.py` (live missing queue), `cloud/new_list.py` (swap in a
new handle list, `--add` for filled batches), `cloud/build_bundle.py`
(rebuild `handles.json` + the cloud bundle), `cloud/fill_database.py`,
`import_nash_csv.py`.

## How matching works

Handles are matched on **name, school, division and gender**; filter on
`confidence`, never on `status`. Codes in the index: `c` confirmed, `l`
likely, `s` from the sheet, `r` check first, `x` wrong/blocked.

- `cloud/match.py` is the shared matcher (standard library only). Call
  `prepare(index)` once per run; after that `find()` is O(1) per player:
  by player key, then by `league|school-spelling|name`, then — only when the
  school spelling is new, the name is unique for the league in the index,
  and the known spelling shares a word with this school — the same handle as
  `r` (check first), never as ready. Two teammates whose names fold to one
  key (John Smith / John Smith Jr.) both get `r` for a name-matched handle.
- `cloud/sheet_match.py` places every sheet row on a real box-score player
  (PC side, when the bundle is built): exact name key + league, school ranked
  by registry/prefix/abbreviation, ambiguous or same-name-teammate rows left
  unplaced with a reason. `cloud/school_aliases.json` pins the schools whose
  board spelling no rule can derive (Caltech, Sewanee, King (TN),
  North Central (MN) vs (IL), …); add new ones there, as a string or a list.
- Name folding (`name_key`): accents and mojibake (`AcuÃ±a`) repaired,
  `Hoban, Siena` = `Siena Hoban`, a first-word suffix is a name (`IV Pettit`,
  `JR Smith`, `V. J. Edgecombe` keep theirs), a later suffix drops
  (`IV Pettit Jr.` = `IV Pettit`), and dropping never leaves one word
  (`James Jr.` ≠ `James`).
- `cloud/handles.json` is compact: a bare handle string means the default
  code (`l` in `handles`, `s` in `names`); `[handle, code]` otherwise.
  `match.prepare()` reads both the compact and the old long form, and
  `match.compact()` writes the compact form. `build_bundle.py` emits compact.
- `cloud/import_master.py` merges the master handle list (every observed
  player; handle + confidence filled only where found) into `handles.json`
  without the PC database: placement is `sheet_match.assign` against the
  ESPN/NCAA harvest files beside the master, high rows land as `l` (ready),
  medium rows as `r` (check first, and on the ask list), existing by-id
  entries are never dropped, and a bot likely/confirmed handle is never
  silently overwritten (conflicts are reported). It is idempotent, so
  re-running it as search batches land is the whole update step. Note the
  PC-side `build_bundle.py`/`new_list.py` still rebuild `handles.json` from
  the PC database + `data/nash_handles.csv`; do not run those over a
  master-imported index until the sheet/database catch up, or the master
  additions will be lost.

## Invariants

- Never sends a message; never guesses a handle. Uncertain = blank or
  check-first.
- Cloud data comes only from `site.api.espn.com` and `sdataprod.ncaa.com`
  (see the note in `work/CODE-REVIEW.md` about the pre-existing reviewed
  school-box fallback, which is a decision for Nash).
- Only dependency is `requests`. `cloud/match.py`, `cloud/picks.py` and
  `cloud/coverage.py` are standard-library only.
- The page keeps the last good night: a source failure, no finals, no
  scorers, or a large shrink against the live page exits 3 and writes
  nothing.

## Files

| File | What it does |
|---|---|
| `cloud/run_cloud.py` | Collects games, builds the page, refuses to replace a good page with a bad one |
| `cloud/picks.py` | Who makes the list |
| `cloud/match.py` | O(1) handle matching, name/school folding, index prepare/compact |
| `cloud/sheet_match.py` | Places every sheet row on a real player (PC) |
| `cloud/coverage.py` | Coverage report + missing-queue export (no network/database) |
| `cloud/import_master.py` | Merge the master handle list into `handles.json` (idempotent, no database) |
| `cloud/school_aliases.json` | Sheet school → board spelling(s) no rule can derive |
| `cloud/handles.json` | The finished lookup the bot reads (compact) |
| `cloud/page.html` | The report page |
| `data/nash_handles.csv` | The v3 handle list, unchanged |
| `lists/` | Missing-handle queues and the import report |
| `tests/` | 103 tests; `test_matching_fixes.py` is the 2026-12-17 review regressions, `test_import_master.py` the master import |
