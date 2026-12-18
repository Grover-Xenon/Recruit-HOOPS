# Push manifest — sync-2026-12-18.4

**LOCAL ONLY — not pushed.** Batched GitHub push to
`Grover-Xenon/Recruit-HOOPS` (main) on top of sync-2026-12-18.3,
in 3 chunks (Nash Allow tap per chunk):

1. Core/docs (12 files, 1,460,546 bytes excl. this manifest)
2. `data/master-handles-part1.csv`
3. `data/master-handles-part2.csv`

Master `data/master-handles.csv` (5,506,796 bytes, md5
`854d14916190d0c7b36c2d9463a3e102`) exceeds the GitHub MCP push limit as
a single file, so it ships split part1+part2 byte-exact at a line
boundary (see `data/MASTER-SPLIT-NOTE.md`); the single-file master in
the repo is the older sync-2026-12-17.2 version — do not use it.
Excluded from the push: `data/recruithoops-master.xlsx` (binary; CSV is
canonical, local md5 `d304326a89a962f91b549ac6d55921b5`),
`data/master-handles.csv` single file (split instead),
`__pycache__/`, and the Muse sync record (outside the package; it can
reveal other repositories' targets, absolute local paths, commit SHAs,
and selected files). Unchanged files from .3 are not re-pushed.
`cloud/import_master.py` changed this wave (pre-merge demotion sweep,
idempotence fix — see CHANGELOG).

Master: 36,116 rows = 9,052 high / 867 medium / 81 unproven / 26,116
blank (found 9,919). ≥10 mpg effective 50.20%, gap to 95% = 10,508.
Tests 164 pass (113 bot + 26 product + 25 business). Dec 16 sim
1,150 ready / 87 check / 1 unproven / 58 none. Import idempotent
byte-identical (handles.json md5 `085c4337451545338d762c04a7fedf90`).

## Chunk 1 — core/docs

| File | Bytes | md5 |
|---|---:|---|
| CHANGELOG.md | 22,527 | `ac0496d3e2ee64f6a862e1b122c153e6` |
| CLAUDE-ULTRACODE-PROMPT.txt | 20,532 | `394ffeafa026fcce54374eb2cf9ebdaa` |
| PUSH-MANIFEST.md | (this file) | — |
| README.md | 9,427 | `72f869f0a55b87fdf62bf1e63fef71c6` |
| SYNC-PROTOCOL.md | 13,557 | `d7cdbc10a8ed84fb8cf45ac1b2ec18c3` |
| cloud/handles.json | 1,314,917 | `085c4337451545338d762c04a7fedf90` |
| cloud/import_master.py | 20,608 | `5483ff35dfa271ef9983604f24647791` |
| data/MASTER-SPLIT-NOTE.md | 991 | `0c69fb8150ba077ce4f90bedc2c7563a` |
| docs/COVERAGE-REPORT.md | 12,937 | `50a094c6944c52a74c89802674f2b538` |
| docs/PRODUCT-README.md | 10,213 | `261fdd2e0b6ff93a6bfe0a707380378e` |
| docs/import-report.json | 11,937 | `be4b6b34535a77db15aae97ba4837c6f` |
| status.json | 22,900 | `c28e28488ca87df2d6640b868fa4e9f5` |

## Chunk 2 — master part 1/2

| File | Bytes | md5 |
|---|---:|---|
| data/master-handles-part1.csv | 2,753,390 | `5358a54daff16209dec703e163aec174` |

## Chunk 3 — master part 2/2

| File | Bytes | md5 |
|---|---:|---|
| data/master-handles-part2.csv | 2,753,406 | `2dc8b207b54b7fdee29d2b1e7766f3f9` |
