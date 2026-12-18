# RecruitHoops handle coverage report (sync-2026-12-18.2)

**Status: search still running; sync-2026-12-18.2 pushed to
`Grover-Xenon/Recruit-HOOPS` main in chunks on top of sync-2026-12-18.1
(head `6e9d3938663a35f1b70ef3824465e69b89bffc94`) — core/product/business/docs,
then master part1, then master part2 (byte-exact split, see
`data/MASTER-SPLIT-NOTE.md`); xlsx excluded from GitHub (binary), CSV canonical.**
Numbers are from the 2026-12-18 ~02:17 EST freeze: `build_master.py` merge of
all filled batches on disk through d3-batch19, then `import_master.py --apply`
(twice, byte-identical), 164 tests (113 bot + 26 product + 25 business),
Dec 16 `run_cloud` sim, and the ≥10 mpg join against `work/mpg/mpg.csv`.
d3-batch20 was in progress at the freeze and is excluded; rows landing after
the freeze are not in these numbers. No searching, no Instagram calls in this
integration.

## This wave (vs sync-2026-12-18.1)

Per-source applied counts verified against the files (alias lesson:
`handle`/`evidence` columns and confidence `blank` are normalized; a
`possible_handle` without `confidence=unproven` is never promoted;
`build_master.py` now also strips a trailing ` (unproven)` label searchers
append to candidate handles — 3 d3-batch19 candidates were invalid without it):

| Source | Rows | Applied (file total) | High | Medium | Unproven | Pending rows |
|---|---:|---:|---:|---:|---:|---:|
| d3-batch13-filled (completion) | 300 | 87 (+38 vs .1) | 86 | 1 | 0 | 0 |
| d3-batch14-filled | 300 | 41 (unchanged) | 31 | 10 | 0 | 257 (partial) |
| d3-batch15-filled | 300 | 55 | 46 | 1 | 8 | 0 |
| d3-batch16-filled | 300 | 77 | 66 | 10 | 1 | 0 |
| d3-batch17-filled | 300 | 40 | 39 | 0 | 1 | 0 |
| d3-batch18-filled | 300 | 113 | 99 | 12 | 2 | 0 |
| d3-batch19-filled | 300 | 41 | 37 | 1 | 3 | 0 |
| **New vs .1** | | **364** | **325** | **24** | **15** | |

Master delta vs .1 is **+349 found** (8,793 → 9,142) plus 15 unproven:
every transition was blank → high (325), medium (24), or unproven (15);
no demotions, no same-confidence handle changes, no conflicts from the new
sources. This is the first snapshot with unproven rows in the master/index:
15 candidates (5 D3M, 10 D3W, all ≥10 mpg), listed "(unproven)", excluded
from found/coverage, never ready, never DM without human proof.

## Product + business added

- `product/handle_index.py` + `product/test_handle_index.py` (26 tests):
  O(1) player↔handle index, pattern index, ranked candidate leads
  (`lead_only=True`, never evidence), `classify_tier()` evidence rules.
  Stdlib only. Overview: `docs/PRODUCT-README.md`.
- `business/` (25 tests): `BUSINESS-AUTOMATION.md` design,
  `outreach_queue.py` (draft queue; a person sends every DM/email,
  auto-replies OFF, unproven/blank never drafted, medium check-first,
  opt-outs permanent, max 2 cold touches/season, daily cap config),
  `dashboard.py`, `templates/`, `examples/`. Nothing in `business/` sends
  anything. Price source of truth still needs Nash: brand guide Game
  Feature $50 / Write-Up $30 vs bot template $70.
- `CLAUDE-ULTRACODE-PROMPT.txt` replaced by v2 (standalone, current
  numbers) with the business-automation section merged in.

## Master: everyone who has played minutes

36,116 master rows (`data/master-handles.csv`, 5,307,888 bytes, md5
`ed41c3cd6347fa1e205a84b73188acad`, shipped split part1+part2 byte-exact):
**8,351 high, 791 medium, 15 unproven, 26,959 blank**
(found = high+medium = 9,142 = 25.3%; was 8,026 / 767 / 0 / 27,323).
Effective-known adds `known_in_bot_by_id` rows (handle in the bot index
by ESPN id, blank in master): 5,446, for **14,588 effective (40.4%)**.

