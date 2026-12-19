# Changelog — RecruitHoops sync package

## sync-2026-12-18.11 — LOCAL pending Allow

11,897 found (11,166H/731M/87U/24,132 blank). Gap 8,793 (D1 539). 165 tests.


## sync-2026-12-18.10 — 2026-12-18 (LOCAL, push pending Allow)

Master **11,750 found** (10,937H/813M/85U/24,281 blank). ≥10mpg gap 8,906 (D1 547). 165 tests, audit clean.


## sync-2026-12-18.9 — 2026-12-18

Master **11,641 found** (10,762H/879M/86U/24,389 blank). ≥10mpg gap 9,014 (D1 555; D1W 90.76%). Supersedes local-only .8. 165 tests, audit clean.


## sync-2026-12-18.8 — 2026-12-18

Master **11,485 found** (10,557H/928M/85U/24,546 blank), +189 vs .7. ≥10mpg gap 9,161 (D1 600; D1W 90.02%). D1 medium-upgrade 39/50 high incl. 14 corrections. 165 tests, audit clean.


## sync-2026-12-18.7 — 2026-12-18 (10-searcher caption wave)

Master **11,296 found** (10,343 high / 953 medium / 85 unproven /
24,735 blank), +183 vs .6. ≥10 mpg effective 55.26%, gap 9,321
(D1M 415, D1W 285, D2M 1,461, D2W 1,801, D3M 2,477, D3W 2,885).
Pace ~240 finds/hr. Audit 0 bad URLs, import applied, 165 tests
pass. D1-first caption-mining continues, accuracy tiers unchanged.


## sync-2026-12-18.6 — 2026-12-18 (caption-mining wave checkpoint)

Master 36,116 rows = **10,176 high / 937 medium / 83 unproven /
24,920 blank** (found 11,113; was 10,152 at .5, +961). ≥10 mpg
effective 54.67%, gap to 95% = 9,459 (D1M 468, D1W 351, D2M 1,468,
D2W 1,813, D3M 2,477, D3W 2,885). Caption/tag/co-author mining of
official posts is the winning channel (D1 slices 22–72%); fresh D1
queues 30–36%; bulk roster/NIL killed (~1.8%). Audit: 0 bad
URLs/handles, unproven handle-blank, 52 shared handles (mostly
same-person variants), 37 logged conflicts. Import applied, Dec 16
sim 537 ready/67 check/54 none, **165 tests pass** (114 bot + 26
product + 25 business). 10 paced searchers continuing D1-first;
zero instagram-cli/approval calls; human taps Send; medium/unproven
never queued until human-cleared.


## sync-2026-12-18.5 — 2026-12-18 (recheck checkpoint, LOCAL ONLY — not pushed)

Checkpoint merge of `recheck-d1mpg1-filled.csv` (300 searched),
`recheck-d2mpg1-filled.csv` (300 searched), and
`recheck-d3mpg1-filled.csv` (**partial: 125/300 searched, 175 pending**)
on top of sync-2026-12-18.4 (itself local-only, never pushed).
**Local only: not pushed.** `PUSH-MANIFEST.md` lists the 3 chunks ready
for Nash's Allow taps (core/docs, then master part1, then master part2),
superseding the .4 manifest. No searching, no Instagram calls in this
integration. `recheck-d2mpg2-filled` (130/300, stopped on 429) is held
out in `build_master.py` `RECHECK_HOLD`.

### Changed
- Master 36,116 rows = **9,278 high / 874 medium / 86 unproven /
  25,878 blank** (found 10,152 = 28.1%; was 9,052/867/81/26,116).
  Yield vs .4: 245 tier rows in the files (227 high, 8 medium,
  10 unproven), 246 master rows changed, found +233 (high +226,
  medium +7 net), unproven +5 net, blank −238; 1 identical high
  re-applied (Ryan Beasley `rybeazz`), 5 unproven→high upgrades with
  new evidenced handles, no missing keys. Per file tier rows:
  recheck-d1mpg1 = 37, recheck-d2mpg1 = 165, recheck-d3mpg1 = 43
  (file totals verified before building).
- **Imani Johnson conflict fixed:** `@imaniimoneaa` is high for
  Apprentice (official Apprentice tag, recheck-d2mpg1); the wrong
  Salem (WV) medium is blanked in the master
  (`recheck-d2mpg1-correction`, `needs_handle`) and wrong-marked `x`
  in the bot index, so it can never be DM'd for Salem.
