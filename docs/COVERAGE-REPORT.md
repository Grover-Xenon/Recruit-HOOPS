# RecruitHoops handle coverage report (checkpoint 2026-12-18)

**Status: search still running; sync-package updated locally, NOT pushed —
batched GitHub push pending Nash Allow (see `PUSH-MANIFEST.md` in the sync
package).** Numbers are from the 2026-12-18 ~00:05 EST checkpoint:
`build_master.py` merge of all filled batches on disk, then
`import_master.py --apply` (twice, idempotent), tests, Dec 16 `run_cloud`
sim, benchmark, and the ≥10 mpg join against `work/mpg/mpg.csv`.
Searchers were still writing `d3-batch13-filled.csv` during the merge
(it gained a high between the first and second build; the second build is
the one reported). Rows landing after the build are not in these numbers.

## This wave

New filled files since the 2026-12-17 evening checkpoint (checkpoint 2),
per-source applied counts verified against the files (alias lesson:
`handle`/`evidence` columns and confidence `blank` are normalized; a
`possible_handle` without `confidence=unproven` is never promoted):

| Source | Rows | Applied | High | Medium | Unproven | Pending rows |
|---|---:|---:|---:|---:|---:|---:|
| d3-batch8-filled | 300 | 10 | 7 | 3 | 0 | 0 |
| d3-batch9-filled | 300 | 31 | 27 | 4 | 0 | 0 |
| d3-batch10-filled | 300 | 17 | 14 | 3 | 0 | 0 |
| d3-batch11-filled | 300 | 26 | 24 | 2 | 0 | 0 |
| d3-batch12-filled | 300 | 54 | 51 | 3 | 0 | 0 |
| d3-batch13-filled | 300 | 49 | 48 | 1 | 0 | 128 (partial) |
| d3-batch14-filled | 300 | 41 | 31 | 10 | 0 | 257 (partial) |
| mpg-batch1-filled | 300 | 4 | 4 | 0 | 0 | 0 (296 searched blank) |
| **New files total** | **2,400** | **232** | **206** | **26** | **0** | **385** |

`build_master.py` did not glob `mpg-batch*-filled.csv`; the pattern was
added (latest wave, after medium-verify) in both `work/build_master.py`
and `sync-package/tools/build_master.py`. The unproven tier was already
implemented end to end (`possible_handle` column, `confidence=unproven`,
status `unproven_candidate`, excluded from found); this wave recorded
**0 unproven** anywhere, so unproven counts are 0 in master, index, and
Dec 16, reported separately throughout.

Master delta vs checkpoint 2 is **+244 found** (8,549 → 8,793): the 232
above plus 12 late high rows in `d3-batch6-filled` (3) and
`d3-batch7-filled` (9) that landed after the checkpoint-2 master copy.
All 244 were blank → high (218) or medium (26); no demotions, no
conflicts from the new sources.

## Master: everyone who has played minutes

36,116 master rows (`work/master-handles.csv`, md5
`26e37c5c8d48623ac70ff3e89de3489a`, now with the `possible_handle`
column): **8,026 high, 767 medium, 0 unproven, 27,323 blank**
(found = high+medium = 8,793 = 24.3%; was 7,808 / 741 / 0 / 27,567).
Effective-known adds `known_in_bot_by_id` rows (handle in the bot index
by ESPN id, blank in master): 5,446, for **14,239 effective (39.4%)**.

| Division/gender | Rows | High | Medium | Unproven (not found) | Blank | Found % | Known in bot | Effective % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 6,700 | 2,176 | 247 | 0 | 4,277 | 36.2 | 2,527 | 73.9 |
| D1 W | 5,346 | 1,898 | 203 | 0 | 3,245 | 39.3 | 2,002 | 76.7 |
| D2 M | 5,077 | 1,276 | 114 | 0 | 3,687 | 27.4 | 379 | 34.8 |
| D2 W | 5,130 | 1,185 | 74 | 0 | 3,871 | 24.5 | 323 | 30.8 |
| D3 M | 7,204 | 887 | 67 | 0 | 6,250 | 13.2 | 138 | 15.2 |
| D3 W | 6,659 | 604 | 62 | 0 | 5,993 | 10.0 | 77 | 11.2 |
| **Men** | **18,981** | **4,339** | **428** | **0** | **14,214** | **25.1** | **3,044** | **41.1** |
| **Women** | **17,135** | **3,687** | **339** | **0** | **13,109** | **23.5** | **2,402** | **37.5** |
| **All** | **36,116** | **8,026** | **767** | **0** | **27,323** | **24.3** | **5,446** | **39.4** |

