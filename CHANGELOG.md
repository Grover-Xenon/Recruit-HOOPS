# Changelog — RecruitHoops sync package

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