- `tools/build_master.py`: globs `recheck-*-filled.csv` last (latest
  search wins) with `RECHECK_HOLD` for partials
  (`recheck-d2mpg2-filled` held); guarded Imani correction; correction
  rows stay `needs_handle` (never counted known/effective).
- `cloud/import_master.py`: corrections. A blank master row from a
  `-correction` source naming `@handle blanked` wrong-marks that
  handle `x` on the player's board/name entries before any sweep —
  otherwise the stale Salem entries would have swept check→ready
  because the handle is high for its real owner. Cases added inside
  existing tests (count unchanged).
- `data/master-handles.csv` md5 `2742555ac02731723da6c749c063d9ae`
  (5,558,240 bytes), shipped split `data/master-handles-part1.csv` +
  `data/master-handles-part2.csv` byte-exact (single file exceeds the
  GitHub push limit; see `data/MASTER-SPLIT-NOTE.md` — the repo's
  single-file master is the older 2026-12-17.2 version, do not use it).
  xlsx refreshed locally (md5 `c4889c9ca60de8e94fdcd4ee6409d9e2`), excluded from GitHub.
- ≥10 mpg (denom 23,452): effective **51.2%**, gap to 95% **10,275**
  (D1M 78.2%/749, D1W 79.5%/608, D2M 47.4%/1,546, D2W 40.1%/1,931,
  D3M 33.7%/2,486, D3W 25.8%/2,958; men 54.4%, women 48.0%).
  Full table in `docs/COVERAGE-REPORT.md` and `status.json` (`mpg_ge10`).
- `cloud/handles.json` re-merged: placed 10,189/10,238 found+unproven
  rows, handles 17,045 → 17,324 (l 16,157 / r 1,045 / c 11 / u 110 /
  x 1), names 14,253 → 14,542, ask 946 → 962, 12 replaced, 6 conflicts
  kept existing, 2 correction entries blanked, idempotent
  byte-identical second run (md5 `6238138d5359f29dda5e01a73860acdc`).
- Dec 16 sim: 1,296 listed = **1,152 ready / 84 check / 2 unproven /
  58 none** (was 1,150/87/1/58), PUBLISH, problems [].
- List 1: 604/658 (537 ready + 67 check; Salem Imani check→none).
  List 2: 4,061 ready / 623 check / 86 unproven / 6,433 none
  (was 3,835/617/82/6,669).
- Tests: **164 pass** (113 bot + 26 product + 25 business).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- Jaymar Montanez (P.R.-Rio Piedras) high but unreachable by name+school.
- 6 medium-vs-review conflicts; school-box 6-site exception awaiting Nash.
- Business price source of truth awaiting Nash ($50/$30 vs $70).
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- 25,878 master rows blank + 86 unproven; recheck-d3mpg1 (175 pending),
  recheck-d2mpg2 (170 pending, held), d3-batch14 partial,
  d1-queue-batch1 and mpg-queue batches 2–74 pending.
- This snapshot is local only — push needs Nash's Allow tap per chunk
  (see `PUSH-MANIFEST.md`).

## sync-2026-12-18.4 — 2026-12-18 (D3 checkpoint, LOCAL ONLY — not pushed)

Checkpoint merge of `d3-batch28..42-filled.csv` (batch42 = 140 rows,
the rest 300) on top of sync-2026-12-18.3. **Local only: not pushed.**
`PUSH-MANIFEST.md` lists the 3 chunks ready for Nash's Allow taps
(core/docs, then master part1, then master part2). No searching, no
Instagram calls in this integration. d3-batch14 still partial (257
pending); the D3 queue is otherwise complete.

### Changed
- Master 36,116 rows = **9,052 high / 867 medium / 81 unproven /
  26,116 blank** (found 9,919 = 27.5%; was 8,675/826/48/26,567).
  Yield vs .3: 453 tier rows in the files (379 high, 41 medium, 33
  unproven), 451 new (377/41/33), all blank → tier, no
  demotions/conflicts/missing keys; 2 highs re-applied identical
  (Dylan Archey d3-32, Anthony Henson d3-39). Per file tier rows:
  d3-28 = 18, d3-29 = 11, d3-30 = 18, d3-31 = 60, d3-32 = 19,
  d3-33 = 11, d3-34 = 35, d3-35 = 16, d3-36 = 17, d3-37 = 19,
  d3-38 = 79, d3-39 = 39, d3-40 = 39, d3-41 = 51, d3-42 = 21
  (file totals verified, alias columns normalized).
