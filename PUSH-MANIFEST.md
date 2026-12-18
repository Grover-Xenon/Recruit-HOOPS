# Push manifest — sync-2026-12-18.6

Batched GitHub push to `Grover-Xenon/Recruit-HOOPS` (main) on top of
sync-2026-12-18.5 + CODEX-TASKS.md, in 3 chunks (Nash Allow tap per chunk):
1. Core/docs (7 files)
2. `data/master-handles-part1.csv`
3. `data/master-handles-part2.csv`

Master 36,116 rows = 10,176 high / 937 medium / 83 unproven / 24,920
blank (found 11,113). ≥10 mpg effective 54.67%, gap to 95% = 9,459
(D1 gap 819). Tests 165 pass. Audit 0 bad URLs/handles. Master split
part1+part2 byte-exact (see `data/MASTER-SPLIT-NOTE.md`); single-file
master in repo is older — do not use. Excluded: xlsx (binary),
single-file master, __pycache__, Muse sync record.

## Chunk 1 — core/docs

| File | Bytes | md5 |
|---|---:|---|
| CHANGELOG.md | 27,618 | `a0297fc4db8be827f598dc635e9bb81d` |
| CODEX-TASKS.md | 2,416 | `e1d778ab1342616a30b8a0033c817a24` |
| PUSH-MANIFEST.md | 3,117 | `—` |
| cloud/handles.json | 1,438,075 | `8022f0f08b97011769fd5529b3b30aee` |
| docs/COVERAGE-REPORT.md | 14,075 | `6eaf1f35746be0cb4ca50453680fa89e` |
| status.json | 18,662 | `2075e3379f92c8d6c840bd5d3643c3fc` |
| tools/build_master.py | 11,197 | `0797bcfd94c1d3bdea67c818cba991c9` |

## Chunk 2 — master part 1/2
| data/master-handles-part1.csv | 2,917,953 | `5f1adf12cad8a074a7eb757958d948d5` |

## Chunk 3 — master part 2/2
| data/master-handles-part2.csv | 2,918,381 | `525e24d82cb292676c11369c462ec4c3` |
