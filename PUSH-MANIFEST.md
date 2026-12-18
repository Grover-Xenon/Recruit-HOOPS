# Push manifest — sync-2026-12-18.1 (NOT pushed)

Batched GitHub push to `Grover-Xenon/Recruit-HOOPS` (main) pending
**Nash Allow**. Nothing was pushed by the checkpoint merge.
Last pushed snapshot was sync-2026-12-17.1; .2, .3, and this .1 are
local only, so the pusher should diff the full set below against the
repo and push only differing files, batched to minimize Allow taps
(suggested chunks: core code/docs, then `data/master-handles.csv`,
then `lists/2-fill-next-whole-season.csv`).

Excluded from the push: `data/recruithoops-master.xlsx` (binary;
`data/master-handles.csv` is canonical in the repo), `__pycache__/`.

## Changed in this checkpoint (2026-12-18.1)

| File | Bytes | md5 |
|---|---:|---|
| CHANGELOG.md | 10,796 | `e5a9c63cdbffd7252dd3cfe02cc95b1d` |
| SYNC-PROTOCOL.md | 13,246 | `bb25fe029724343439c0c3614e2da268` |
| cloud/handles.json | 1,187,684 | `03e5113f652ff4d9c259ad62c6c6e254` |
| data/master-handles.csv | 5,233,775 | `26e37c5c8d48623ac70ff3e89de3489a` |
| docs/COVERAGE-REPORT.md | 10,920 | `d843492cc55517cc7bacc7cbf683205f` |
| docs/import-report.json | 11,674 | `59830f2570a1ac409282f1bec144ce83` |
| status.json | 18,689 | `f652f5c7be6c3c7f00d1a08f3e933cca` |
| tools/build_master.py | 8,771 | `7424cd084040972085b623301352ce10` |
| PUSH-MANIFEST.md | (this file) | — |
| data/recruithoops-master.xlsx (excluded, binary) | 5,631,904 | `c8dbc877919a24536cd0e1558f36c7f2` |

## Full push set (66 files + this manifest, 9,919,549 bytes excl. manifest)

