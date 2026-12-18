# Push manifest — sync-2026-12-18.2

Batched GitHub push to `Grover-Xenon/Recruit-HOOPS` (main) on top of
sync-2026-12-18.1 head `6e9d3938663a35f1b70ef3824465e69b89bffc94`,
in 3 chunks (Nash Allow tap per chunk):

1. Core/product/business/docs (37 files, 1,463,193 bytes excl. this manifest)
2. `data/master-handles-part1.csv`
3. `data/master-handles-part2.csv`

Master `data/master-handles.csv` (5,307,888 bytes, md5
`ed41c3cd6347fa1e205a84b73188acad`) exceeds the GitHub MCP push limit as
a single file, so it ships split part1+part2 byte-exact at a line
boundary (see `data/MASTER-SPLIT-NOTE.md`); the single-file master in
the repo is the older sync-2026-12-17.2 version — do not use it.
Excluded from the push: `data/recruithoops-master.xlsx` (binary; CSV is
canonical), `data/master-handles.csv` single file (split instead),
`__pycache__/`, and the Muse sync record (outside the package; it can
reveal other repositories' targets, absolute local paths, commit SHAs,
and selected files). Unchanged files from .1 are not re-pushed.

Master: 36,116 rows = 8,351 high / 791 medium / 15 unproven / 26,959
blank (found 9,142). ≥10 mpg effective 47.73%, gap to 95% = 11,087.
Tests 164 pass (113 bot + 26 product + 25 business). Dec 16 sim
1,149 ready / 88 check / 0 unproven / 59 none.

## Chunk 1 — core/product/business/docs

| File | Bytes | md5 |
|---|---:|---|
| CHANGELOG.md | 14,938 | `8be090fde8090346d7ee06c292b19db7` |
| CLAUDE-ULTRACODE-PROMPT.txt | 20,086 | `b251097afcdb93240a1abc2311a9455a` |
| PUSH-MANIFEST.md | (this file) | — |
| README.md | 9,372 | `47bb69acf9943fa992547d3d209676f2` |
| SYNC-PROTOCOL.md | 13,578 | `49b67a5db9e9e69173ab078ba53de874` |
| business/BUSINESS-AUTOMATION.md | 13,460 | `f3dc99cac803511366da98c920e38390` |
| business/CLAUDE-BUSINESS-SECTION.md | 2,930 | `50d43487bfce56c808e04f5729930eec` |
| business/README.md | 1,596 | `ffcf1157b3f7d527b5fddbfc05b310f6` |
| business/dashboard.py | 9,017 | `dcafd8efebdf2078df828212d05ba869` |
| business/examples/dashboard-sample.json | 2,620 | `2957d5f3d8238903eb126abfc8e0295a` |
| business/examples/dashboard-sample.md | 1,847 | `50828320ea0a2df62dfe80ec5e5fd1dc` |
| business/examples/events-sample.csv | 633 | `b06c160ee5d9d7cb0ea4cf5422302af6` |
| business/examples/picks-sample.csv | 436 | `979c3e1b328576703be53233742e0601` |
| business/examples/queue-sample.csv | 1,543 | `71842dbac4c5972a4fff11fec66d358f` |
| business/examples/queue-sample.json | 3,575 | `b016c70659f09d11766734ed168074b7` |
| business/outreach_queue.py | 19,884 | `af2580b5c5d8dc97c73691abc4ba8ff9` |
| business/templates/caption_game_feature.txt | 280 | `3f392a14c034ed2a25dcf64fb7f9968d` |
| business/templates/caption_write_up.txt | 273 | `5008675a0129668c5ead09e2a0d64844` |
| business/templates/carousel_game_feature.md | 1,552 | `1754df11905fabe4354ecf4416d555a5` |
| business/templates/carousel_write_up.md | 1,604 | `5e5f16ff05112f5f6f708aad276de43b` |
| business/templates/dm_big_game.txt | 286 | `8f089eccd0b7e7b50322b8d2d458e003` |
| business/templates/dm_delivery.txt | 191 | `4560796c67d06f010727a979ce533105` |
| business/templates/dm_follow_up.txt | 203 | `a8ca706ec693c41e6b85b854920d5c3a` |
| business/templates/dm_inbound_package.txt | 469 | `d8c05a09a89e0dbeb5063d94741a63fe` |
| business/templates/email_big_game.txt | 413 | `accec135fd4f0f863e05eb37c12e6e3a` |
| business/templates/email_follow_up.txt | 264 | `5aa9e2eede62f383d24675ee6c9ae59f` |
| business/test_dashboard.py | 2,440 | `4e92fb8f70d10537cc1195f8c04d17d7` |
| business/test_outreach_queue.py | 7,180 | `a1bbbcabe051206fce1baf14d0602747` |
| cloud/handles.json | 1,225,379 | `1e366733ad7620c7f79be3a52da49b35` |
| data/MASTER-SPLIT-NOTE.md | 991 | `8c620fc50fd28327589b722d1e1383ed` |
| docs/COVERAGE-REPORT.md | 11,641 | `6dedb3544b0b4d9b17072292cefdc208` |
| docs/PRODUCT-README.md | 10,167 | `d6efb2991515e7ac71de340feba79bef` |
| docs/import-report.json | 11,730 | `c4fdd37fde3d2123ec820a4b2515d8c5` |
| product/handle_index.py | 31,693 | `944d441f770e13ba53663bd5a8e2117a` |
| product/test_handle_index.py | 9,920 | `78bb20d9d0eed0c2bfd9974149807311` |
| status.json | 22,066 | `62c5177f56516b30db9c21efbd58dd70` |
| tools/build_master.py | 8,936 | `00fd35102944b9691fd5e0a72fa970c1` |

## Chunk 2 — master part 1/2

| File | Bytes | md5 |
|---|---:|---|
| data/master-handles-part1.csv | 2,653,783 | `a2c5cb67ea4d8d8f4b4282ec22f5c69a` |

## Chunk 3 — master part 2/2

| File | Bytes | md5 |
|---|---:|---|
| data/master-handles-part2.csv | 2,654,105 | `25d424a30ce7a8ed56a8deffea27bc33` |