- `cloud/import_master.py`: pre-merge demotion sweep. A handle that
  becomes unproven-only in the new master (e.g. `djbrown_12`, now the
  VTSU Castleton candidate) was swept `r`→`u` only after the merge, so
  the master medium for the player holding the old entry
  (`brownie64d`, DJ Brown, Sacred Heart) replaced it only on a second
  run — the import was not idempotent. Demotions that can unblock a
  replacement (unproven-only → `u`, medium-only ready → `r`) now run
  before the merge too; sheet entries are not pre-swept. Converged
  state lands in one run; second run byte-identical.
- `data/master-handles.csv` md5 `854d14916190d0c7b36c2d9463a3e102`
  (5,506,796 bytes), shipped split `data/master-handles-part1.csv` +
  `data/master-handles-part2.csv` byte-exact (single file exceeds the
  GitHub push limit; see `data/MASTER-SPLIT-NOTE.md` — the repo's
  single-file master is the older 2026-12-17.2 version, do not use it).
  xlsx refreshed locally (md5 `d304326a89a962f91b549ac6d55921b5`), excluded from GitHub.
- ≥10 mpg (denom 23,452): effective **50.2%**, gap to 95% **10,508**
  (D1M 77.9%/765, D1W 79.2%/618, D2M 44.8%/1,632, D2W 37.9%/2,009,
  D3M 32.6%/2,529, D3W 25.8%/2,958; men 53.1%, women 47.3%).
  Full table in `docs/COVERAGE-REPORT.md` and `status.json` (`mpg_ge10`).
- `cloud/handles.json` re-merged: placed 9,953/10,000 found+unproven
  rows, handles 16,516 → 17,045 (l 15,884 / r 1,044 / c 11 / u 106),
  names 13,764 → 14,253, ask 872 → 946, 1 replaced (`brownie64d`
  check-first over swept `djbrown_12`), 6 conflicts kept existing,
  idempotent byte-identical second run (md5 `085c4337451545338d762c04a7fedf90`).
- Dec 16 sim unchanged: 1,296 listed = **1,150 ready / 87 check /
  1 unproven / 58 none**, PUBLISH, problems [].
- List 1 unchanged 605/658 (537 ready + 68 check). List 2 improved:
  3,835 ready / 617 check / 82 unproven / 6,669 none
  (was 3,606/598/48/6,951; 82 sim unproven vs 81 master rows — Shaun
  Murphy / Shaun Murphy Jr. duplicate List 2 rows).
- Tests: **164 pass** (113 bot + 26 product + 25 business).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- Jaymar Montanez (P.R.-Rio Piedras) high but unreachable by name+school.
- 6 medium-vs-review conflicts; school-box 6-site exception awaiting Nash.
- Business price source of truth awaiting Nash ($50/$30 vs $70).
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- 26,116 master rows blank + 81 unproven; d3-batch14 partial,
  d1-queue-batch1 and mpg-queue batches 2–74 pending.
- This snapshot is local only — push needs Nash's Allow tap per chunk
  (see `PUSH-MANIFEST.md`).

## sync-2026-12-18.3 — 2026-12-18 (D3 + innovation checkpoint, pushed)

Checkpoint merge of `d3-batch20..27-filled.csv`, the three innovation
channels (`innovation-graph-filled.csv`, `innovation-roster-nil-filled.csv`,
`innovation-caption-filled.csv`), and 4 late `d3-batch19` highs that landed
after the .2 freeze, pushed to `Grover-Xenon/Recruit-HOOPS` main in chunks
on top of sync-2026-12-18.2 (head
`53e68fb2a9fb1f96ecf2810826e45e31dbacedfb`): core/docs, then master part1,
then master part2. No searching, no Instagram calls in this integration.
d3-batch28/29-filled landed at/after the freeze and are excluded (next
checkpoint); d3-batch14 still partial (257 pending).

