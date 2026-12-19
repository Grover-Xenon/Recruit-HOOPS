# RecruitHoops coverage (sync-2026-12-18.9)

11,641 found (10,762H/879M), 86 unproven, 24,389 blank. ≥10mpg gap 9,014: D1M 86.29% (389), D1W 90.76% (166), D2M 52.82% (1,371), D2W 44.54% (1,774), D3M 34.32% (2,460), D3W 28.14% (2,857). 165 tests.

---
## Previous

# RecruitHoops coverage (sync-2026-12-18.8)

11,485 found (10,557H/928M), 85 unproven, 24,546 blank. ≥10mpg gap 9,161: D1M 85.93% (405), D1W 90.02% (195), D2M 51.28% (1,421), D2W 44.02% (1,792), D3M 34.07% (2,470), D3W 27.57% (2,881). 165 tests.

---
## Previous

# RecruitHoops handle coverage report (sync-2026-12-18.7)

Master 36,116: **11,296 found** (10,343H/953M), 85 unproven, 24,735
blank. ≥10mpg effective 55.26%, gap **9,321**: D1M 85.70% (415),
D1W 87.72% (285), D2M 50.05% (1,461), D2W 43.77% (1,801),
D3M 33.90% (2,477), D3W 27.48% (2,885). 165 tests, audit clean.

---
## Previous (.6) report

# RecruitHoops handle coverage report (sync-2026-12-18.6)

Master 36,116 rows: **11,113 found** (10,176 high / 937 medium),
83 unproven (never counted), 24,920 blank. ≥10 mpg (23,452 players)
effective-known 54.67%, gap to 95% = **9,459**: D1M 84.52% (gap 468),
D1W 86.03% (351), D2M 49.83% (1,468), D2W 43.43% (1,813),
D3M 33.90% (2,477), D3W 27.48% (2,885). Audit clean (0 bad
URLs/handles), import applied, 165 tests pass, Dec 16 sim
537/67/54. D1-first caption-mining continues with 10 paced
searchers; accuracy tiers unchanged.

---
## Previous (.5) report

# RecruitHoops handle coverage report (sync-2026-12-18.5)

**Status: LOCAL ONLY, not pushed. sync-2026-12-18.5 is assembled on top of
sync-2026-12-18.4 (itself never pushed) with `PUSH-MANIFEST.md` ready for a
3-chunk push (core/docs, then master part1, then master part2, byte-exact
split, see `data/MASTER-SPLIT-NOTE.md`); xlsx excluded from GitHub (binary),
CSV canonical.** Numbers are from the 2026-12-18 ~11:46 EST freeze:
`build_master.py` merge of the recheck wave (below), then
`import_master.py --apply` (twice, byte-identical), 164 tests (113 bot +
26 product + 25 business), Dec 16 `run_cloud` sim, and the ≥10 mpg join
against `work/mpg/mpg.csv`. No searching, no Instagram calls in this
integration.

## This wave (vs sync-2026-12-18.4)

Per-source counts verified against the files before building (every
name+school+division+gender key matched an existing master row; no
duplicate keys within or across files; no invalid handles):

| Source | Rows | Searched | Tier rows | High | Medium | Unproven | Master change |
|---|---:|---:|---:|---:|---:|---:|---|
| recheck-d1mpg1-filled | 300 | 300 | 37 | 22 | 5 | 10 | 21 blank→high, 5 blank→medium, 10 blank→unproven, 1 identical high (Ryan Beasley, Washington, `rybeazz`) |
| recheck-d2mpg1-filled | 300 | 300 | 165 | 163 | 2 | 0 | 163 blank→high, 2 blank→medium; +1 correction blank (below) |
| recheck-d3mpg1-filled | 300 | 125 | 43 | 42 | 1 | 0 | 37 blank→high, 1 blank→medium, 5 unproven→high; 175 pending rows untouched |
| **Total** | **900** | **725** | **245** | **227** | **8** | **10** | **246 rows changed** |

`recheck-d2mpg2-filled` (130/300 searched, stopped on a 429) was **not**
merged: `build_master.py` now globs `recheck-*-filled.csv` last but holds
that stem in `RECHECK_HOLD` until a later checkpoint removes it.

