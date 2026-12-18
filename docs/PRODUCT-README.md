# RecruitHoops — Handle Index & Coverage Product

**Snapshot `sync-2026-12-18.4` (local, not yet pushed) · 2026-12-18 · Private repo `Grover-Xenon/Recruit-HOOPS`**

Every D1–D3 men's and women's college basketball player who has played minutes
this season, matched to an evidence-verified Instagram handle — or honestly
labelled check-first, (unproven), or blank. The bot picks each night's
standouts; a person sends every DM. Accuracy beats coverage, always.

| | |
|---|---|
| Master universe | **36,116 players** (18,981 men · 17,135 women) |
| Verified found (high+medium) | **9,919** — 9,052 high · 867 medium · 81 unproven (not found) |
| Effective-known (incl. bot-known by ID) | **15,365 (42.5%)** |
| Dec 16 live re-run | **1,150 ready / 87 check / 1 unproven / 58 none** of 1,296 listed |
| Tests | **164 — 113 bot + 26 index + 25 business, all passing** |
| Lookup speed | **~8 µs/player** after a ~0.6 s index build |

---

## Coverage — the number that matters (≥10 minutes/game)

Nash's target: **95% of everyone playing ≥10 mpg, in every division/gender.**
Low-minute bench players are explicitly out of the denominator.

| Group | ≥10 mpg denom | Effective-known | Eff. % | Gap to 95% | Needs handle |
|---|---:|---:|---:|---:|---:|
| D1M | 4,456 | 3,469 | **77.85%** | 765 | 987 |
| D1W | 3,908 | 3,095 | **79.20%** | 618 | 813 |
| D2M | 3,249 | 1,455 | 44.78% | 1,632 | 1,794 |
| D2W | 3,514 | 1,330 | 37.85% | 2,009 | 2,184 |
| D3M | 4,053 | 1,322 | 32.62% | 2,529 | 2,681 |
| D3W | 4,272 | 1,101 | 25.77% | 2,958 | 3,142 |
| **ALL** | **23,452** | **11,772** | **50.20%** | **10,508** | **11,601**¹ |

¹ Needs-handle = blank not known in bot; plus 79 unproven ≥10 mpg (81 master rows, all D3) to prove/reject, not counted.
Registry-only D1 (excluding cameo/non-registry rows) is already
**D1M 90.92% / D1W 85.54%** effective — always say which denominator you mean.
Full-universe found % (27.5%) is *not* comparable to the old 13+ PPG sheet's
96.6%; different denominator, deliberately.

Master by group (rows / high / medium / unproven / blank):
D1M 6,700/2,179/247/0/4,274 · D1W 5,346/1,906/204/0/3,236 ·
D2M 5,077/1,281/116/0/3,680 · D2W 5,130/1,189/76/0/3,865 ·
D3M 7,204/1,343/116/51/5,694 · D3W 6,659/1,154/108/30/5,367.
One master high is not importable and is never guessed: Kareem Thomas,
Seton Hall, `reemthomas_.` (trailing period is not a legal handle) —
importable high = 9,051 until re-searched.

## Tiers — what a human may do with each handle

| Tier | Code | Counted found | Rule |
|---|---|---|---|
| **high** | `l` ready | ✅ | Content ties account to exact player **and** school: uniform/jersey/highlight posts, team/teammate tags, co-author posts, official school/NIL page, signing post |
| **medium** | `r` check-first | ✅ | Strong content match to the person, no school tie (or school content, no person tie). Person reviews before DM. Upgrades to high **only** on a second independent school tie |
| **unproven** | `u` listed "(unproven)" | ❌ never | Name-only candidate in `possible_handle`, reason recorded. Never ready, never check, no Copy button, **never DM without human proof** |
| **blank** | — none | ❌ | Nothing provable found. Never guessed, never backfilled from a generator |

Filter on **`confidence`, never `status`** — the one import trap that has
bitten before. A `possible_handle` without `confidence=unproven` is a stale
queue guess and is never imported.

## Quickstart

```bash
pip install requests                      # the bot's only dependency
python -m unittest discover -s tests      # 113 tests
# master ships split in repo: cat data/master-handles-part1.csv data/master-handles-part2.csv > data/master-handles.csv
python cloud/import_master.py data/master-handles.csv          # dry run
python cloud/import_master.py data/master-handles.csv --apply  # idempotent merge
python cloud/coverage.py --sheet data/master-handles.csv
python cloud/run_cloud.py --day 2026-12-16 --out report.html
# -> 1,296 listed = 1,149 ready / 88 check / 0 unproven / 59 none

# Handle index (this package, stdlib only):
cd product && python -m unittest test_handle_index             # 26 tests
cd .. && python product/handle_index.py --master data/master-handles.csv \
    --handles cloud/handles.json --bench
python product/handle_index.py --master data/master-handles.csv \
    --candidates "Jane Doe" --jersey 23    # ranked LEADS, unverified
```

```python
import sys; sys.path.insert(0, 'product')
from handle_index import HandleIndex, classify_tier
idx = HandleIndex.from_master_csv("data/master-handles.csv")
p = idx.lookup("Jane Doe", school="State U", gender="W", division="1")
p.tier, p.handle, p.url, p.counted_found     # tier gates every DM decision
idx.lookup_handle("@janedoe23")              # reverse: who is this? (>1 = conflict)
idx.candidates("Jane Doe", jersey=23)        # lead_only=True, evidence-check first
classify_tier({"team_tag": True, "jersey_match": True})   # -> high / ready
classify_tier({"name_only_candidate": True})              # -> unproven / never DM
```

