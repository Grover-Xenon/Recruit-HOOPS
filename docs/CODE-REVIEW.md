# RecruitHoops bot code review + matching/engine pass (2026-12-17)

Scope: `recruithoops-bot/` copy only; original zip untouched. Read
START-HERE-MUSE.md as data/handoff, all of `cloud/` (`picks.py`, `match.py`,
`sheet_match.py`, `run_cloud.py`, `missing_list.py`, `new_list.py`,
`build_bundle.py`, `fill_database.py`), `import_nash_csv.py`, and
`recruit_hoops/*`. Invariants kept: never sends, never guesses, filter on
`confidence` not `status`, `requests` only dependency, page keeps last good
night. One pre-existing invariant conflict is flagged at the end for Nash.

**Result: 96 tests pass** (66 before + 30 new in `tests/test_matching_fixes.py`,
every fix below has a regression test there unless noted).
**Live run:** `python cloud/run_cloud.py --day 2026-12-16 --out /tmp/report.html`
succeeded (exit 0, PUBLISH, no problems) — details below.

## Why Claude "can't find players" (matching coverage simulation)

The picks rule expanded beyond the 13+ PPG package (top 5 scorers/game +
10 reb / 7 ast / 4 stl / 4 blk, D1–D3 M/W), so most Dec 16 "none" players
were never on the v3 sheet. That part is coverage, not a bug. Simulation
against the shipped data (no DB in package):

- Sheet: 2,110 rows, 1,984 high / 54 medium / 72 blank, 954 schools.
  All 2,038 handle rows are placed in the names index (league + name key);
  by division/gender placed = D1M 219, D1W 138, D2M 422, D2W 282, D3M 608,
  D3W 369 (367 + the 2 duplicate Siena Hoban rows). Matches import-report.md.
- Board schools in the lists: 1,309 spellings; 564 have no names-index
  spelling (no sheet player there — expected under the expanded rule).
- **Alias gap found:** 50 placed rows at 16 schools had school rank 0 against
  their actual board spelling — they placed only because ≥2 of the school's
  sheet players shared a board (the overlap heuristic). A future sheet with
  one row at such a school would leave it unplaced ("can't find player").
  Fixed by pinning all 16 in `cloud/school_aliases.json` (now 20 entries,
  list targets supported): Caltech, Chico St./Chico State, CMS, King (TN),
  Maryville (MO), North Central (IL) vs (MN) (cross-check stays rank 0),
  California (PA), TCNJ, UVA Wise, UAH, UChicago, UMass Dartmouth, Sewanee,
  VTSU Castleton, WashU. Verified: all 16 now rank 3; single-row assign test.
- 12 sheet schools had no board spelling in the lists at all (e.g. Wichita
  State, Grace (CA)) — not alias gaps; their names-index spellings exist
  (`wichitastate`, `graceca`), they simply have no missing-list players.
- List 1 (658) has zero league+name collisions with the names index, so the
  new name-only fallback (below) cannot misfire on it.

## Bugs fixed

### Wrong handle / missed player (matching)

1. **Suffix-like first name + suffix never matched** (known left-alone bug).
   `name_key('IV Pettit Jr.')='ivpettitjr'` vs `'IV Pettit'='ivpettit'`.
   Fix (`cloud/match.py`): a suffix word drops unless it is the first word,
   and dropping never leaves <2 words. Also fixes `V. J. Edgecombe` →
   `vjedgecombe` (was `jedgecombe`, never matching `VJ Edgecombe`), keeps
   `JR Smith`, `Anthony V. Jones` → `anthonyjones`, and `James Jr.` ≠ `James`.
   `roster_key` (`recruit_hoops/handles.py`) and `name_matches` aligned —
   they dropped first-word suffixes anywhere (`IV Pettit` → `pettit`,
   name-match always false). Note: roster_key feeds PC DB identity hashes;
   existing DB rows for JR/IV/comma names keep old keys until re-upserted.
2. **Jr teammates counted as one person in `missing_list.py`** (known
   left-alone bug). John Smith + John Smith Jr. in one game merged: one
   stat line overwrote the other before picks, one missing row total.
   Fix: identities split by suffix (or source key if suffix also agrees)
   only when both spellings share a game; same person under two numbers in
   different games still merges. For split identities a name-matched handle
   no longer hides either teammate — only a handle on their own key settles
   it. Same protection on the page: `run_cloud.day_data` downgrades a
   name-matched handle to check-first when two teammates fold to one key
   (bundle built before they shared a game cannot tell them apart);
   by-key handles stay ready.