| File | Bytes | md5 |
|---|---:|---|
| .gitignore | 806 | `6cdb41c911817fc0af7da0f674563391` |
| CHANGELOG.md | 10,796 | `e5a9c63cdbffd7252dd3cfe02cc95b1d` |
| CLAUDE-ULTRACODE-PROMPT.txt | 10,394 | `4d4d927274d953b9563e4cce77121795` |
| README.md | 8,721 | `c5f935594db855cf20536edd62ef6c65` |
| START-HERE-MUSE.md | 6,088 | `f076585f7d1587a44df2d0d07f6c864a` |
| SYNC-PROTOCOL.md | 13,246 | `bb25fe029724343439c0c3614e2da268` |
| cloud/audit.json | 890 | `54448191decaeefa6e536a9cc9527130` |
| cloud/build_bundle.py | 5,318 | `41b360eddd7506fe34489acc5add299c` |
| cloud/coverage.py | 7,818 | `9fc74f25b6ce551adc960810a4bf077b` |
| cloud/fill_database.py | 6,373 | `5a129051b742b2bac9513a1493ee16bd` |
| cloud/handle_review.json | 406 | `cc63ceec05acabca45fe4cc0be4468ba` |
| cloud/handles.json | 1,187,684 | `03e5113f652ff4d9c259ad62c6c6e254` |
| cloud/import_master.py | 19,880 | `a38970ad9ffe35d712b015bea9e5088b` |
| cloud/match.py | 10,043 | `a5ebea7d35ca7f90ce0bda3505cdb9c8` |
| cloud/missing_list.py | 6,052 | `13a953361c7351ef3182c899287d8882` |
| cloud/new_list.py | 11,090 | `8dc250621ec04b29efddb1b9d99394a0` |
| cloud/page.html | 17,519 | `8535f3dc114411b808e57973479aaf92` |
| cloud/picks.py | 1,215 | `ce29574718f694c640e3ce3f38d2f0b7` |
| cloud/retired_handles.json | 850 | `7fb2215fdc22d392b76d444f6c139f80` |
| cloud/run_cloud.py | 15,622 | `e307aefdc50ac85226eef93abf7ad3eb` |
| cloud/school_aliases.json | 1,067 | `f5762bc70e76e00265eb826730aab41f` |
| cloud/sheet_match.py | 15,553 | `e75be9a02b953d3bbacb2117a36a89a3` |
| cloud/static.json | 28,553 | `7382613deae17de4267ff78f9f6d6906` |
| config/schools_all.json | 648,154 | `79c34e243fe3994d0628cb48a61610a9` |
| data/master-handles.csv | 5,233,775 | `26e37c5c8d48623ac70ff3e89de3489a` |
| data/nash_handles.csv | 678,891 | `4e3b6190136cf57e3b848c59e24d9b6b` |
| docs/BOT-README.md | 6,507 | `d77ee01e7ec681bb4baf733e58911293` |
| docs/CHANGES.md | 7,341 | `b69d03e932adcc3f9dc62bfc08f7229a` |
| docs/CODE-REVIEW.md | 12,024 | `7c7aec61742b1cd489ad23c974fd7ce0` |
| docs/COVERAGE-REPORT.md | 10,920 | `d843492cc55517cc7bacc7cbf683205f` |
| docs/INTEGRATION-CHECKPOINT.md | 8,537 | `714a4923d821399bc0f60dbb78ed049a` |
| docs/import-report.json | 11,674 | `59830f2570a1ac409282f1bec144ce83` |
| import_nash_csv.py | 17,578 | `e9e2c0f317d7b873c207f2b21c218188` |
| lists/1-fill-first-last-night.csv | 125,857 | `9d892d69a3556370a32584853ffe49a1` |
| lists/2-fill-next-whole-season.csv | 1,524,443 | `35f86e53f1f155786dd55f88860ab71b` |
| lists/import-report.md | 5,544 | `3148fa840831f1f98e44e4a3e8773b16` |
| recruit_hoops/__init__.py | 86 | `1f446a6e0c40746012196002d74861f0` |
| recruit_hoops/analytics.py | 923 | `d25cf94517af5eb9b8e03b925fe73ac8` |
| recruit_hoops/college.py | 21,356 | `0d28f2e759f1da9c75295a08345a7a65` |
| recruit_hoops/espn.py | 7,489 | `5f173ee1a1026cc6191fe1f4299ed02f` |
| recruit_hoops/file_lock.py | 1,254 | `e661cb837ef811a6397fa96c61f1d19c` |
| recruit_hoops/finder.py | 10,279 | `37b3b7736254330aa7ba4018ba1b0437` |
| recruit_hoops/handles.py | 25,802 | `c758b1a16c59fb1b30345e57bbf630cd` |
| recruit_hoops/http.py | 4,189 | `2cea34a45df691000992f66bb3c2ad99` |
| recruit_hoops/instagram_source.py | 5,311 | `70cac866d660c689bc2332d54856bd46` |
| recruit_hoops/models.py | 1,416 | `172d31aaacdba48ae43e37f246eb97e8` |
| recruit_hoops/players.py | 9,443 | `0bd9dea4a9000bfed170758937e9aa4f` |
| recruit_hoops/polite.py | 8,228 | `e202c5dd2fda30be7036b2aabd055ece` |
| recruit_hoops/registry.py | 3,276 | `6473239b46921128c6602c5857c6e560` |
| recruit_hoops/rosters.py | 6,855 | `c45497ed60d2e9c782a03c0ac7841e89` |
| recruit_hoops/school_box.py | 7,693 | `afa636d34acbc701db5b092a87aed793` |
| recruit_hoops/selection.py | 696 | `3f44224bb2a52f77dbbc09f28928c5c0` |
| recruit_hoops/stat_quality.py | 707 | `0757e375cba42cba92e0ba47fcb0b8cc` |
| recruit_hoops/storage.py | 1,067 | `d943cedbe21c8b3b8738792361839861` |
| recruit_hoops/timeutil.py | 1,702 | `6d672c922bd44d45f825c37f7cb34216` |
| recruit_hoops/worklist.py | 10,469 | `fdde8eb0ff9ddb3997cd8ecad5af050a` |
| status.json | 18,689 | `f652f5c7be6c3c7f00d1a08f3e933cca` |
| templates/balled_out.txt | 444 | `4e838c2ab68adfa55553282a04ad3c45` |
| templates/balled_out_original.txt | 423 | `7078a4d125e984d1f1010d07d1842a10` |
| tests/test_cloud_runner.py | 15,507 | `edb353cb0a1a94dd63af87e34aea32e0` |
| tests/test_import_master.py | 11,573 | `368dd10814c747d3e7a12162243a7dca` |
| tests/test_matching_fixes.py | 17,510 | `94aee72cb4d0a7672509f2e26fa70dc0` |
| tests/test_new_list.py | 8,157 | `00ae3b897bc44b0209b6c36087358570` |
| tests/test_sheet_match.py | 16,127 | `c1776f42391d8e2c2bdb737d3d52800e` |
| tests/test_unproven_tier.py | 16,878 | `b29225669ed799091cfeddf65ee123a8` |
| tools/build_master.py | 8,771 | `7424cd084040972085b623301352ce10` |
| PUSH-MANIFEST.md | (this file) | — |