## Architecture

```
ESPN + NCAA feeds ──> cloud/picks.py ──> standouts ──> cloud/match.py ──> private report page
(site.api.espn.com,    top-5 + stat       (name+school   O(1) find()        person copies,
 sdataprod.ncaa.com)   thresholds)        +div+gender)   tier codes l/r/u   person sends
                                              ▲
data/master-handles.csv ──> cloud/import_master.py ──> cloud/handles.json
(36,116 rows, confidence-   idempotent, conflict-      handles by ID +
 filtered, evidence trail)  reporting, never drops     names + ask list
                                              ▲
search batches (4 channels, conference→team, M/W) ── merge ──┘
product/handle_index.py: O(1) player↔handle index, pattern index,
ranked candidate leads (model weights), classify_tier() evidence rules.
```

Ownership: Muse = handle data/verification/status; Claude = bot code/tests;
Nash = decisions + every DM. Data and code PRs never mix. Full protocol:
`SYNC-PROTOCOL.md`; paste-anytime handoff: `CLAUDE-ULTRACODE-PROMPT.txt`
(repo root, v2 + business section). Business automation: `business/`
(design `business/BUSINESS-AUTOMATION.md`, 25 tests).

## Benchmarks (this machine, 2026-12-18; order of magnitude is the contract)

| Operation | Master only (36,116) | Master + handles.json (41,822 entries¹) |
|---|---:|---:|
| Index build | 565 ms | 596 ms |
| Player → handle lookup | **8.4 µs** | 8.1 µs |
| Handle → player (reverse) | **2.3 µs** | 2.2 µs |
| Candidate leads, top-25 | **0.41 ms/player** | 0.42 ms/player |

¹ 36,116 master rows + 5,706 handles.json-only entries; 14,460 unique handles
indexed. A full nightly board (~1,300 standouts) resolves in ~11 ms of lookup.
Candidate generation for a 300-player search batch: ~0.12 s.

Candidate model honesty: patterns are learned from 6,204 high-confidence
train handles (`first+last` 9.4%, `first.last` 7.3%, `first_last` 4.9%, …;
school-token handles only 0.7% — players use personal handles). Held-out
hit@1 = **10.2%**, hit@10 = **31.5%**, hit@all ≈ 52.8%. Leads save guessing
variants; they are **never** evidence and never imported unverified.

## Error-proof import guarantees

- **Confidence-filtered, never status**; spelling variants normalized
  (`Women`/`F`, `Division 2`/`1.0`, `HIGH`, bare `instagram.com/handle`).
- **Idempotent**: re-running `--apply` on the same master writes a
  byte-identical `handles.json`. Dry-run first, always available.
- **Nothing dropped**: existing by-ID entries survive every merge;
  likely/confirmed entries are never silently overwritten — conflicts are
  reported with both handles named and the existing entry kept.
- **Tier sweeps**: a handle claimed only as unproven is swept to `u`
  wherever it sits ready/sheet/check, so it can never be handed out ready;
  medium-only handles sweep to `r`. Unproven joins the ask list, never ready.
- **Identity safety**: Jr/Sr teammates never merge or share a ready handle;
  `IV Pettit` keeps his name; accents/mojibake fold correctly (`Acuña`);
  ambiguous name-only matches return *no answer*, not a guessed player;
  malformed index entries cannot produce a wrong handle.
- **Fail-safe publishing**: if a score source fails, the page keeps the
  last good night (exit 3, writes nothing).
- ⚠️ Do **not** run `cloud/build_bundle.py` / `cloud/new_list.py` over the
  master-imported index until the PC database catches up — they rebuild
  from the v3 sheet and would erase master additions. `import_master.py`
  is the update step. The six school box-score URLs are a flagged
  exception to the two-site rule, pending Nash's decision — not silently
  removed or expanded.

## Roadmap to 95% (honest)

1. **D1 first (gap 768 M / 627 W).** Registry D1 is at ~91%/86% effective;
   finishing the ≥10 mpg D1 queue plus medium-upgrade passes is the shortest
   path to two groups at 95%. Expected yield is highest here
   (first-attempt find rate ~42–46% D1 vs ~8% D3).
2. **D2 (gap 1,639 / 2,015), then D3 (gap 2,796 / 3,245)** — conference by
   conference, team by team, M/W, small batches, 4-channel search
   (official pages → web search → team/teammate graph → pattern leads),
   medium-upgrade pass at each conference completion. D2/D3 require finding
   91–94% of their remaining ≥10 mpg queue: a multi-pass grind with
   decaying yield (model plateau estimates well under 95% at observed
   decay), so progress is reported as closing gap per group, never promised
   as a date.
3. **Every batch**: merge → import (dry, then apply) → 164 tests →
   coverage → Dec 16 sim (ready/check never go down) → `status.json` +
   coverage report updated in the same commit → chunked GitHub push,
   verified in-repo before claiming sync.
4. **Quality gates that never move**: evidence per handle, blank over
   guessed, unproven excluded from found, zero approval-card Instagram
   calls, no login/scraping, a person sends every DM.

*Numbers refresh from `status.json` before quoting. If this README and
`status.json` disagree, `status.json` is newer and wins.*
