# Changelog — RecruitHoops sync package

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
