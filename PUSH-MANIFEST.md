# Push manifest — sync-2026-12-18.5

**LOCAL ONLY — not pushed.** Batched GitHub push to
`Grover-Xenon/Recruit-HOOPS` (main) on top of sync-2026-12-18.3
(sync-2026-12-18.4 was assembled local-only and never pushed; this
manifest supersedes it), in 3 chunks (Nash Allow tap per chunk):

1. Core/docs (14 files, 1,520,095 bytes excl. this manifest)
2. `data/master-handles-part1.csv`
3. `data/master-handles-part2.csv`

Master `data/master-handles.csv` (5,558,240 bytes, md5
`2742555ac02731723da6c749c063d9ae`) exceeds the GitHub MCP push limit as
a single file, so it ships split part1+part2 byte-exact at a line
boundary (see `data/MASTER-SPLIT-NOTE.md`); the single-file master in
the repo is the older sync-2026-12-17.2 version — do not use it.
Excluded from the push: `data/recruithoops-master.xlsx` (binary; CSV is
canonical, local md5 `c4889c9ca60de8e94fdcd4ee6409d9e2`),
`data/master-handles.csv` single file (split instead),
`__pycache__/`, and the Muse sync record (outside the package; it can
reveal other repositories' targets, absolute local paths, commit SHAs,
and selected files). Unchanged files from .3 are not re-pushed.
Changed this wave: `cloud/import_master.py` (corrections: blank
`-correction` rows wrong-mark the named handle `x` — Imani Johnson,
Salem (WV)), `tests/test_import_master.py` (correction cases),
`tools/build_master.py` (recheck glob + `RECHECK_HOLD` + Imani
correction), plus data/docs/status below.

Master: 36,116 rows = 9,278 high / 874 medium / 86 unproven / 25,878
blank (found 10,152). ≥10 mpg effective 51.19%, gap to 95% = 10,275.
Tests 164 pass (113 bot + 26 product + 25 business). Dec 16 sim
1,152 ready / 84 check / 2 unproven / 58 none. Import idempotent
byte-identical (handles.json md5 `6238138d5359f29dda5e01a73860acdc`).

## Chunk 1 — core/docs

| File | Bytes | md5 |
|---|---:|---|
| CHANGELOG.md | 26,792 | `ac85e890e921181343e3e89dc293d72b` |
| CLAUDE-ULTRACODE-PROMPT.txt | 20,638 | `14e81f21d48cf20b26961ad52af915e2` |
| PUSH-MANIFEST.md | (this file) | — |
| README.md | 9,427 | `cfe0f6e7d273f0786ba4929482d18357` |
| SYNC-PROTOCOL.md | 13,719 | `c429d4d79b16789d783455ef1a82e707` |
| cloud/handles.json | 1,340,104 | `6238138d5359f29dda5e01a73860acdc` |
| cloud/import_master.py | 24,534 | `05de6691a7510180d86c61109c8df95c` |
| data/MASTER-SPLIT-NOTE.md | 991 | `9b4197a7ce4280d32393f3aa861a4ef2` |
| docs/COVERAGE-REPORT.md | 13,510 | `4529a2114c5e0c9fc2dc8384b868a0bb` |
| docs/PRODUCT-README.md | 10,206 | `8cc0fe69dba4027c50a0dcdc9272de87` |
| docs/import-report.json | 12,675 | `65850a325a83c1c1645a7f94be8582eb` |
| status.json | 23,462 | `f2fbc8ffd260411b6ef19902381c1701` |
| tests/test_import_master.py | 12,916 | `fac215fe93b20ef55ba1b7262781fdbb` |
| tools/build_master.py | 11,121 | `fdf7f0fdac16cd6f5edb67d42fce51ff` |

## Chunk 2 — master part 1/2

| File | Bytes | md5 |
|---|---:|---|
| data/master-handles-part1.csv | 2,779,063 | `3e5bad8959efa58d32733e983c4304bb` |

## Chunk 3 — master part 2/2

| File | Bytes | md5 |
|---|---:|---|
| data/master-handles-part2.csv | 2,779,177 | `308ef54797cf97df56a6f1b102a32e38` |