Found % is of *every player who has played minutes*, not of listed
standouts, so it is not comparable to the v3 13+ PPG coverage
(2,038/2,110 = 96.6%). Universe: 36,069 observed people, finals through
2026-12-16 (detail: `work/universe-stats.md`).

## ≥10 mpg coverage (Nash's 95% denominator)

Joined `work/mpg/mpg.csv` (minutes through 2026-12-16 finals; 146 mpg
unknown excluded from the denominator) to the new master by
name+school+division+gender (36,116/36,116 matched). Effective =
high + medium + known_in_bot_by_id; unproven (0) excluded from found
and effective. Gap = additional finds to reach ceil(95% × denom).

| Group | Denom ≥10 mpg | High | Medium | Unproven | Known in bot | Needs handle | Master-found % | Effective % | Gap to 95% eff. | Gap to 95% found |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 4,456 | 1,523 | 195 | 0 | 1,748 | 990 | 38.6 | 77.8 | 768 | 2,516 |
| D1 W | 3,908 | 1,406 | 162 | 0 | 1,518 | 822 | 40.1 | 79.0 | 627 | 2,145 |
| D2 M | 3,249 | 1,093 | 103 | 0 | 252 | 1,801 | 36.8 | 44.6 | 1,639 | 1,891 |
| D2 W | 3,514 | 1,025 | 70 | 0 | 229 | 2,190 | 31.2 | 37.7 | 2,015 | 2,244 |
| D3 M | 4,053 | 822 | 59 | 0 | 90 | 3,082 | 21.7 | 24.0 | 2,880 | 2,970 |
| D3 W | 4,272 | 570 | 56 | 0 | 54 | 3,592 | 14.7 | 15.9 | 3,379 | 3,433 |
| **Men** | **11,758** | **3,438** | **357** | **0** | **2,090** | **5,873** | **32.3** | **50.1** | **5,286** | **7,376** |
| **Women** | **11,694** | **3,001** | **288** | **0** | **1,801** | **6,604** | **28.1** | **43.5** | **6,020** | **7,821** |
| **All** | **23,452** | **6,439** | **645** | **0** | **3,891** | **12,477** | **30.2** | **46.8** | **11,305** | **15,196** |

This wave moved the ≥10 mpg effective gap 11,501 → 11,305 (−196 finds
were ≥10 mpg; the other 48 were <10 mpg or mpg-unknown). D1 is closest
(77.8% M / 79.0% W effective); D3W is furthest (15.9%, gap 3,379 of
3,592 still missing — 94% of the missing must be found). Denominator
caveats (non-registry cameos, box-sum lower bound, ±1–2% near-threshold
sensitivity) are in `work/mpg/MPG-REPORT.md`.

## Queue

- Master blank rows: **27,323** (21,877 excluding known_in_bot_by_id).
  Blank = not yet found or not provable, never guessed.
- Pending: `d3-batch13` (128 rows), `d3-batch14` (257 rows),
  `d3-batch15.csv` … `d3-batch42.csv` (28 batches), `d1-queue-batch1.csv`,
  and the ≥10 mpg queue (`work/mpg/mpg-queue-batch2..74.csv`; batch 1
  searched, 4 found / 296 blank).
- Priority: ≥10 mpg players first (12,477 still missing), then the rest
  of the minutes universe; medium-upgrade pass at each
  conference/division completion (upgrade only on a second independent
  school tie).

## List 1 / List 2 (name+school simulation against the index)

- List 1 (658 Dec 16 "none"): **536 ready + 68 check + 0 unproven +
  54 none = 604/658 found** — unchanged. By group ready/check/none:
  D1M 82/5/2, D1W 74/8/3, D2M 93/5/11, D2W 118/14/12, D3M 67/13/10,
  D3W 102/23/16. (607 was the pre-verify `list1-merged` stage; 604 is
  verified.)
- List 2 (11,203 season missing): **3,280 ready, 571 check, 0 unproven,
  7,352 none** (checkpoint 2: 3,141 / 546 / 7,516; +164 found). By group
  ready/check/none: D1M 834/176/396, D1W 846/158/412, D2M 588/88/1,073,
  D2W 608/63/1,172, D3M 214/37/1,921, D3W 190/49/2,378.

## December 16 night, before/after