### Changed
- Master 36,116 rows = **8,675 high / 826 medium / 48 unproven /
  26,567 blank** (found 9,501 = 26.3%; was 8,351/791/15/26,959).
  Yield vs .2: 392 applied (324 high, 35 medium, 33 unproven), all
  blank → tier, no demotions/conflicts/missing keys. Per file:
  d3-19 late +4 high, d3-20 = 64, d3-21 = 77, d3-22 = 39, d3-23 = 59,
  d3-24 = 31, d3-25 = 16, d3-26 = 35, d3-27 = 42,
  innovation-graph = 12, innovation-roster-nil = 8,
  innovation-caption = 5 (file totals verified, alias columns normalized).
- Innovation yields (measured): graph/honors/HS-AAU pilot 12 high/60
  (20%, 4/20 per method; strict teammate-tag 0/20, honors-caption 2/20,
  HS/AAU commitment 4/20); bulk roster/NIL 8 finds (3 high/5 medium)/455
  (1.8% — SIDEARM bios 0/324, roster-card 2, Opendorse 1 high/5 medium,
  7 wrong-person collisions rejected); caption mining 5 high/101 players,
  12 schools (5.0%, strict caption-@ 3.0%, 7.3 finds/hour). Full read in
  `docs/COVERAGE-REPORT.md`.
- `tools/build_master.py`: glob now includes `innovation-*-filled.csv`
  (it silently would have dropped all 25 innovation finds).
- `data/master-handles.csv` md5 `4929d84814809a3503464c2fb0b4e002`
  (5,393,335 bytes), shipped split `data/master-handles-part1.csv` +
  `data/master-handles-part2.csv` byte-exact (single file exceeds the
  GitHub push limit; see `data/MASTER-SPLIT-NOTE.md` — the repo's
  single-file master is the older 2026-12-17.2 version, do not use it).
  xlsx refreshed locally (md5 `efedb1d660a491fd044598eea4db74ba`),
  excluded from GitHub.
- ≥10 mpg (denom 23,452): effective **48.8%**, gap to 95% **10,836**
  (D1M 77.9%/765, D1W 79.2%/618, D2M 44.8%/1,632, D2W 37.9%/2,009,
  D3M 28.7%/2,690, D3W 21.9%/3,125; men 51.8%, women 45.8%).
  Full table in `docs/COVERAGE-REPORT.md` and `status.json` (`mpg_ge10`).
- `cloud/handles.json` re-merged: placed 9,504/9,549 found+unproven
  rows, handles 15,983 → 16,516 (l 15,445 / r 998 / c 11 / u 62),
  names 13,337 → 13,764, ask 804 → 872, 3 replaced (master high over
  review), 7 conflicts kept existing, idempotent byte-identical second
  run (md5 `06064132cde6c74d059d2f3bb49dbbbb`).
- Dec 16 sim improved: 1,296 listed = **1,150 ready / 87 check /
  1 unproven / 58 none**, PUBLISH, problems [].
- List 1 improved: 605/658 (537 ready + 68 check). List 2 improved:
  3,606 ready / 598 check / 48 unproven / 6,951 none
  (was 3,430/579/15/7,179).
- Tests: **164 pass** (113 bot + 26 product + 25 business).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- Jaymar Montanez (P.R.-Rio Piedras) high but unreachable by name+school.
- 7 medium-vs-review conflicts; school-box 6-site exception awaiting Nash.
- Business price source of truth awaiting Nash ($50/$30 vs $70).
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- 26,567 master rows blank + 48 unproven; d3-batch14 partial,
  d3-batch28/29 filled at freeze (next checkpoint), d3-batch30–42 and
  mpg-queue batches 2–74 pending.

## sync-2026-12-18.2 — 2026-12-18 (product+business integration + D3 checkpoint, pushed)

Product + business integration and checkpoint merge of the d3-batch13
completion plus `d3-batch15..19-filled.csv`, pushed to
`Grover-Xenon/Recruit-HOOPS` main in chunks on top of sync-2026-12-18.1
(head `6e9d3938663a35f1b70ef3824465e69b89bffc94`): core/product/business/docs,
then master part1, then master part2. No searching, no Instagram calls
in this integration.

### Added
- `product/handle_index.py` + `product/test_handle_index.py` (26 tests):
  O(1) player↔handle index both ways, pattern index, ranked candidate
  leads (`lead_only=True`, never evidence/imported unverified),
  `classify_tier()` evidence rules. Stdlib only.
  `docs/PRODUCT-README.md` is the product overview.
