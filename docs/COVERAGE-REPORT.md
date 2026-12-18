# RecruitHoops handle coverage report (sync-2026-12-18.4)

**Status: LOCAL ONLY, not pushed. sync-2026-12-18.4 is assembled on top of
sync-2026-12-18.3 with `PUSH-MANIFEST.md` ready for a 3-chunk push
(core/docs, then master part1, then master part2, byte-exact split, see
`data/MASTER-SPLIT-NOTE.md`); xlsx excluded from GitHub (binary), CSV
canonical.** Numbers are from the 2026-12-18 ~07:38 EST freeze:
`build_master.py` merge of all filled batches on disk through
d3-batch42, then `import_master.py --apply` (twice, byte-identical),
164 tests (113 bot + 26 product + 25 business), Dec 16 `run_cloud` sim,
and the ≥10 mpg join against `work/mpg/mpg.csv`. No searching, no
Instagram calls in this integration.

## This wave (vs sync-2026-12-18.3)

Per-source counts verified against the files (alias lesson:
`handle`/`evidence` columns and confidence `blank` are normalized; a
`possible_handle` without `confidence=unproven` is never promoted; a
trailing ` (unproven)` label is stripped). Every row's
name+school+division+gender key matched an existing master row — no
alias misses, no in-wave duplicate keys, no invalid handles:

| Source | Rows | Tier rows in file | High | Medium | Unproven | New vs .3 |
|---|---:|---:|---:|---:|---:|---:|
| d3-batch28-filled | 300 | 18 | 17 | 1 | 0 | 18 |
| d3-batch29-filled | 300 | 11 | 8 | 0 | 3 | 11 |
| d3-batch30-filled | 300 | 18 | 13 | 0 | 5 | 18 |
| d3-batch31-filled | 300 | 60 | 51 | 7 | 2 | 60 |
| d3-batch32-filled | 300 | 19 | 13 | 1 | 5 | 18 |
| d3-batch33-filled | 300 | 11 | 7 | 1 | 3 | 11 |
| d3-batch34-filled | 300 | 35 | 20 | 13 | 2 | 35 |
| d3-batch35-filled | 300 | 16 | 14 | 1 | 1 | 16 |
| d3-batch36-filled | 300 | 17 | 13 | 2 | 2 | 17 |
| d3-batch37-filled | 300 | 19 | 15 | 2 | 2 | 19 |
| d3-batch38-filled | 300 | 79 | 77 | 2 | 0 | 79 |
| d3-batch39-filled | 300 | 39 | 34 | 3 | 2 | 38 |
| d3-batch40-filled | 300 | 39 | 36 | 0 | 3 | 39 |
| d3-batch41-filled | 300 | 51 | 42 | 6 | 3 | 51 |
| d3-batch42-filled | 140 | 21 | 19 | 2 | 0 | 21 |
| **Total** | **4,340** | **453** | **379** | **41** | **33** | **451** |

Master delta vs .3 is **+418 found** (9,501 → 9,919) plus 33 unproven:
every changed row was blank → high (377), medium (41), or unproven
(33); no demotions, no same-confidence handle changes, no conflicts
from the new sources (the 29 build conflicts are all pre-existing
medium-verify/settled). The 2 tier rows that are not new re-applied an
identical high already in the master (Dylan Archey, Ozarks (AR),
`d.archey1`, d3-32; Anthony Henson, VTSU Randolph, `antmanfromdao`,
d3-39). Three handles are now shared by name-variant master rows of
the same person (`romuloddg` Rome/Romulo Delgado-Gonzalez, MIT;
`gabbie.gerrodette` Gabby/Gabbie Gerrodette, UMass Boston;
`camdichiara2` Camden DiChiara/DiChaiara, UMass Dartmouth) — 45 shared
handles in the master, all pre-existing pattern. Unproven is now 81
rows (51 D3M, 30 D3W; 79 of them ≥10 mpg), listed "(unproven)",
excluded from found/coverage, never ready, never DM without human
proof. The D3 queue is complete except d3-batch14 (257 rows pending).

