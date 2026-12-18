# RecruitHoops — bot + master handle list (Claude ⇄ Muse sync package)

Snapshot: **2026-12-18** (`sync-2026-12-18.5`, see `status.json`). Local only, not yet pushed — see `PUSH-MANIFEST.md`.
Handle search was still running when this snapshot was taken; numbers below
are the integration-checkpoint master, not a final total. Refresh from
`data/master-handles.csv` / `status.json` before quoting them as final.

## What this is

The Recruit Hoops bot collects finished men's and women's college games
(Divisions 1–3), picks the standouts from each one (top 5 scorers per game,
plus anyone with 10+ rebounds, 7+ assists, 4+ steals or 4+ blocks — set only
in `cloud/picks.py`), attaches Instagram handles from the master handle list,
and writes one private report page. A person opens each profile, copies the
message and sends it. **The bot never sends anything and never guesses a
handle.** Uncertain = blank or check-first.

Why players used to show "not found": the picks rule outgrew the old
13+ PPG handle sheet (2,110 players). The handle list is now the full
minutes universe — every D1–D3 men's and women's player observed with
minutes this season — in `data/master-handles.csv`, merged into the bot's
lookup (`cloud/handles.json`) by `cloud/import_master.py`.

## Layout

| Path | What |
|---|---|
| `cloud/` | Cloud runner, picks, O(1) matcher, master import, coverage, `handles.json` lookup, report page |
| `recruit_hoops/` | PC-side package (ESPN/NCAA collection, registry, storage, …) |
| `tests/` | 113 bot tests (`test_matching_fixes.py` = 2026-12-17 review regressions, `test_import_master.py` = master import, `test_unproven_tier.py` = unproven tier) |
| `product/` | Handle index both ways + ranked candidate leads + tier classifier (26 tests, stdlib); overview `docs/PRODUCT-README.md` |
| `business/` | Business automation design + outreach draft queue + dashboard + templates/examples (25 tests, stdlib; nothing sends — a person sends every DM/email) |
| `data/master-handles.csv` | **Source of truth for handles**: 36,116 players (9,278 high / 874 medium / 86 unproven / 25,878 blank). In the repo it ships split `master-handles-part1.csv`+`part2.csv` byte-exact — reconstruct per `data/MASTER-SPLIT-NOTE.md`; the repo single-file copy is older |
| `data/recruithoops-master.xlsx` | Same master as a workbook (generated from the CSV; CSV wins on any difference) |
| `data/nash_handles.csv` | The v3 13+ PPG sheet, unchanged |
| `lists/` | List 1 (658 Dec 16 "none") and List 2 (11,203 season missing) queues + v3 import report |
| `config/schools_all.json`, `templates/` | School registry, message templates |
| `docs/` | `BOT-README.md`, `CODE-REVIEW.md`, `INTEGRATION-CHECKPOINT.md`, `CHANGES.md`, `COVERAGE-REPORT.md`, `PRODUCT-README.md`, `import-report.json` |
| `tools/build_master.py` | Reference copy of Muse's master builder (runs in Muse's work folder against the universe + filled batches; not runnable from this repo alone) |
| `START-HERE-MUSE.md` | Original handoff, with dated 2026-12-17 banners |
| `SYNC-PROTOCOL.md` | **Read before editing**: who owns what, branch/PR + zip-swap workflow, import contract |
| `CLAUDE-ULTRACODE-PROMPT.txt` | Paste-ready prompt for Claude |
| `status.json` | Machine-readable snapshot: coverage, queue, List 1/2, Dec 16, tests, next batches |
| `CHANGELOG.md` | Package changelog |

Not in this package, deliberately: the PC game database, private page links,
the contacted-people list, the cloud schedule, any secret/`.env`, and Muse's
search scratch (batch files, harvest CSVs). See `.gitignore`.

## Run / test / import

Python 3.11+, from the repo root. The only add-on is `requests`.

```
pip install requests
python -m unittest discover -s tests                 # 113 bot tests
(cd product && python -m unittest test_handle_index) # 26 tests
(cd business && python -m unittest discover)         # 25 tests
python cloud/coverage.py --sheet data/master-handles.csv   # master coverage by division/gender
python cloud/coverage.py                             # v3 sheet / index / queue coverage
python cloud/coverage.py --json                      # machine-readable
python cloud/run_cloud.py --day 2026-12-16 --out report.html   # re-collect that night (1–2 min)
```

Import the master into the lookup (idempotent — re-running over the same
master writes a byte-identical `cloud/handles.json`; drop `--apply` for a
dry run):

```
python cloud/import_master.py data/master-handles.csv --apply \
    --report-json docs/import-report.json \
    --espn-seen <path/to/espn_byathlete.csv> \
    --ncaa-seen <path/to/ncaa_box_players.csv>
```

The two harvest files are placement boards and are **not** in this package;
pass their paths to reproduce the checkpoint placement count (7,213 of
7,250 found rows placed). Without them the import still lands every found
row by its master school spelling, but placed/by-key counts differ. Muse
ships an already-merged `cloud/handles.json` with each master update, so
Claude normally does not need to re-import — see `SYNC-PROTOCOL.md`.