- `business/` (25 tests): `BUSINESS-AUTOMATION.md` design,
  `outreach_queue.py` draft queue, `dashboard.py`, `templates/`,
  `examples/`. Guardrails in code: a person sends every DM/email,
  auto-replies OFF, unproven/blank never drafted, medium check-first,
  opt-outs permanent, max 2 cold touches/season, follow-up only on a
  new big game ≥5 days later, daily cap config (start 40, max 60).
  Nothing in `business/` sends anything. Open: price source of truth
  (brand $50/$30 vs bot template $70) — Nash confirms.
- `CLAUDE-ULTRACODE-PROMPT.txt` replaced by the standalone v2 prompt
  (current exact coverage, search loop, merge/import/status, commands)
  with the business-automation section merged in.

### Changed
- Master 36,116 rows = **8,351 high / 791 medium / 15 unproven /
  26,959 blank** (found 9,142 = 25.3%; was 8,026/767/0/27,323).
  Yield vs .1: 364 applied (325 high, 24 medium, 15 unproven), all
  blank → tier, no demotions/conflicts. Per file vs .1: d3-batch13
  completion +38 high, d3-15 = 55, d3-16 = 77, d3-17 = 40,
  d3-18 = 113, d3-19 = 41 (file totals verified). d3-batch14 still
  partial (257 pending); d3-batch20 in progress at freeze, excluded.
  First unproven rows in master/index (15, all D3, all ≥10 mpg):
  listed "(unproven)", excluded from found/coverage, never ready/DM
  without human proof.
- `tools/build_master.py`: strips a trailing ` (unproven)` label from
  candidate handles (3 d3-batch19 candidates were invalid with it).
- `data/master-handles.csv` md5 `ed41c3cd6347fa1e205a84b73188acad` (5,307,888 bytes),
  shipped split `data/master-handles-part1.csv` +
  `data/master-handles-part2.csv` byte-exact (single file exceeds the
  GitHub push limit; see `data/MASTER-SPLIT-NOTE.md` — the repo's
  single-file master is the older 2026-12-17.2 version, do not use it).
  xlsx refreshed locally (md5 `4550e28345c352296e2aa54ae3f06da3`), excluded from GitHub.
- ≥10 mpg (denom 23,452): effective **47.7%**, gap to 95% **11,087**
  (D1M 77.8%/768, D1W 79.0%/627, D2M 44.6%/1,639, D2W 37.7%/2,015,
  D3M 26.0%/2,796, D3W 19.1%/3,245; men 50.8%, women 44.7%).
  Full table in `docs/COVERAGE-REPORT.md` and `status.json` (`mpg_ge10`).
- `cloud/handles.json` re-merged: placed 9,112/9,157 found+unproven
  rows, handles 15,551 → 15,983 (l 15,005 / r 949 / c 11 / u 18),
  names 12,943 → 13,337, ask 765 → 804, 0 replaced, 7 conflicts kept
  existing, idempotent byte-identical second run (md5 `1e366733ad7620c7f79be3a52da49b35`).
- Dec 16 sim unchanged: 1,296 listed = **1,149 ready / 88 check /
  0 unproven / 59 none**, PUBLISH, problems [].
- List 1 unchanged 604/658 (536 ready + 68 check). List 2 improved:
  3,430 ready / 579 check / 15 unproven / 7,179 none
  (was 3,280/571/0/7,352).
- Tests: **164 pass** (113 bot + 26 product + 25 business).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- Jaymar Montanez (P.R.-Rio Piedras) high but unreachable by name+school.
- 7 medium-vs-review conflicts; school-box 6-site exception awaiting Nash.
- Business price source of truth awaiting Nash ($50/$30 vs $70).
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- 26,959 master rows blank + 15 unproven; d3-batch14 partial,
  d3-batch20–42 and mpg-queue batches 2–74 pending.

## sync-2026-12-18.1 — 2026-12-18 (checkpoint merge, NOT pushed)

Checkpoint merge of `d3-batch8..14-filled.csv` (13/14 partial: 128/257
rows still pending) and `mpg-batch1-filled.csv`. **Local only — batched
GitHub push pending Nash Allow; nothing pushed** (file list/sizes in
`PUSH-MANIFEST.md`). No searching, no Instagram calls.

### Changed
- `tools/build_master.py`: glob now includes `mpg-batch*-filled.csv`
  (it silently would have dropped the mpg wave; per-source applied
  counts verified: d3 8–14 = 10/31/17/26/54/49/41, mpg-batch1 = 4).
  Unproven tier verified in the merge (`possible_handle` column,
  `confidence=unproven` excluded from found); this wave recorded
  **0 unproven**.