Master delta vs .4 is **+233 found** (9,919 → 10,152: high +226, medium
+7 net) plus unproven +5 net (81 → 86), blank −238. The 5 unproven→high
upgrades replaced wrong candidates with evidenced handles (James Foster
`bagfamj`, DJ Jackson `chosen1.dj`, Jamar Ingram `marsoswift`, Christian
Watson `thechristianwatson`, Drew Brown `drewbrown2118`); build conflicts
are 34 (29 pre-existing + these 5, higher tier wins). Shared handles: 47
(was 45; new `5boogg` RJ Nance Jr. Portland name variants and
`jdayoungin_` Odis Carter Jr. school-name variants, same people). One
unproven candidate (`josh.smith07`, Josh Smith, Southern Indiana) names
the same handle as another Josh Smith's medium — candidate only, listed
"(unproven)", never DM without proof. Three searched-blank D3 rows keep
their prior unproven candidates (blank search does not clear a candidate);
175 pending D3 rows (incl. 11 unproven) are untouched.

**Imani Johnson correction.** `@imaniimoneaa` was a medium for Imani
Johnson, Salem (WV); recheck-d2mpg1 found the official Apprentice School
gameday post tagging it for Apprentice's Imani Johnson #5 — a different
person. Master now: Apprentice high, Salem (WV) blank
(`source_batch=recheck-d2mpg1-correction`, status `needs_handle`, not
counted known/effective). `cloud/import_master.py` now reads such blank
`-correction` rows and wrong-marks the named handle `x` on that player's
board/name entries **before** any sweep — without this, the stale Salem
check-first entries would have swept up to ready because the handle is
now high for its real owner. Salem entries are `x` (none), Apprentice is
ready by name+school, and the handle left the ask list.

## Master: everyone who has played minutes

36,116 master rows (`data/master-handles.csv`, 5,558,240 bytes, md5
`2742555ac02731723da6c749c063d9ae`, shipped split part1+part2 byte-exact):
**9,278 high, 874 medium, 86 unproven, 25,878 blank**
(found = high+medium = 10,152 = 28.1%; was 9,052 / 867 / 81 / 26,116).
Effective-known adds `known_in_bot_by_id` rows (handle in the bot index
by ESPN id, blank in master): 5,446, for **15,598 effective (43.2%)**.

| Division/gender | Rows | High | Medium | Unproven (not found) | Blank | Found % | Known in bot | Effective % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 6,700 | 2,192 | 250 | 7 | 4,251 | 36.5 | 2,527 | 74.2 |
| D1 W | 5,346 | 1,914 | 206 | 3 | 3,223 | 39.7 | 2,002 | 77.1 |
| D2 M | 5,077 | 1,366 | 117 | 0 | 3,594 | 29.2 | 379 | 36.7 |
| D2 W | 5,130 | 1,267 | 76 | 0 | 3,787 | 26.2 | 323 | 32.5 |
| D3 M | 7,204 | 1,385 | 117 | 46 | 5,656 | 20.9 | 138 | 22.8 |
| D3 W | 6,659 | 1,154 | 108 | 30 | 5,367 | 18.9 | 77 | 20.1 |
| **Men** | 18,981 | 4,943 | 484 | 53 | 13,501 | 28.6 | 3,044 | 44.6 |
| **Women** | 17,135 | 4,335 | 390 | 33 | 12,377 | 27.6 | 2,402 | 41.6 |
| **All** | 36,116 | 9,278 | 874 | 86 | 25,878 | 28.1 | 5,446 | 43.2 |