3. **Mojibake names never matched.** Real rows: sheet `Nayeli Nidez AcuÃ±a`,
   list `LÃ©a-line Romain`, `TenÃš Smith`. `fold()`/`_fold()` now repair
   UTF-8-read-as-cp1252. Also transliterates letters NFKD doesn't decompose:
   `Søren`→`soren` (was `sren`), `Łukasz`→`lukasz`, ß/æ/œ/đ/ð/þ/ı.
4. **New school spelling hid a known player.** `find()` required the exact
   board spelling in the index. Now: if the name is unique for the league in
   the index and the known spelling shares a ≥4-letter word with this school
   (`Maryville` vs `maryvillemo`), the handle surfaces as `r` check-first —
   never ready, never when two people share the name
   (`North Central` MN/IL John Smiths → no fallback), never with no overlap.
5. **`second_records` ignored school aliases**, so a second record at e.g.
   Caltech never copied. Now takes the same alias table as `assign`.
6. **`abbreviates('Chico St.', 'California State University, Chico')` was
   False** (trailing St. order). A trailing St/State may now match a
   state/saint anywhere in the sheet name; `Chico St.` vs `Chico College`
   stays False. Helps the whole `Fresno St.` class in both sheet_match
   (via rank) and import_nash_csv.
7. **Filled-list spellings silently unmatched rows.** `Women`/`Female`/`F`,
   `D1`/`Division 2`/`1.0`, `High`/`MEDIUM` confidence, bare
   `instagram.com/handle`, short CSV rows (None cells). Normalized once in
   `sheet_match.load_rows`, `new_list.who/report/check`, `import_nash_csv`
   (confidence, gender, division), `clean_handle` (None-safe, bare domain).
   Filter remains on confidence, never status.
8. **`new_list.add` silently kept the last of two different handles** for
   one player. Now stops with both handles named. Same-handle dupes fine.
9. **Malformed index entries**: a bare-string handle was read as its first
   two characters (wrong handle), a one-item list crashed day_data unpack,
   a key without `:` crashed `find`. `prepare()` validates entries
   (bare string = compact default code, `[handle, code]`, else ignored).

### Crashes / stats / odd data

10. `espn.number('10.0')` / `'1,000'` crashed a whole box score into held;
    now parsed. `minutes_played('12:60')` silently became 13.0; now invalid,
    and ESPN minutes parsing is inside the guarded block with game context.
11. `Player.stat_line` could print `10:60 MIN` (rounding); now carries.
12. `picks`/`analytics` sort crashed on mixed int/str player ids; sort by
    `str(id)`. `picks` also computed `big_numbers` twice per player.
13. `college.lower_divisions` deduped contest ids across leagues — the same
    id in men's and women's boards dropped one game. Seen-set is per league
    (D2/D3 same-game dedupe within a league unchanged).
14. Removed unused `SOURCE = 'https://ncaa-api.henrygd.me'` (dead third-party
    constant in `college.py`).
15. `missing_list.main` crashed in a fresh copy with no `reports/` dir; creates it.

## Engine / ease (integrated, no half-states)

- **O(1) indexed matching:** `match.prepare(index)` builds by-key,
  by-`league|school|name`, by-handle, and by-league+name indexes once per
  run; `find()` is then dict lookups. All bulk callers prepare once
  (`run_cloud`, `missing_list`, `new_list.prove/check`, `fill_database`,
  `coverage`). `find()` still accepts a raw dict for one-off/test use.
  The old duplicate-handle guard scanned all 8,341 handle keys per
  name-hit player.
- **Compact `handles.json`:** bare handle = default code (`l` in handles,
  `s` in names). Regenerated from the shipped file with round-trip equality
  asserted (handles/names/contacted/ask identical): **421,426 → 373,975
  bytes (−11.3%)**. `build_bundle.py` emits compact; `prepare()` reads both
  forms, so old bundles still work.
- **Hot paths:** `sheet_match` verdict + `school_rule` rank caches, covered
  board-spelling union computed once per (league, school) instead of per
  row; `abbreviates` tokenization `lru_cache`d; regexes precompiled in
  `match.py`/`handles.py`; `day_data` contacted/ask sets prebuilt in prepare.