| Division/gender | Rows | High | Medium | Unproven (not found) | Blank | Found % | Known in bot | Effective % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 6,700 | 2,176 | 247 | 0 | 4,277 | 36.2 | 2,527 | 73.9 |
| D1 W | 5,346 | 1,898 | 203 | 0 | 3,245 | 39.3 | 2,002 | 76.8 |
| D2 M | 5,077 | 1,276 | 114 | 0 | 3,687 | 27.4 | 379 | 34.8 |
| D2 W | 5,130 | 1,185 | 74 | 0 | 3,871 | 24.5 | 323 | 30.8 |
| D3 M | 7,204 | 1,005 | 78 | 5 | 6,116 | 15.0 | 138 | 16.9 |
| D3 W | 6,659 | 811 | 75 | 10 | 5,763 | 13.3 | 77 | 14.5 |
| **Men** | 18,981 | 4,457 | 439 | 5 | 14,080 | 25.8 | 3,044 | 41.8 |
| **Women** | 17,135 | 3,894 | 352 | 10 | 12,879 | 24.8 | 2,402 | 38.8 |
| **All** | 36,116 | 8,351 | 791 | 15 | 26,959 | 25.3 | 5,446 | 40.4 |

Found % is of *every player who has played minutes*, not of listed
standouts, so it is not comparable to the v3 13+ PPG coverage
(2,038/2,110 = 96.6%). Universe: 36,069 observed people, finals through
2026-12-16 (detail: `work/universe-stats.md` in Muse's work folder).

## ≥10 mpg coverage (Nash's 95% denominator)

Joined `work/mpg/mpg.csv` (minutes through 2026-12-16 finals; 146 mpg
unknown excluded from the denominator) to the new master by
name+school+division+gender (36,116/36,116 matched). Effective =
high + medium + known_in_bot_by_id; unproven (15) excluded from found
and effective. Gap = additional finds to reach ceil(95% × denom).
Needs handle = blank rows not known in bot (unproven reported separately).

| Group | Denom ≥10 mpg | High | Medium | Unproven | Known in bot | Needs handle | Master-found % | Effective % | Gap to 95% eff. | Gap to 95% found |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 M | 4,456 | 1,523 | 195 | 0 | 1,748 | 990 | 38.5 | 77.8 | 768 | 2,516 |
| D1 W | 3,908 | 1,406 | 162 | 0 | 1,518 | 822 | 40.1 | 79.0 | 627 | 2,145 |
| D2 M | 3,249 | 1,093 | 103 | 0 | 252 | 1,801 | 36.8 | 44.6 | 1,639 | 1,891 |
| D2 W | 3,514 | 1,025 | 70 | 0 | 229 | 2,190 | 31.2 | 37.7 | 2,015 | 2,244 |
| D3 M | 4,053 | 902 | 63 | 5 | 90 | 2,993 | 23.8 | 26.0 | 2,796 | 2,886 |
| D3 W | 4,272 | 694 | 66 | 10 | 54 | 3,448 | 17.8 | 19.1 | 3,245 | 3,299 |
| **Men** | 11,758 | 3,518 | 361 | 5 | 2,090 | 5,784 | 33.0 | 50.8 | 5,202 | 7,292 |
| **Women** | 11,694 | 3,125 | 298 | 10 | 1,801 | 6,460 | 29.3 | 44.7 | 5,886 | 7,687 |
| **All** | 23,452 | 6,643 | 659 | 15 | 3,891 | 12,244 | 31.1 | 47.7 | 11,087 | 14,978 |

This wave moved the ≥10 mpg effective gap 11,305 → **11,087** (−218 finds
were ≥10 mpg; 15 unproven are also ≥10 mpg but do not count; the other
131 applied were <10 mpg or mpg-unknown). D1 is closest
(77.8% M / 79.0% W effective); D3W is furthest (19.1%, gap 3,245).
Denominator caveats (non-registry cameos, box-sum lower bound, ±1–2%
near-threshold sensitivity) are in `work/mpg/MPG-REPORT.md` (Muse work folder).

## Queue

- Master blank rows: **26,959** (21,513 excluding known_in_bot_by_id),
  plus 15 unproven candidates to prove or reject.
  Blank = not yet found or not provable, never guessed.
- Pending: `d3-batch14` (257 rows), `d3-batch20` (in progress at freeze),
  `d3-batch21.csv` … `d3-batch42.csv`, `d1-queue-batch1.csv`,
  and the ≥10 mpg queue (`work/mpg/mpg-queue-batch2..74.csv`).
- Priority: ≥10 mpg players first (12,244 blank + 15 unproven still
  missing), then the rest of the minutes universe; medium-upgrade pass
  at each conference/division completion (upgrade only on a second
  independent school tie).

## List 1 / List 2 (name+school simulation against the index)

- List 1 (658 Dec 16 "none"): **536 ready + 68 check + 0 unproven +
  54 none = 604/658 found** — unchanged. By group ready/check/none:
  D1M 82/5/2, D1W 74/8/3, D2M 93/5/11, D2W 118/14/12, D3M 67/13/10,
  D3W 102/23/16.
- List 2 (11,203 season missing): **3,430 ready, 579 check, 15 unproven,
  7,179 none** (.1: 3,280 / 571 / 0 / 7,352). By group
  ready/check/unproven/none: D1M 835/176/0/395, D1W 847/158/0/411,
  D2M 588/88/0/1,073, D2W 608/63/0/1,172, D3M 271/40/5/1,856,
  D3W 281/54/10/2,272.

## December 16 night, before/after

| Dec 16 | Listed | Ready | Sheet | Check | Unproven | None |
|---|---:|---:|---:|---:|---:|---:|
| Original night | 1,292 | 608 | — | 26 | — | 658 |
| sync-2026-12-18.1 | 1,296 | 1,149 | 0 | 88 | 0 | 59 |
| **sync-2026-12-18.2** | **1,296** | **1,149** | **0** | **88** | **0** | **59** |

`python3 cloud/run_cloud.py --day 2026-12-16`, exit 0, PUBLISH,
problems [] — 233 games, 232 finals, 3 held, 1 waiting, 17 one-sided.
Unchanged: none of this wave's finds were Dec 16-listed players still
missing a handle. Split total/ready/check/unproven/none: D1M
298/287/9/0/2, D1W 264/248/13/0/3, D2M 184/165/9/0/10, D2W
207/171/18/0/18, D3M 154/130/14/0/10, D3W 189/148/25/0/16; men
636=582/32/0/22, women 660=567/56/0/37.

## Import integrity (this checkpoint)

- `python3 cloud/import_master.py ../work/master-handles.csv --apply
  --espn-seen ../work/espn_byathlete.csv --ncaa-seen
  ../work/ncaa_box_players.csv --report-json docs/import-report.json`;
  filter on confidence, never status. Placed **9,112 of 9,157**
  found+unproven rows on boards (168,314 seen); 45 unplaced, including
  1 invalid handle — Kareem Thomas, Seton Hall, `reemthomas_.` — not
  imported, not guessed. All 15 unproven placed as `u`.
- Index vs .1: handles 15,551 → **15,983** (l 15,005 / r 949 / c 11 /
  u 18), names 12,943 → **13,337** (l 12,128 / r 1,193 / u 16), ask
  765 → **804**; 0 replaced, 7 conflicts kept existing (all master
  medium vs existing review handle, both check-first), no medium landed
  ready, 0 keys dropped.
- Idempotent: second import over the same master reported
  15,983 → 15,983, 0 replaced, byte-identical `handles.json`
  (md5 `1e366733ad7620c7f79be3a52da49b35` both runs).
- Reachability by master name+school: 8,348 high return ready, 791
  medium return check, 15 unproven return unproven, 1 high returns
  check (Carson Jones, Oklahoma Christian — ambiguous school), 2 high
  return nothing (Kareem Thomas invalid handle; Jaymar Montanez,
  P.R.-Rio Piedras — unplaced).
- 4 master handles are on `retired_handles.json` (`capri_hsims`,
  `itsjaelynlee`, `neeg7._`, `parisrenee__`); kept, master is newer.
- Tests: bot **113 pass**, product **26 pass**, business **25 pass**
  (164 total).

## Honest remaining

- ≥10 mpg gap to 95% effective: **11,087** (D1M 768, D1W 627, D2M 1,639,
  D2W 2,015, D3M 2,796, D3W 3,245). 95% in every division/gender is
  not close; D2/D3 need most of their remaining ≥10 mpg queue found.
- 26,959 master rows blank, concentrated in D3 (11,879), plus 15
  unproven to prove/reject.
- Open items: invalid `reemthomas_.`; Jaymar Montanez unreachable by
  name+school; 7 medium-vs-review conflicts; 4 retired-list handles
  kept; school-box 6-site exception decision; business price source of
  truth ($50/$30 brand vs $70 template); PC `build_bundle.py` must not
  run over the master-imported index until PC sheet/database catch up;
  repo single-file master is stale — reconstruct from split parts.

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
alias columns, ` (unproven)` label suffixes, and batches still being
written by searchers (freeze, then do not rebuild).
