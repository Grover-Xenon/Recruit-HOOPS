# RecruitHoops handle coverage report (draft, checkpoint-dated 2026-12-17)

**Status: search still running; no zip packaged yet.** Every number below is
from the 2026-12-17 integration checkpoint / universe build unless marked
"coordinator-reported, verify at packaging." Refresh all tables from the
final master before packaging — the refresh commands are at the end.

## Universe: everyone who has played minutes

- **36,069 observed people** (finals through 2026-12-16, harvested
  2026-12-17; season from 2026-11-01): every player observed with minutes
  (or a pick / v3 line) in D1/D2/D3-board or ESPN D1 play, plus flagged
  non-NCAA opponents observed in those games. Detail: `work/universe-stats.md`.
- **36,116 master rows** (`work/master-handles.csv`): the universe plus
  list/sheet-only rows, one row per person, handle + confidence filled only
  where found. At the checkpoint: **6,602 high, 648 medium, 28,866 blank**.
- Sources: D1 exact from ESPN by-athlete season stats; D2/D3 near-exact from
  NCAA sdataprod box scores (7,013/7,013 D2/D3-board finals harvested,
  minutes are a lower bound). Non-NCAA schools' own schedules are out of
  scope; unobserved NCAA remainder is at most a few dozen D2/D3 players.

| Division/gender | Observed | Master rows | High | Medium | Blank | Found % of master |
|---|---:|---:|---:|---:|---:|---:|
| D1 M | 6,688 | 6,700 | 2,031 | 252 | 4,417 | 34.1 |
| D1 W | 5,340 | 5,346 | 1,789 | 215 | 3,342 | 37.5 |
| D2 M | 5,071 | 5,077 | 849 | 54 | 4,174 | 17.8 |
| D2 W | 5,119 | 5,130 | 732 | 40 | 4,358 | 15.0 |
| D3 M | 7,198 | 7,204 | 697 | 45 | 6,462 | 10.3 |
| D3 W | 6,653 | 6,659 | 504 | 42 | 6,113 | 8.2 |
| **Men** | **18,981** | **18,981** | **3,577** | **351** | **15,053** | **20.7** |
| **Women** | **17,135** | **17,135** | **3,025** | **297** | **13,813** | **19.4** |
| **All** | **36,069** | **36,116** | **6,602** | **648** | **28,866** | **20.1** |

Found % is of *every player who has played minutes*, not of listed
standouts, so it is not comparable to the v3 13+ PPG coverage
(2,038/2,110 = 96.6%). Search order is by need (most-listed first), so
standout coverage is far higher than these percentages — see Dec 16 below.
Women's coverage tracks men's closely in D1 and trails in D2/D3 mainly
because search reached those queues later, not because handles are scarcer.

## Queue

- At universe build: **28,232 people without a messageable handle** in
  `work/universe-queue.csv`, ordered by times listed (List 2 frequency),
  then season minutes, then PPG. Tiers: 3,960 listed ≥3 times; 6,769 listed
  1–2 times; 2,988 never listed with ≥100 minutes; 14,515 never listed with
  <100/unknown minutes. 23,665 registry-confirmed D1/D2/D3, 4,567
  non-registry (board/list + ESPN cameo).
- Priority order worked: List 1 (658, Dec 16 "none") → List 2 (11,203
  season missing, 4,227 listed ≥3 times) → full minutes universe,
  conference-by-conference within division/gender.
- At the checkpoint the master still had **28,866 blank rows** — that is the
  honest remaining search queue, minus whatever batches land after the
  checkpoint. Blank means "not yet found or not provable," never guessed.

## List 1 (Dec 16 "none", 658 players)

- Checkpoint simulation by name+school against the merged index:
  **536 ready + 68 check-first = 604/658 found, 54 none** (old index: all
  658 none). By group (ready/check/none): D1M 82/5/2, D1W 74/8/3,
  D2M 93/5/11, D2W 118/14/12, D3M 67/13/10, D3W 102/23/16.
- **Coordinator-reported since the checkpoint: 607/658** (51 remaining).
  The master file on disk still matches the checkpoint counts exactly, so
  the extra 3 are in filled batches not yet merged — re-verify at packaging.