## Master: everyone who has played minutes

36,116 master rows (`data/master-handles.csv`, 5,506,796 bytes, md5
`854d14916190d0c7b36c2d9463a3e102`, shipped split part1+part2 byte-exact):
**9,052 high, 867 medium, 81 unproven, 26,116 blank**
(found = high+medium = 9,919 = 27.5%; was 8,675 / 826 / 48 / 26,567).
Effective-known adds `known_in_bot_by_id` rows (handle in the bot index
by ESPN id, blank in master): 5,446, for **15,365 effective (42.5%)**.

| Division/gender | Rows | High | Medium | Unproven (not found) | Blank | Found % | Known in bot | Effective % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 6,700 | 2,179 | 247 | 0 | 4,274 | 36.2 | 2,527 | 73.9 |
| D1 W | 5,346 | 1,906 | 204 | 0 | 3,236 | 39.5 | 2,002 | 76.9 |
| D2 M | 5,077 | 1,281 | 116 | 0 | 3,680 | 27.5 | 379 | 35.0 |
| D2 W | 5,130 | 1,189 | 76 | 0 | 3,865 | 24.7 | 323 | 31.0 |
| D3 M | 7,204 | 1,343 | 116 | 51 | 5,694 | 20.2 | 138 | 22.2 |
| D3 W | 6,659 | 1,154 | 108 | 30 | 5,367 | 18.9 | 77 | 20.1 |
| **Men** | 18,981 | 4,803 | 479 | 51 | 13,648 | 27.8 | 3,044 | 43.9 |
| **Women** | 17,135 | 4,249 | 388 | 30 | 12,468 | 27.1 | 2,402 | 41.1 |
| **All** | 36,116 | 9,052 | 867 | 81 | 26,116 | 27.5 | 5,446 | 42.5 |