- Master 36,116 rows = **8,026 high / 767 medium / 0 unproven /
  27,323 blank** (found 8,793 = 24.3%; was 7,808/741/0/27,567).
  Yield: 232 applied from the new files (206 high, 26 medium) + 12 late
  d3-batch6/7 highs = +244 found vs checkpoint 2. Coverage D1M 36.2%,
  D1W 39.3%, D2M 27.4%, D2W 24.5%, D3M 13.2%, D3W 10.0% (men 25.1%,
  women 23.5%); effective incl. known_in_bot_by_id 39.4%.
  `data/master-handles.csv` md5 `26e37c5c8d48623ac70ff3e89de3489a`
  (now with `possible_handle` column), xlsx refreshed.
- ≥10 mpg (joined `work/mpg/mpg.csv`, denom 23,452): effective
  **46.8%**, gap to 95% **11,305** (D1M 77.8%/768, D1W 79.0%/627,
  D2M 44.6%/1,639, D2W 37.7%/2,015, D3M 24.0%/2,880, D3W 15.9%/3,379;
  men 50.1%, women 43.5%). Full table in `docs/COVERAGE-REPORT.md` and
  `status.json` (`mpg_ge10`).
- `cloud/handles.json` re-merged: placed 8,748/8,793 found rows,
  handles 15,253 → 15,551 (l 14,624 / r 916 / c 11 / u 0), names
  12,697 → 12,943, ask 739 → 765, 0 replaced, 7 conflicts kept
  existing, idempotent second run (md5
  `03e5113f652ff4d9c259ad62c6c6e254`).
- Dec 16 sim unchanged: 1,296 listed = **1,149 ready / 88 check /
  0 unproven / 59 none**, PUBLISH, problems [].
- List 1 unchanged 604/658 (536 ready + 68 check). List 2 improved:
  3,280 ready / 571 check / 7,352 none (was 3,141/546/7,516).
- Tests: **113 pass**. Benchmark: prepare 31.0 ms; `find` ×1,296 Dec 16
  in 5.52 ms; ×1,292 master-found in 5.24 ms, all hit; ×1,292
  List 1 + List 2 head in 5.66 ms, 952 hits (best of 20).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- Jaymar Montanez (P.R.-Rio Piedras) high but unreachable by name+school.
- 7 medium-vs-review conflicts; school-box 6-site exception awaiting Nash.
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- 27,323 master rows blank; d3-batch13/14 partial, d3-batch15–42 and
  mpg-queue batches 2–74 pending. mpg-batch1 yield was 4/300 — the
  remaining queue is the hard tail.

## sync-2026-12-17.3 — 2026-12-17 (unproven tier, code only, NOT pushed)

Nash tier integration, local only — **batched GitHub push pending Nash
Allow; nothing pushed.** No searching, no Instagram calls. Current data
contains **0 unproven** rows/entries, so master/index counts and md5s are
unchanged; this makes the tier safe to use when candidates are recorded.

### Added / changed
- Tiers everywhere, filter on `confidence` never `status`: `high`=ready
  (code `l`, content evidence player+school), `medium`=check-first
  (code `r`, ask list, strong similarity no school tie), **`unproven`=
  name-only candidate (code `u`, ask list) listed "(unproven)" in page/data,
  never ready/check, no Copy button, never DM without human proof,
  excluded from found/coverage and reported separately**, blank=none.
- `tools/build_master.py`: explicit `confidence=unproven` rows store the
  candidate in the new `possible_handle` column (`instagram_handle` blank,
  status `unproven_candidate`, reason in `match_evidence`); Summary/xlsx
  gain an Unproven column + Unproven Candidates sheet, Found % excludes
  unproven, Missing Queue includes unproven. A `possible_handle` without
  `confidence=unproven` (stale/rejected queue guess) is never promoted.
- `cloud/import_master.py` / `sheet_match.py` / `match.py`: unproven
  imports as `u` (weakest wins), never displaces an existing handle,
  high/medium replace it, unproven-only handles sweep ready/sheet/check
  entries to `u` (human-confirmed exempt), `find()` returns the tier and
  never upgrades `u` via fallback/twin/other-number paths. Cut-short
  guard counts found = high+medium only.