**Filter handle rows on `confidence`, never on `status`.** High = ready /
auto-trust (code `l`). Medium = check-first, a person reviews before any DM
(code `r`, also on the ask list). Blank/other = ignored. Filtering on
`status` imports nothing/wrong rows.

⚠️ Do **not** run PC-side `cloud/build_bundle.py` / `cloud/new_list.py` over
this `handles.json` until the PC sheet/database catch up — they rebuild from
the PC database + v3 sheet and would drop all master additions. Use
`import_master.py` for updates.

## Coverage snapshot (2026-12-17 checkpoint)

Master: **36,116 rows = 6,602 high / 648 medium / 28,866 blank.**
Found % is of *every player who has played minutes*, not of listed
standouts, so it is not comparable to the v3 sheet's 96.6% (2,038/2,110).
Search works most-listed first, so standout coverage is far higher (Dec 16
below). Blank means "not yet found or not provable" — never guessed.

| | Rows | High | Medium | Blank | Found % |
|---|---:|---:|---:|---:|---:|
| D1 M | 6,700 | 2,031 | 252 | 4,417 | 34.1 |
| D1 W | 5,346 | 1,789 | 215 | 3,342 | 37.5 |
| D2 M | 5,077 | 849 | 54 | 4,174 | 17.8 |
| D2 W | 5,130 | 732 | 40 | 4,358 | 15.0 |
| D3 M | 7,204 | 697 | 45 | 6,462 | 10.3 |
| D3 W | 6,659 | 504 | 42 | 6,113 | 8.2 |
| Men | 18,981 | 3,577 | 351 | 15,053 | 20.7 |
| Women | 17,135 | 3,025 | 297 | 13,813 | 19.4 |

- **Dec 16 live re-run after import:** 1,296 listed = **1,146 ready /
  89 check / 61 none** (original night: 1,292 listed, 608 handle / 26 check /
  658 none). Totals drift run to run from held games in the NCAA feed, not
  from matching.
- **List 1** (658 Dec 16 "none"): 536 ready + 68 check = 604/658 found at
  checkpoint (607/658 coordinator-reported since; verify at next merge).
- **List 2** (11,203 season missing): 2,349 ready / 446 check / 8,408 none.
- **Import:** index handles 8,341 → 13,747, names 2,155 → 11,076, ask
  54 → 644; 0 keys dropped; 6 conflicts kept existing (all medium vs review,
  both check-first); re-import idempotent. One invalid handle not imported
  and not guessed: Kareem Thomas, Seton Hall, `reemthomas_.` (trailing
  period) — needs a search-side fix.
- **Tests:** 103 pass. Matching: `find` ×1,292 in 5.6 ms after a one-time
  42.7 ms `prepare()`.

Full detail: `docs/COVERAGE-REPORT.md`, `docs/INTEGRATION-CHECKPOINT.md`,
`status.json`.

## Invariants — never break these

1. The bot never sends a message. No sending, no auto-replies, no outreach
   automation. A person sends every DM.
2. The bot never guesses a handle. Accuracy beats coverage, every time.
3. Filter on `confidence`, never `status` (above). Handles match on
   name + school + division + gender; the only name-only surfacing is the
   existing check-first fallback in `cloud/match.py` (unique name for the
   league + shared school word, never ready).
4. Only dependency is `requests`; `cloud/match.py`, `cloud/picks.py`,
   `cloud/coverage.py` are standard-library only. The page keeps the last
   good night if a score source fails (exit 3, writes nothing).
5. Cloud data sites: `site.api.espn.com` and `sdataprod.ncaa.com` — with one
   flagged exception needing Nash's decision: six hard-coded school
   athletics box-score URLs (`recruit_hoops/college.py:REVIEWED_BOXES`,
   `recruit_hoops/school_box.py:ESPN_REVIEWED_BOXES`) used as reviewed
   recovery when ESPN/NCAA boxes are incomplete. Left as-is; Nash decides
   bless-as-named-exception vs remove. Do not silently "fix" it either way.
6. Handle searching: evidence required for every handle (public school/NIL
   pages, web search, official team/conference accounts, tagged/co-author
   and recruitment posts). No Instagram login, no scraping, no scraper
   services. **Zero approval-card Instagram calls** — never call
   instagram-cli user-profile or any tool that pops an allow/deny approval
   card for public Instagram viewing; use web/social search and direct
   public pages, and flag handles only verifiable that way as medium rather
   than stalling.

## Syncing

Muse owns handles/data/verification; Claude owns bot code/integration.
Branch/PR workflow, file-ownership table, import contract and the zip-swap
fallback are in **`SYNC-PROTOCOL.md`**. Nothing in this package has been
pushed anywhere; enabling GitHub sync needs one step from Nash (repo URL +
access), also in `SYNC-PROTOCOL.md`.