- **CLI/report:** new `cloud/coverage.py` (stdlib only, no network/DB):
  `python cloud/coverage.py [--json]` prints sheet coverage by
  division/gender, index size/codes, queue counts;
  `--queue lists/1-fill-first-last-night.csv --out reports/queue.csv`
  exports the missing queue deduped by player, most-listed first, refusing
  to overwrite its input. Live DB queue remains `cloud/missing_list.py`.
- **Docs:** new `README.md` (commands, matching, index format, invariants);
  `START-HERE-MUSE.md` got a dated update banner, Jobs 1–2 unchanged.

### Benchmarks (same machine, best of 5 unless noted)

| Workload | Before | After |
|---|---|---|
| `find` ×1,292 name-hit, fresh digit key (real index) | 3,206 ms | **6.6 ms** (prepare once: 11.5 ms) |
| `day_data` 200 games / 4,000 players | 16.9 ms | 17.1 ms (name-miss synthetic; name-hit path is the find row above) |
| Page build, 200 games | 1.7 ms | 1.6 ms |
| `sheet_match.assign` 500 / 1,000 / 2,038 rows | 17.0 / 22.6 / 57.7 ms | 13.6 / 17.9 / 36.5 ms |
| `handles.json` | 421,426 B | 373,975 B |

## Live run result

`python cloud/run_cloud.py --day 2026-12-16 --out /tmp/report.html` →
exit 0, PUBLISH, problems []. Totals: 235 games, 232 finals, 1,265 scorers
(ready 350, sheet 242, check 26, none 647), 9 held, 3 waiting, 17 one-sided.
Versus Dec 16 night (1,292 / 608 / 26 / 658): check count identical; the
delta is source-side, not matching — 16 list-1 players (mostly D3M:
Bethany Lutheran, Marian (WI), Eureka, North Central (IL)…) are in games
now held because player points no longer add up in the NCAA feed, and 5
new "none" players (UVA Wise / Carson-Newman W) appear from a game whose
other side is now held. Generated `cloud/work/` cache (86 MB) was deleted
after the run so the package stays clean.

## Files changed

- `cloud/match.py` (rewritten: folding, suffix rule, prepare/compact, O(1) find, fallback)
- `cloud/school_aliases.json` (4 → 20 entries, list targets)
- `cloud/handles.json` (compacted, contents identical)
- `cloud/sheet_match.py`, `cloud/missing_list.py`, `cloud/run_cloud.py`,
  `cloud/new_list.py`, `cloud/build_bundle.py`, `cloud/fill_database.py`,
  `cloud/picks.py`, `cloud/coverage.py` (new)
- `import_nash_csv.py`, `recruit_hoops/handles.py`, `recruit_hoops/espn.py`,
  `recruit_hoops/models.py`, `recruit_hoops/analytics.py`,
  `recruit_hoops/college.py`
- `tests/test_matching_fixes.py` (new, 30 tests), `README.md` (new),
  `START-HERE-MUSE.md` (update banner)

## Flagged, not changed (needs Nash/coordinator decision)

1. **Two-site invariant vs reviewed school-box fallback.** The cloud path
   can fetch six hard-coded school athletics box-score URLs
   (`college.REVIEWED_BOXES`, `school_box.ESPN_REVIEWED_BOXES`) when
   ESPN/NCAA boxes are incomplete — that contradicts "only
   site.api.espn.com + sdataprod.ncaa.com" as written, but it is deliberate
   reviewed recovery and removing it holds those games. Left as-is; either
   bless it as a named exception or remove `school_box` from the bundle.
   PC-only finder/search sites are not in the cloud bundle.
2. **`sheet_match.assign` does not check division** (boards carry game
   division, not school division; cross-division games would break a hard
   filter). School identity via registry/alias carries it in practice.
3. **Identical-name NCAA teammates** still hold their team side
   (`Ambiguous NCAA player identity`) rather than risk key-swapped handles;
   ESPN twins with distinct ids are handled. Recovering them needs a stable
   per-person discriminator in the NCAA feed.
4. **Name-only fallback policy** (bug 4): surfaces check-first only. If Nash
   wants zero name-only surfacing, delete that branch in `match.find`.
