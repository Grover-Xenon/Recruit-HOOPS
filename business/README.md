# RecruitHoops business automation — quickstart

Design: `BUSINESS-AUTOMATION.md`. Claude merge snippet:
`CLAUDE-BUSINESS-SECTION.md`. Stdlib only; nothing sends anything.

```bash
cd business

# Build today's draft queue from nightly picks (CSV/JSON with handle tiers)
python3 outreach_queue.py --picks examples/picks-sample.csv \
  --state outreach-state.json --out-prefix queue-2026-12-18 \
  --templates templates --cap 40 --today 2026-12-18

# After the human send session, record what was actually sent
python3 outreach_queue.py --state outreach-state.json \
  --mark-sent queue-2026-12-18.json

# Record outcomes as they happen
python3 outreach_queue.py --state outreach-state.json --opt-out ig:somehandle
python3 outreach_queue.py --state outreach-state.json --record-reply ig:somehandle
python3 outreach_queue.py --state outreach-state.json --record-conversion ig:somehandle

# Dashboard from the event log + today's queue
python3 dashboard.py --events examples/events-sample.csv \
  --queue queue-2026-12-18.json --out dashboard.md --json-out dashboard.json

# Tests
python3 -m unittest discover -v
```

Picks columns: `player_name,school,division,gender,handle,confidence`
(high/medium/unproven), `possible_handle,pts,reb,ast,stl,blk,opponent,`
`game_date,game_id,email,email_verified` (+ optional `career_high`,
`honor`, `offer`). Events columns: see `dashboard.py` docstring.

Guardrails are enforced in code: unproven never drafted, medium
check-first, opt-outs permanent, max 2 cold touches/season, follow-up
only on a new big game ≥5 days later. A person sends every message.