- `cloud/run_cloud.py` + `page.html`: `unproven` state/totals, "(unproven)"
  label next to the handle, filter option, hatched key, tier explainer;
  ready-to-message count excludes check and unproven.
- `cloud/coverage.py`: unproven counted separately per division/gender,
  `found` = high+medium only, index `u` counts reported.
  `missing_list.py` keeps unproven players in the queue as
  `possible_handle`; `new_list.py`/`build_bundle.py` never treat `u` as
  found/sheet. `fill_database.py` already only copies c/l/s.
- `tests/test_unproven_tier.py`: 10 new tests (tier import, page label,
  coverage counts, idempotent re-import, unproven-not-ready, build_master
  sandbox). **113 tests pass** (was 103).
- Dec 16 `run_cloud` sim re-run: 1,296 listed = **1,149 ready / 88 check /
  0 unproven / 59 none**, PUBLISH, problems [] (men 636=582/32/0/22,
  women 660=567/56/0/37; per division in `status.json`).
- Benchmark: prepare 27.85 ms once; `find` ×1,292 List 1+2 in 5.62 ms
  (best of 20, 942 hits); ×1,296 Dec 16 in 5.56 ms; ×1,292 master-found
  in 5.15 ms, all hit.
- Import dry-run on current master: 7,808 high / 741 medium (found 8,549),
  0 unproven, 27,567 blank; handles/names/ask unchanged
  (15,253 / 12,697 / 739), 0 replaced, 7 conflicts kept existing.
  `handles.json` backed up before changes in Muse work folder
  (`handles-before-unproven-tier-2026-12-17.json`, md5
  `ed5f1bcf2b3713ee7f80fa741d18db87`, identical to current index).

## sync-2026-12-17.2 — 2026-12-17 (evening checkpoint, NOT pushed)

Checkpoint test run: `build_master.py` merge of all filled batches on disk,
`import_master.py` into the bot index, full tests, Dec 16 live re-run,
benchmark. **Local only — chunked GitHub push pending Nash approval.**
Search still running (D3 batches 8–42 + `d1-queue-batch1.csv` pending).

### Fixed
- `tools/build_master.py` (and `work/build_master.py`): normalize
  `handle`/`evidence` column aliases and confidence `blank`. Three filled
  batches (`d2-batch26-filled`, `d2-batch28-filled`, `d3-batch4-filled`)
  used those columns and were being silently dropped — 159 found rows
  (144 high, 15 medium) recovered. D2 batches 1–29 are complete and merged.

### Snapshot contents
- Master 36,116 rows = **7,808 high / 741 medium / 27,567 blank** (found
  8,549 = 23.7%; was 6,602/648/28,866). Coverage D1M 36.1%, D1W 39.3%,
  D2M 27.4%, D2W 24.5%, D3M 11.2%, D3W 8.6% (men 24.3%, women 22.9%).
  `data/master-handles.csv` md5 `cb15030a5925df2c3a649e6c5f1e7ef5`,
  `data/recruithoops-master.xlsx` refreshed.
- `cloud/handles.json` re-merged: placed 8,504/8,549 found rows, handles
  13,747 → 15,253, names 11,076 → 12,697, ask 644 → 739, 0 keys dropped,
  10 replaced, 7 conflicts kept existing, idempotent second run
  (md5 `ed5f1bcf2b3713ee7f80fa741d18db87`).
- Dec 16 live re-run: 1,296 listed = **1,149 ready / 88 check / 59 none**
  (was 1,146/89/61), PUBLISH, problems [], page rows parsed back to match.
- List 1: 604/658 found (536 ready + 68 check, 54 none) — verified;
  coordinator-reported 607 was the pre-verify `list1-merged` stage.
  List 2: 3,141 ready / 546 check / 7,516 none (was 2,349/446/8,408).
- Tests: 103 pass. Benchmark: prepare 32.1 ms, `find` ×1,292 in 5.41 ms
  (best of 20).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- Jaymar Montanez (P.R.-Rio Piedras) high but unreachable by name+school.
- 7 medium-vs-review conflicts; school-box 6-site exception awaiting Nash.
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- 27,567 master rows blank; D3 queue continues.

## sync-2026-12-17.1 — 2026-12-17

First push-ready Claude ⇄ Muse sync package. **Nothing pushed; no repo
created** — enabling GitHub sync needs Nash to name a private repo and
grant access (see `SYNC-PROTOCOL.md`). Zip-swap is the current mode.