Found % is of *every player who has played minutes*, not of listed
standouts, so it is not comparable to the v3 13+ PPG coverage
(2,038/2,110 = 96.6%). Universe: 36,069 observed people, finals through
2026-12-16 (detail: `work/universe-stats.md` in Muse's work folder).

## ≥10 mpg coverage (Nash's 95% denominator)

Joined `work/mpg/mpg.csv` (minutes through 2026-12-16 finals; 146 mpg
unknown excluded from the denominator) to the new master by
name+school+division+gender (36,116/36,116 matched). Effective =
high + medium + known_in_bot_by_id; unproven (84 ≥10 mpg) excluded
from found and effective. Gap = additional finds to reach
ceil(95% × denom). Needs handle = blank rows not known in bot
(unproven reported separately).

| Group | Denom ≥10 mpg | High | Medium | Unproven | Known in bot | Needs handle | Master-found % | Effective % | Gap to 95% eff. | Gap to 95% found |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 4,456 | 1,539 | 198 | 7 | 1,748 | 964 | 39.0 | 78.2 | 749 | 2,497 |
| D1 W | 3,908 | 1,422 | 165 | 3 | 1,518 | 800 | 40.6 | 79.5 | 608 | 2,126 |
| D2 M | 3,249 | 1,183 | 106 | 0 | 252 | 1,708 | 39.7 | 47.4 | 1,546 | 1,798 |
| D2 W | 3,514 | 1,107 | 72 | 0 | 229 | 2,106 | 33.5 | 40.1 | 1,931 | 2,160 |
| D3 M | 4,053 | 1,185 | 90 | 45 | 90 | 2,643 | 31.5 | 33.7 | 2,486 | 2,576 |
| D3 W | 4,272 | 961 | 86 | 29 | 54 | 3,142 | 24.5 | 25.8 | 2,958 | 3,012 |
| **Men** | 11,758 | 3,907 | 394 | 52 | 2,090 | 5,315 | 36.6 | 54.4 | 4,780 | 6,870 |
| **Women** | 11,694 | 3,490 | 323 | 32 | 1,801 | 6,048 | 32.6 | 48.0 | 5,496 | 7,297 |
| **All** | 23,452 | 7,397 | 717 | 84 | 3,891 | 11,363 | 34.6 | 51.2 | 10,275 | 14,166 |

All 233 net new found are ≥10 mpg players (the recheck wave targeted
them), so the ≥10 mpg effective gap moved 10,508 → **10,275**. D1 is
closest (78.2% M / 79.5% W effective); D3W is furthest (25.8%, gap
2,958, unchanged — the partial D3 recheck covered men only so far).
Denominator caveats (non-registry cameos, box-sum lower bound, ±1–2%
near-threshold sensitivity) are in `work/mpg/MPG-REPORT.md` (Muse work
folder).

## Queue

- Master blank rows: **25,878** (20,432 excluding known_in_bot_by_id),
  plus 86 unproven candidates to prove or reject.
  Blank = not yet found or not provable, never guessed.
- Partial: `recheck-d3mpg1` (175 pending), `recheck-d2mpg2` (170
  pending, held — remove from `RECHECK_HOLD` in `tools/build_master.py`
  to merge), `d3-batch14` (257 pending). Pending: `d1-queue-batch1.csv`
  and the ≥10 mpg queue (`work/mpg/mpg-queue-batch2..74.csv`).
- Priority: ≥10 mpg players first (11,363 blank + 84 unproven still
  missing), then the rest of the minutes universe; medium-upgrade pass
  at each conference/division completion (upgrade only on a second
  independent school tie).

## List 1 / List 2 (name+school simulation against the index)

- List 1 (658 Dec 16 "none"): **537 ready + 67 check + 0 unproven +
  54 none = 604/658 found** (.4: 605; Imani Johnson, Salem (WV), moved
  check→none when her wrong medium was blanked). By group
  ready/check/none: D1M 82/5/2, D1W 75/8/2, D2M 93/5/11, D2W 118/13/13,
  D3M 67/13/10, D3W 102/23/16.
- List 2 (11,203 season missing): **4,061 ready, 623 check, 86
  unproven, 6,433 none** (.4: 3,835/617/82/6,669). By group
  ready/check/unproven/none: D1M 851/179/8/368, D1W 865/161/2/388,
  D2M 679/89/0/981, D2W 688/65/0/1,090, D3M 490/61/46/1,575,
  D3W 488/68/30/2,031. The 1 none coded `x` is Imani Johnson, Salem (WV).

## December 16 night, before/after

| Dec 16 | Listed | Ready | Sheet | Check | Unproven | None |
|---|---:|---:|---:|---:|---:|---:|
| Original night | 1,292 | 608 | — | 26 | — | 658 |
| sync-2026-12-18.4 | 1,296 | 1,150 | 0 | 87 | 1 | 58 |
| **sync-2026-12-18.5** | **1,296** | **1,152** | **0** | **84** | **2** | **58** |

`python3 cloud/run_cloud.py --day 2026-12-16`, exit 0, PUBLISH,
problems [] — 233 games, 232 finals, 3 held, 1 waiting, 17 one-sided.
Split total/ready/check/unproven/none: D1M 298/287/8/1/2, D1W
264/249/13/0/2, D2M 184/165/9/0/10, D2W 207/173/16/0/18, D3M
154/130/14/0/10, D3W 189/148/24/1/16; men 636=582/31/1/22, women
660=570/53/1/36. Exactly four listed players changed state: Elizabeth
Wynn (Georgia College) check→ready (`elizabethl.wynn` replaces
`elizabethwynn25`), Harmony Sullivan (Carson-Newman) none→ready
(`sullivan.harmony`), Imani Johnson (Salem (WV)) check→none (wrong
handle blanked), Josh Smith (Southern Indiana) check→unproven
(`josh.smith07` is now a name-only candidate for him).

## Import integrity (this checkpoint)

- `python3 cloud/import_master.py ../work/master-handles.csv --apply
  --espn-seen ../work/espn_byathlete.csv --ncaa-seen
  ../work/ncaa_box_players.csv --report-json docs/import-report.json`;
  filter on confidence, never status. Placed **10,189 of 10,238**
  found+unproven rows on boards (168,314 seen); 49 unplaced (44 high,
  4 medium, 1 unproven), including 1 invalid handle — Kareem Thomas,
  Seton Hall, `reemthomas_.` — not imported, not guessed. 85 of 86
  unproven placed as `u`.
- **Importer fix (corrections):** blank master rows from a
  `-correction` source naming `@handle blanked` now wrong-mark that
  handle `x` on the player's board/name entries before the demotion
  sweep and merge (see Imani Johnson above; 2 entries blanked, second
  run 0). Human-confirmed entries are never overridden.
- Index vs .4: handles 17,045 → **17,324** (l 16,157 / r 1,045 / c 11 /
  u 110 / x 1), names 14,253 → **14,542** (l 13,148 / r 1,290 / u 103 /
  x 1), ask 946 → **962** (+17 medium/unproven, −1 `imaniimoneaa` now
  high); 12 replaced (5 unproven→high upgrades, Brandon Mann and
  Elizabeth Wynn high-over-review, in handles+names), 6 conflicts kept
  existing (all master medium vs existing review handle, both
  check-first), no medium landed ready, 0 keys dropped.
- Idempotent: second import over the same master reported
  17,324 → 17,324, 0 corrections, 0 replaced, byte-identical
  `handles.json` (md5 `6238138d5359f29dda5e01a73860acdc` both runs).
- Reachability by master name+school: 9,275 high return ready, 874
  medium return check, 85 unproven return unproven, 1 high returns
  check (Carson Jones, Oklahoma Christian — ambiguous school), 1
  unproven returns check (Emily Cooper, Missouri State — pre-existing
  medium `emcooper_22` stands over candidate `emily.cooper4`), 2 high
  return nothing (Kareem Thomas invalid handle; Jaymar Montanez,
  P.R.-Rio Piedras — unplaced).
- 5 master handles are on `retired_handles.json` (`capri_hsims`,
  `itsjaelynlee`, `neeg7._`, `parisrenee__`, `thechristianwatson`);
  kept, master is newer.
- Tests: bot **113 pass**, product **26 pass**, business **25 pass**
  (164 total; importer correction cases added inside existing tests).

## Honest remaining

- ≥10 mpg gap to 95% effective: **10,275** (D1M 749, D1W 608, D2M
  1,546, D2W 1,931, D3M 2,486, D3W 2,958). 95% in every
  division/gender is not close; D2/D3 need most of their remaining
  ≥10 mpg queue found.
- 25,878 master rows blank, concentrated in D3 (11,023), plus 86
  unproven to prove/reject.
- Open items: invalid `reemthomas_.`; Jaymar Montanez unreachable by
  name+school; 6 medium-vs-review conflicts; 5 retired-list handles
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
written by searchers (freeze, then do not rebuild; hold partials in
`RECHECK_HOLD`), re-applied identical rows (file tier count ≠ master
delta), and `-correction` blank rows (wrong handle must land `x` in
the index, never swept ready).