| Dec 16 | Listed | Ready | Sheet | Check | Unproven | None |
|---|---:|---:|---:|---:|---:|---:|
| Original night | 1,292 | 608 | — | 26 | — | 658 |
| Checkpoint 2 (2026-12-17) | 1,296 | 1,149 | 0 | 88 | 0 | 59 |
| **This checkpoint** | **1,296** | **1,149** | **0** | **88** | **0** | **59** |

`python3 cloud/run_cloud.py --day 2026-12-16`, exit 0, PUBLISH,
problems [] — 233 games, 232 finals, 3 held, 1 waiting, 17 one-sided
(`work/dec16-checkpoint3.html`). Unchanged: none of this wave's finds
were Dec 16-listed players still missing a handle. Split
total/ready/check/unproven/none: D1M 298/287/9/0/2, D1W 264/248/13/0/3,
D2M 184/165/9/0/10, D2W 207/171/18/0/18, D3M 154/130/14/0/10,
D3W 189/148/25/0/16; men 636=582/32/0/22, women 660=567/56/0/37.
Women's ready-or-check 623/660 (94%), men's 614/636 (96%).

## Import integrity (this checkpoint)

- `python3 cloud/import_master.py ../work/master-handles.csv --apply
  --report-json ../work/import-report.json`; filter on confidence, never
  status. Placed **8,748 of 8,793** found rows on boards (168,314 seen);
  45 unplaced, including 1 invalid handle — Kareem Thomas, Seton Hall,
  `reemthomas_.` — not imported, not guessed.
- Index vs checkpoint 2: handles 15,253 → **15,551** (l 14,624 / r 916 /
  c 11 / u 0), names 12,697 → **12,943** (l 11,775 / r 1,168), ask
  739 → **765**; 0 replaced, 7 conflicts kept existing (all master
  medium vs existing review handle, both check-first), no medium landed
  ready, 0 keys dropped.
- Idempotent: second import over the same master reported
  15,551 → 15,551, 0 replaced, byte-identical `handles.json`
  (md5 `03e5113f652ff4d9c259ad62c6c6e254` both runs).
- Reachability by master name+school: 8,023 high return ready, 767
  medium return check, 1 high returns check (Carson Jones, Oklahoma
  Christian — ambiguous school), 2 high return nothing (Kareem Thomas
  invalid handle; Jaymar Montanez, P.R.-Rio Piedras — unplaced).
- 4 master handles are on `retired_handles.json` (`capri_hsims`,
  `itsjaelynlee`, `neeg7._`, `parisrenee__`); kept, master is newer.
- Tests: `python3 -m unittest discover -s tests` — **113 pass**.
  Benchmark (best of 20): `match.prepare` 31.0 ms once; `find` ×1,296
  Dec 16 players 5.52 ms (881 name+school hits; the rest resolve by
  ESPN id in the live run); ×1,292 master-found 5.24 ms, all hit;
  ×1,292 List 1 + List 2 head 5.66 ms, 952 hits.

## Honest remaining

- ≥10 mpg gap to 95% effective: **11,305** (D1M 768, D1W 627, D2M 1,639,
  D2W 2,015, D3M 2,880, D3W 3,379). This wave's yield (232 finds from
  2,400 searched rows, mpg-batch1 only 4/300) shows the remaining queue
  is the hard tail; 95% in every division/gender is not close.
- 27,323 master rows blank, concentrated in D3 (12,243).
- Open items unchanged: invalid `reemthomas_.`; Jaymar Montanez
  unreachable by name+school; 7 medium-vs-review conflicts; 4 retired-list
  handles kept; school-box 6-site exception decision; PC
  `build_bundle.py` must not run over the master-imported index until PC
  sheet/database catch up.
- Sync-package updated locally to this checkpoint; **not pushed** —
  batched GitHub push pending Nash Allow.

## Refresh at packaging

```
python3 work/build_master.py
cd recruithoops-bot
python3 cloud/import_master.py ../work/master-handles.csv --apply --report-json ../work/import-report.json
python3 cloud/coverage.py --sheet ../work/master-handles.csv
python3 -m unittest discover -s tests
python3 cloud/run_cloud.py --day 2026-12-16 --out ../work/dec16-checkpoint3.html
```

Then update: master high/medium/unproven/blank by division/gender
(found = high+medium only, unproven separate), ≥10 mpg table (join
`work/mpg/mpg.csv`), List 1/2 counts, Dec 16 totals, and the date.
Verify applied counts per filled batch — watch for `handle`/`evidence`
alias columns and for batches still being written by searchers.