- List 2 (11,203 season missing) at the checkpoint: 2,349 ready, 446 check,
  8,408 none (old index: 1 sheet, 1 check, 11,201 none). Remaining none are
  mostly D2/D3 players search had not reached yet.

## December 16 night, before/after

| Dec 16 | Listed | Ready/handle | Sheet | Check | None |
|---|---:|---:|---:|---:|---:|
| Original night | 1,292 | 608 | — | 26 | 658 |
| Code-review re-run (old index) | 1,265 | 350 | 242 | 26 | 647 |
| After master import (live re-run) | 1,296 | 1,146 | 0 | 89 | 61 |

Live re-run: `python cloud/run_cloud.py --day 2026-12-16`, exit 0, PUBLISH,
problems [] — 233 games, 232 finals, 3 held, 1 waiting, 17 one-sided.
Sheet is 0 because highs now land ready and mediums check-first. Scorer
totals drift between runs (1,292 / 1,265 / 1,296) from source-side held
games in the NCAA feed, not from matching. After-import split
(total/ready/check/none): D1M 298/287/9/2, D1W 264/248/13/3,
D2M 184/164/10/10, D2W 207/169/18/20, D3M 154/130/14/10,
D3W 189/148/25/16. Women's Dec 16 coverage: 561/657 ready-or-check (85%);
men's: 594/636 (93%) — D2W/D3W none counts (20/16) are the biggest
remaining Dec 16 gaps.

## Medium-confidence verification

- Medium = evidence ties the account to the player but a person must look
  before messaging; mediums land check-first and on the ask list, never
  ready. Upgrade to high only on a second independent school tie
  (recruitment posts, team Instagram tags/co-author posts, official
  school/NIL pages, conference/box-score posts, name + Instagram search).
- **Coordinator-reported upgrades so far: D1 185, D2 8** (verify at
  packaging; the on-disk master still shows checkpoint medium counts —
  D1 467, D2 94, D3 87 — so confirm whether upgrades are already inside
  those counts or still in unmerged verify batches before quoting a
  post-upgrade medium total).
- Checkpoint ask list: 644 handles (all 643 unique medium handles plus
  retained `bj.davis3`); 6 handles are high for one player and medium for
  another and stay on ask.

## Import integrity (checkpoint)

- Placed on boards: 7,213 of 7,250 found rows; the 37 unplaced include 1
  invalid handle — Kareem Thomas, Seton Hall, `reemthomas_.` (trailing
  period) — not imported, not guessed; needs a search-side fix.
- Index: handles 8,341 → 13,747, names 2,155 → 11,076, ask 54 → 644;
  **0 keys dropped** vs the pre-import index; 6 conflicts kept existing
  (all master medium vs existing review handle, both shown check-first);
  no medium landed ready; re-import is idempotent (byte-identical output).
- Reachability: 6,598 high return ready, 648 medium return check, 3 high
  return check (shared handle with a medium row / ambiguous school), 1 high
  returns nothing (the invalid handle above).
- Tests: 103 pass. Matching: `find` ×1,292 in 5.6 ms after a 42.7 ms
  one-time `prepare()`.

## Honest remaining

- ~28.9k master rows blank at the checkpoint, concentrated in D3
  (12,575) and D2 (8,532) and in never-listed low-minute players; D1 blank
  is 7,759. Full-universe found % will stay well below standout coverage
  until the conference-by-conference queue finishes — that is expected,
  not a defect: accuracy over coverage, blank over guessed.
- Known open items: invalid `reemthomas_.` handle; 6 medium-vs-review
  conflicts to settle; 2 master handles on `retired_handles.json`
  (`neeg7._`, `parisrenee__`, kept — master is newer); school-box 6-site
  exception decision (see `CHANGES.md`); PC `build_bundle.py` must not run
  over the master-imported index until PC sheet/database catch up.

## Refresh at packaging

```
python cloud/import_master.py ../work/master-handles.csv --apply --report-json ../work/import-report.json
python cloud/coverage.py --sheet ../work/master-handles.csv
python -m unittest discover -s tests
python cloud/run_cloud.py --day 2026-12-16 --out report.html
```

Then update: master high/medium/blank by division/gender, List 1 and
List 2 found counts, Dec 16 totals, medium-upgrade counts, and the date
on this report.