Found % is of *every player who has played minutes*, not of listed
standouts, so it is not comparable to the v3 13+ PPG coverage
(2,038/2,110 = 96.6%). Universe: 36,069 observed people, finals through
2026-12-16 (detail: `work/universe-stats.md` in Muse's work folder).

## ≥10 mpg coverage (Nash's 95% denominator)

Joined `work/mpg/mpg.csv` (minutes through 2026-12-16 finals; 146 mpg
unknown excluded from the denominator) to the new master by
name+school+division+gender (36,116/36,116 matched). Effective =
high + medium + known_in_bot_by_id; unproven (79 ≥10 mpg) excluded
from found and effective. Gap = additional finds to reach
ceil(95% × denom). Needs handle = blank rows not known in bot
(unproven reported separately).

| Group | Denom ≥10 mpg | High | Medium | Unproven | Known in bot | Needs handle | Master-found % | Effective % | Gap to 95% eff. | Gap to 95% found |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 4,456 | 1,526 | 195 | 0 | 1,748 | 987 | 38.6 | 77.8 | 765 | 2,513 |
| D1 W | 3,908 | 1,414 | 163 | 0 | 1,518 | 813 | 40.4 | 79.2 | 618 | 2,136 |
| D2 M | 3,249 | 1,098 | 105 | 0 | 252 | 1,794 | 37.0 | 44.8 | 1,632 | 1,884 |
| D2 W | 3,514 | 1,029 | 72 | 0 | 229 | 2,184 | 31.3 | 37.9 | 2,009 | 2,238 |
| D3 M | 4,053 | 1,143 | 89 | 50 | 90 | 2,681 | 30.4 | 32.6 | 2,529 | 2,619 |
| D3 W | 4,272 | 961 | 86 | 29 | 54 | 3,142 | 24.5 | 25.8 | 2,958 | 3,012 |
| **Men** | 11,758 | 3,767 | 389 | 50 | 2,090 | 5,462 | 35.4 | 53.1 | 4,925 | 7,015 |
| **Women** | 11,694 | 3,404 | 321 | 29 | 1,801 | 6,139 | 31.9 | 47.3 | 5,584 | 7,385 |
| **All** | 23,452 | 7,171 | 710 | 79 | 3,891 | 11,601 | 33.6 | 50.2 | 10,508 | 14,399 |

This wave moved the ≥10 mpg effective gap 10,836 → **10,508** (−328
finds were ≥10 mpg, all D3: D3M +161 found, D3W +167; 31 more ≥10 mpg
rows became unproven, which does not count; the other 92 new tier rows
were <10 mpg or mpg-unknown). D1 is closest (77.9% M / 79.2% W
effective, unchanged); D3W is furthest (25.8%, gap 2,958).
Denominator caveats (non-registry cameos, box-sum lower bound, ±1–2%
near-threshold sensitivity) are in `work/mpg/MPG-REPORT.md` (Muse work
folder).

## Queue

- Master blank rows: **26,116** (20,670 excluding known_in_bot_by_id),
  plus 81 unproven candidates to prove or reject.
  Blank = not yet found or not provable, never guessed.
- Pending: `d3-batch14` (257 rows), `d1-queue-batch1.csv`, and the
  ≥10 mpg queue (`work/mpg/mpg-queue-batch2..74.csv`). D3 batches
  28–42 are merged; the D3 queue is otherwise complete.
- Priority: ≥10 mpg players first (11,601 blank + 79 unproven still
  missing), then the rest of the minutes universe; medium-upgrade pass
  at each conference/division completion (upgrade only on a second
  independent school tie).

## List 1 / List 2 (name+school simulation against the index)

- List 1 (658 Dec 16 "none"): **537 ready + 68 check + 0 unproven +
  53 none = 605/658 found** — unchanged. By group ready/check/none:
  D1M 82/5/2, D1W 75/8/2, D2M 93/5/11, D2W 118/14/12, D3M 67/13/10,
  D3W 102/23/16.
- List 2 (11,203 season missing): **3,835 ready, 617 check, 82
  unproven, 6,669 none** (.3: 3,606/598/48/6,951). By group
  ready/check/unproven/none: D1M 839/177/1/389, D1W 856/158/0/402,
  D2M 593/89/0/1,067, D2W 612/65/0/1,166, D3M 448/60/51/1,613,
  D3W 487/68/30/2,032. The sim's 82 unproven vs 81 master unproven
  rows: List 2 carries both Shaun Murphy and Shaun Murphy Jr. (Penn
  State Abington) rows; both resolve to the one master candidate.

## December 16 night, before/after

| Dec 16 | Listed | Ready | Sheet | Check | Unproven | None |
|---|---:|---:|---:|---:|---:|---:|
| Original night | 1,292 | 608 | — | 26 | — | 658 |
| sync-2026-12-18.3 | 1,296 | 1,150 | 0 | 87 | 1 | 58 |
| **sync-2026-12-18.4** | **1,296** | **1,150** | **0** | **87** | **1** | **58** |

`python3 cloud/run_cloud.py --day 2026-12-16`, exit 0, PUBLISH,
problems [] — 233 games, 232 finals, 3 held, 1 waiting, 17 one-sided.
Unchanged: none of this wave's finds were Dec 16-listed players still
missing a handle. Split total/ready/check/unproven/none: D1M
298/287/9/0/2, D1W 264/249/13/0/2, D2M 184/165/9/0/10, D2W
207/171/18/0/18, D3M 154/130/14/0/10, D3W 189/148/24/1/16; men
636=582/32/0/22, women 660=568/55/1/36.

## Import integrity (this checkpoint)

- `python3 cloud/import_master.py ../work/master-handles.csv --apply
  --espn-seen ../work/espn_byathlete.csv --ncaa-seen
  ../work/ncaa_box_players.csv --report-json docs/import-report.json`;
  filter on confidence, never status. Placed **9,953 of 10,000**
  found+unproven rows on boards (168,314 seen); 47 unplaced (2 new:
  Ian Piper, UMass Boston, `617.ian`, name on no board but reachable by
  name+school; Camden DiChaiara, UMass Dartmouth, the misspelled
  variant row — `camdichiara2` is placed under Camden DiChiara),
  including 1 invalid handle — Kareem Thomas, Seton Hall,
  `reemthomas_.` — not imported, not guessed. All 81 unproven placed
  as `u`.
- **Importer fix (idempotence):** the first import of this master was
  not byte-identical on re-run. DJ Brown (VTSU Castleton, d3-39) made
  `djbrown_12` unproven-only, so the sweep demoted the old review entry
  for DJ Brown (Sacred Heart, board key M:5455081) from `r` to `u`
  *after* the merge had kept it over the master medium `brownie64d`;
  only a second run replaced it. `cloud/import_master.py` now runs a
  pre-merge demotion sweep (unproven-only → `u`, medium-only ready →
  `r`; sheet entries are not pre-swept, so a medium row still replaces
  them in names), landing the converged state in one run: Sacred Heart
  key = `brownie64d` check-first, Castleton = `djbrown_12` (unproven).
- Index vs .3: handles 16,516 → **17,045** (l 15,884 / r 1,044 / c 11 /
  u 106), names 13,764 → **14,253** (l 12,884 / r 1,279 / u 90), ask
  872 → **946** (+74 = 41 medium + 33 unproven); 1 replaced (above),
  6 conflicts kept existing (all master medium vs existing review
  handle, both check-first), no medium landed ready, 0 keys dropped.
- Idempotent: second import over the same master reported
  17,045 → 17,045, 0 replaced, byte-identical `handles.json`
  (md5 `085c4337451545338d762c04a7fedf90` both runs).
- Reachability by master name+school: 9,049 high return ready, 867
  medium return check, 81 unproven return unproven, 1 high returns
  check (Carson Jones, Oklahoma Christian — ambiguous school), 2 high
  return nothing (Kareem Thomas invalid handle; Jaymar Montanez,
  P.R.-Rio Piedras — unplaced).
- 4 master handles are on `retired_handles.json` (`capri_hsims`,
  `itsjaelynlee`, `neeg7._`, `parisrenee__`); kept, master is newer.
- Tests: bot **113 pass**, product **26 pass**, business **25 pass**
  (164 total).

## Honest remaining

- ≥10 mpg gap to 95% effective: **10,508** (D1M 765, D1W 618, D2M
  1,632, D2W 2,009, D3M 2,529, D3W 2,958). 95% in every
  division/gender is not close; D2/D3 need most of their remaining
  ≥10 mpg queue found.
- 26,116 master rows blank, concentrated in D3 (11,061), plus 81
  unproven to prove/reject.
- Open items: invalid `reemthomas_.`; Jaymar Montanez unreachable by
  name+school; 6 medium-vs-review conflicts; 4 retired-list handles
  kept; school-box 6-site exception decision; business price source of
  truth ($50/$30 brand vs $70 template); PC `build_bundle.py` must not
  run over the master-imported index until PC sheet/database catch up;
  repo single-file master is stale — reconstruct from split parts.
- This snapshot is local only; `PUSH-MANIFEST.md` is ready and the push
  needs Nash's Allow tap per chunk.

## Refresh at packaging

```
python3 work/build_master.py
cd recruithoops-bot
python3 cloud/import_master.py ../work/master-handles.csv --apply --espn-seen ../work/espn_byathlete.csv --ncaa-seen ../work/ncaa_box_players.csv --report-json ../work/import-report.json
python3 cloud/coverage.py --sheet ../work/master-handles.csv
python3 -m unittest discover -s tests
(cd ../work/product && python3 -m unittest test_handle_index)
(cd ../work/business && python3 -m unittest discover)
python3 cloud/run_cloud.py --day 2026-12-16 --out ../work/dec16.html
```

Then update: master high/medium/unproven/blank by division/gender
(found = high+medium only, unproven separate), ≥10 mpg table (join
`work/mpg/mpg.csv`), List 1/2 counts, Dec 16 totals, and the date.
Verify applied counts per filled batch — watch for `handle`/`evidence`
alias columns, ` (unproven)` label suffixes, batches still being
written by searchers (freeze, then do not rebuild), and re-applied
identical rows (file tier count ≠ master delta).
