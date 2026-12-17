# RecruitHoops bot fix — changed/new files (draft, 2026-12-17)

Diffed file-by-file against the untouched original
`recruithoops-bot-for-muse-2026-12-16.zip` (47 files): 17 changed, 5 new,
25 unchanged (including `data/nash_handles.csv`, both `lists/*.csv`,
`cloud/page.html`, `config/schools_all.json`). One line per file: what was
wrong + an example. Full detail in `work/CODE-REVIEW.md` and
`work/INTEGRATION-CHECKPOINT.md`. Refresh this list at packaging if more
files change.

## Changed

- `cloud/match.py` — rewritten: suffix-like first names never matched and matching was a linear scan; e.g. `IV Pettit Jr.` ≠ `IV Pettit`, `V. J. Edgecombe` keyed as `jedgecombe`; now folding repairs mojibake (`AcuÃ±a`→`acuna`), `prepare()` builds O(1) indexes (find ×1,292: 3,206 ms → 6.6 ms), a unique name at a new school spelling surfaces check-first only, and malformed index entries no longer yield a wrong handle or crash.
- `cloud/handles.json` — was only the v3 13+ PPG sheet (8,341 handle keys), so most Dec 16 standouts showed "none"; now the master list is merged in (13,747 handle keys / 11,076 name keys, compact form, 1,024,116 bytes) with highs ready and mediums check-first.
- `cloud/school_aliases.json` — 16 schools placed only by a fragile ≥2-player overlap heuristic, so a one-row sheet would leave them unplaced; e.g. Caltech, Sewanee, TCNJ, North Central (IL) vs (MN) are now pinned (4 → 20 entries, list targets supported, all rank 3).
- `cloud/sheet_match.py` — filled-list spellings silently unmatched rows and placement carried no per-row confidence code; e.g. gender `Women`/`F`, division `Division 2`/`1.0`, confidence `High` now normalize, `load_rows` accepts the master format filtered on confidence (never status), and `assign` carries high=`l` / medium=`r` codes; `Chico St.` now abbreviates California State University, Chico.
- `cloud/missing_list.py` — two teammates differing only by suffix counted as one person, one stat line overwriting the other; e.g. John Smith + John Smith Jr. in one game now stay two missing rows, a name-matched handle hides neither, and a fresh copy with no `reports/` dir no longer crashes.
- `cloud/run_cloud.py` — name-matched handle could be shown ready for the wrong one of two same-key teammates; e.g. John Smith / John Smith Jr. both downgrade to check-first for a name match (by-key handles stay ready), and matching now runs on the prepared O(1) index.
- `cloud/new_list.py` — silently kept the last of two different handles for one player and choked on spelling variants; e.g. conflicting handles now stop with both named, `Women`/`D1`/`High` spellings normalize, and bulk checks prepare the index once.
- `cloud/build_bundle.py` — emitted the long index form and rebuilt from PC data only; now emits compact `handles.json` (bare handle = default code, −11.3% on the old index, contents identical) — but see the caveat: do not run it over the master-imported index until the PC sheet/database catch up.
- `cloud/fill_database.py` — bulk matching rescanned the index per player (duplicate-handle guard alone scanned 8,341 keys per name hit); now prepares the O(1) index once per run.
- `cloud/picks.py` — sort crashed on mixed int/str player ids and `big_numbers` was computed twice per player; e.g. ids `7` and `"12"` in one game now sort by `str(id)`. Picks rule itself unchanged (top 5 scorers + 10 reb / 7 ast / 4 stl / 4 blk).
- `import_nash_csv.py` — confidence/gender/division spelling variants silently dropped or misfiled rows; e.g. `High`, `Female`, `Division 2` now normalize, bare `instagram.com/handle` is cleaned, and `Chico St.`-class abbreviations match; filter remains on confidence, never status.
- `recruit_hoops/handles.py` — `roster_key`/`name_matches` dropped a first-word suffix anywhere, disagreeing with the cloud matcher; e.g. `IV Pettit` keyed as `pettit` and never name-matched; now aligned (note: existing PC DB rows for JR/IV/comma names keep old identity hashes until re-upserted), `clean_handle` is None-safe and accepts bare domains, regexes precompiled.
- `recruit_hoops/espn.py` — odd stat strings crashed a whole box score into held; e.g. `number('10.0')` / `'1,000'` now parse, `minutes_played('12:60')` is invalid instead of silently 13.0, and minutes parsing sits inside the guarded block with game context.
- `recruit_hoops/models.py` — `Player.stat_line` could print impossible minutes from rounding; e.g. `10:60 MIN` now carries to `11:00`.
- `recruit_hoops/analytics.py` — sort crashed on mixed int/str player ids; now sorts by `str(id)`, same fix as `picks.py`.
- `recruit_hoops/college.py` — contest-id dedupe was shared across leagues, so the same id on men's and women's boards dropped one game; seen-set is now per league, and the dead third-party `SOURCE = 'https://ncaa-api.henrygd.me'` constant was removed.
- `START-HERE-MUSE.md` — described only the pre-fix bot; now carries dated 2026-12-17 banners (code-review pass, master integration checkpoint, Dec 16 re-run numbers, `build_bundle.py` overwrite warning); Jobs 1–2 unchanged, Job 3 done.

## New

- `cloud/import_master.py` — there was no way to merge a handle list into `handles.json` without the PC database; now one idempotent command merges `work/master-handles.csv` (confidence-filtered, highs ready / mediums check-first + ask list, existing by-id entries never dropped, likely/confirmed never silently overwritten, conflicts reported, refuses a cut-short master).
- `cloud/coverage.py` — coverage/queue questions needed the PC database or hand counts; now `python cloud/coverage.py [--sheet …] [--json] [--queue … --out …]` reports sheet/master coverage by division/gender, index size/codes, and exports the missing queue deduped most-listed first (stdlib only, no network/DB, refuses to overwrite its input).
- `README.md` — no operator doc existed; now documents commands, how matching works, index format/codes, invariants, and the PC `build_bundle.py` overwrite caveat.
- `tests/test_matching_fixes.py` — the 15 matching/crash bugs had no regression coverage; 30 new tests, one per fix (suffix names, Jr teammates, mojibake, alias pinning, name-only fallback limits, malformed index entries, …).
- `tests/test_import_master.py` — master merge policy was untested; 7 new tests (confidence-not-status filtering, master-format `load_rows`, ambiguous spelling, weakest-code placement, merge/sweep/ask rebuild, end-to-end + idempotent re-import, coverage on the master).

## Flagged, not changed (decision needed)

- **School-box 6-site exception:** the cloud path can fetch six hard-coded school athletics box-score URLs (`college.REVIEWED_BOXES`, `school_box.ESPN_REVIEWED_BOXES`) when ESPN/NCAA boxes are incomplete, contradicting "only `site.api.espn.com` + `sdataprod.ncaa.com`" as written. It is deliberate reviewed recovery and removing it holds those games; left as-is pending Nash's call — bless it as a named exception or remove `school_box` from the bundle.
- `sheet_match.assign` does not check division (boards carry game division, not school division); identical-name NCAA teammates still hold their team side rather than risk key-swapped handles; the name-only fallback surfaces check-first only and can be deleted in `match.find` if Nash wants zero name-only surfacing.
