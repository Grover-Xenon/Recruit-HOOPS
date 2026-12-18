# Codex / Claude collaboration tasks — RecruitHoops

Repo: Grover-Xenon/Recruit-HOOPS (main). Ownership: Muse = handles/data/verification/status; Claude = bot integration (ultracode prompt in CLAUDE-ULTRACODE-PROMPT.txt); Codex = code review + pipeline hardening; Nash = decisions, Allow taps, sends every DM.

## Current state (2026-12-18 ~16:17 EST)
- Master 10,970 found (10,038 high / 932 medium / 88 unproven), 36,116 rows.
- >=10 mpg effective: D1M 83.39% gap 518, D1W 84.67% gap 404, D2M 49.83%, D2W 43.23%, D3M 33.90%, D3W 27.48%. Target 95% each, D1 first.
- Winning channel: caption/tag/co-author mining of official signed/committed/honors posts (44-86% yield), social search paced 25s/player (429 if rapid). Web search dead for handles. Bulk roster/NIL 1.8% killed.
- Tiers: high ready, medium check-first, (unproven) listed never counted/DM'd, blank none. Filter on confidence, never status.

## Codex tasks (pick up in order)
1. Review cloud/import_master.py + tools/build_master.py merge integrity: pending != blank, conflicts, shared handles, alias columns, idempotency. Add tests.
2. Handle index (product/) speed + candidate ranking precision@k on held-out found set.
3. Business outreach queue (business/): human-taps-Send, auto-replies off, opt-outs, funnel dashboard. Nothing sends automatically.
4. Dec 16 sim + nightly run hardening, page tier display (unproven labelled, no copy button).
5. Data quality: D1 queue contains non-D1 schools mislabeled in mpg join; propose denominator audit without changing counts silently.

## Skills scheme (search/merge/verify)
Custom skill: batch_handle_lookup (Muse workspace). Scheme any agent can run:
- Queue: >=10 mpg missing, model-ranked p_next_attempt, small batches of 50, exclusive ownership per file/slice.
- Search: 1 social search/player, 25s pacing, direct-open official posts for caption tags/co-authors; signed/committed/honors/teammate/recruitment facets.
- Evidence tiers as above; pending preserved on 429; never guess.
- Merge: build_master.py (recheck-*-filled.csv glob, higher tier wins, conflicts logged), import_master.py idempotent, tests, coverage join vs mpg.csv, report finds/hr vs required.
- Hard rules: zero instagram-cli/approval IG calls, no IG login/scraping/alt accounts, human sends every DM.

Public skill sources: only adopt with license/attribution checked; our scheme above is original, informed by measured yields.