### Added
- Repo layout: bot code at root (`cloud/`, `recruit_hoops/`, `tests/`,
  `config/`, `templates/`, `lists/`, `import_nash_csv.py`,
  `START-HERE-MUSE.md`), `data/master-handles.csv` +
  `data/recruithoops-master.xlsx` (+ frozen v3 `data/nash_handles.csv`),
  `docs/` (bot README, code review, integration checkpoint, changes,
  coverage report, import report), `tools/build_master.py` (reference).
- `README.md` (overview, run/test/import, dated coverage snapshot),
  `SYNC-PROTOCOL.md` (ownership, branch/PR + zip-swap workflow,
  file-ownership table, import contract, report template, invariants),
  `status.json` (machine-readable snapshot), `.gitignore` (secrets, db,
  caches, scratch, `__pycache__`, `.env`), updated
  `CLAUDE-ULTRACODE-PROMPT.txt` at package root (repo paths).

### Snapshot contents (integration checkpoint, search still running)
- Master 36,116 rows = 6,602 high / 648 medium / 28,866 blank; coverage
  D1M 34.1%, D1W 37.5%, D2M 17.8%, D2W 15.0%, D3M 10.3%, D3W 8.2% found of
  everyone who has played minutes (men 20.7%, women 19.4%).
- `cloud/handles.json` already merged via `cloud/import_master.py`:
  placed 7,213/7,250 found rows, index handles 13,747, names 11,076,
  ask 644, 0 keys dropped, 6 conflicts kept existing, idempotent.
- Dec 16 live re-run: 1,296 listed = 1,146 ready / 89 check / 61 none.
- List 1: 604/658 found (536 ready + 68 check; 607 coordinator-reported
  since, verify at next merge). List 2: 2,349 ready / 446 check / 8,408 none.
- Tests: 103 pass.

### Bot changes included (vs the Dec 16 zip; detail in `docs/CHANGES.md`)
- New `cloud/import_master.py` (idempotent master merge, confidence-filtered)
  and `cloud/coverage.py`; `cloud/match.py` rewritten O(1) after `prepare()`
  (find ×1,292: 3,206 ms → 5.6 ms), suffix-name/mojibake/Jr-teammate fixes;
  16 school aliases pinned; spelling-variant normalization; ESPN/stat/id
  crash fixes; 37 new tests (103 total).

### Known open items
- Invalid handle `reemthomas_.` (Kareem Thomas, Seton Hall) not imported.
- School-box 6-site exception awaiting Nash's decision.
- Do not run PC `build_bundle.py`/`new_list.py` over the master-imported
  index until the PC sheet/database catch up.
- ~28,866 master rows blank; queue continues List 1 remainder → List 2 by
  frequency → full universe, conference-by-conference, medium-upgrade pass
  at each conference/division completion.

## sync-2026-12-18.12 — 2026-12-18 21:00 EST
Found 12151 (11461H/690M/87U), gap 8634 D1 531. Dec16 549/57/52. 165 tests. Local pending Allow.

## sync-2026-12-18.13 — 2026-12-18T21:30:00-05:00
Found 12379 (11763H/616M/88U), gap 8518 D1 528. Dec16 553/55/50. 165 tests. Local pending Allow.

## sync-2026-12-18.14 — 2026-12-18T22:00:00-05:00
Found 12626 (12053H/573M/89U), gap 8381 D1 525. Dec16 558/51/49. 165 tests. Local pending Allow.

## sync-2026-12-18.15 — 2026-12-18T22:20:00-05:00
Found 12801 (12240H/561M/89U), gap 8206 D1 473. Dec16 560/49/49. 165 tests. Local pending Allow.

## sync-2026-12-18.16 — 2026-12-18T22:45:00-05:00
Found 12993 (12456H/537M/82U), gap 8045 D1 443. Dec16 561/49/48. 165 tests. Local pending Allow.

## sync-2026-12-18.17 — 2026-12-18T23:10:00-05:00
Found 13200 (12681H/519M/59U), gap 7882 D1 422. Dec16 561/50/46. 165 tests. Local pending Allow.

## sync-2026-12-19.18 — 2026-12-19T00:05:00-05:00
Found 13425 (12938H/487M/59U), gap 7752 D1 409. Dec16 563/48/46. 165 tests. Local pending Allow.
