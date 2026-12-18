# RecruitHoops business automation — 6–10× throughput, safely

Design + working code in this folder. Nothing here sends a DM, scrapes
Instagram, or logs into anything. Automation prepares; **a person sends
every message**; auto-replies stay off. That is the rule that keeps the
@recruithoopsmedia account (85K followers, 6,544 posts at last capture)
alive — a restricted account kills the whole funnel, so volume is capped
by human-send speed and account health, never by how many drafts we can
generate.

**Price discrepancy to resolve first:** brand guide says Game Feature
**$50** / Player Write-Up **$30**; the bot's `templates/balled_out.txt`
says **$70** game feature. Code defaults to brand prices in one place
(`OFFERS` in `outreach_queue.py`). Nash confirms the live price once;
every draft, dashboard, and revenue number then agrees.

## 1. Where the 6–10× comes from

Supply is not the bottleneck. One night's picks list (top-5 scorers per
game + 10 reb / 7 ast / 4 stl / 4 blk, D1–D3 men + women) ran ~1,296
players on Dec 16, with ~1,149 ready-tier handles in the re-run. The
bottlenecks are (a) human minutes per outreach, (b) edit/fulfillment
minutes per sale, (c) follow-up discipline. Automation attacks all three:

| Step | Manual today (est.) | With this system | Speedup |
|---|---|---|---|
| Find player + stat + handle | 3–5 min | 0 (nightly picks + tiers) | — |
| Write the DM | 1–2 min | 0 (template, stat-filled) | — |
| Human verify + copy + send (ready tier) | included above | ~45–60 s | |
| Human check handle + send (medium) | — | ~90 s | |
| **Outreach total per player** | **4–7 min** | **~1 min** | **~5–7×** |
| Write-Up carousel | ~45 min | ~10 min (template + stat card) | ~4.5× |
| Game Feature edit | ~60–90 min | ~25–40 min (checklist, hook-first structure) | ~2.5× |
| Follow-up tracking | memory/spreadsheet | automatic (state file) | no leaks |
| Weekly funnel report | manual tally | `dashboard.py`, seconds | — |

Blended across outreach + fulfillment + reporting: **6–10×** at the same
headcount, with the send step still human.

### Throughput math (requests/day)

Human-send is the rate limiter, by design:

| Session | At 60 s/send (ready) | At 90 s/send (mixed w/ check-first) |
|---|---|---|
| 30 min | 30 sends | 20 sends |
| 60 min | 60 sends | 40 sends |
| 2 × 45 min | 90 sends | 60 sends |

Recommended operating point: **start 30–40 cold sends/day**, one morning
session. Scale toward 60/day only while reply rate holds and opt-outs
stay low (<2% of sends) with zero account warnings. Do **not** evade
limits with extra accounts or automation — that converts a throughput
problem into an account-loss problem. Email (verified school/roster
addresses only) is the pressure valve for overflow, not a second DM gun.

Revenue scenarios — *assumptions to validate in week 1–2, not promises*:

| Sends/day | Reply rate | Close of replies | Sales/day | AOV | Revenue/day |
|---:|---:|---:|---:|---:|---:|
| 40 | 10% | 20% | 0.8 | $40 | ~$32 |
| 40 | 15% | 25% | 1.5 | $45 | ~$68 |
| 60 | 15% | 25% | 2.25 | $45 | ~$101 |
| 60 | 20% | 30% | 3.6 | $50 | ~$180 |

Fulfillment ceiling: at ~30 min/Game Feature and ~10 min/Write-Up, one
editor clears ~8–12 orders/day. Outreach volume must stay under
`fulfillment_slots ÷ expected close rate` — selling faster than you can
post destroys the "posted fast" promise that closes the sale. The queue
cap (`--cap`, default 60) is where this is enforced.

## 2. Nightly box-score pull — schedule hardening

Current bot: nightly picks → page, tiers high=ready / medium=check /
unproven=listed-never-DM. Harden the run so the morning queue is never
empty, stale, or silently wrong:

- **Two runs, ET:** 01:00 early run (East/Central finals → draft queue v1)
  and 07:00 final run (West-coast late games, corrections → queue v2,
  deduped against v1 by game_id + player). Morning send session uses v2.
  Hook freshness target: DM within 12–24 h of the game.
- **Idempotent by game_id:** re-running a night overwrites, never
  duplicates picks, drafts, or touches. State mutations (mark-sent,
  opt-out) are append-only events, separate from generated queues.
- **Partial-failure tolerance:** per-game fetch with bounded retries +
  backoff; a failed game is logged to a retry list and skipped, never
  blocks the night. Respect source robots/ToS and rate limits; cache
  scoreboards; no Instagram scraping anywhere in the pipeline.
- **Data-quality gates before queueing:** final games only (no live
  partials), stat sanity (pts ≤ ~80, minutes ≤ 50+OT), duplicate player
  rows collapsed to best line, handle tier present, opponent/date filled.
  Failures go to a `blocked` list with reasons — visible, not silent.
- **Audit trail:** each night writes picks, queue CSV/JSON, blocked
  reasons, and run summary (games pulled/failed, picks, ready/check/
  unproven counts split men/women per division). Coverage regressions
  show up next morning, not next month.
- **Alerting:** if picks or ready-tier count drops >30% vs trailing
  7-day median, or a whole division/gender is missing, flag it in the
  morning queue header. Silent zero is the failure mode to kill.
- **Handle freshness:** tier comes from the master at queue time, not
  cached in picks. A handle demoted to unproven/wrong overnight must
  drop out of tomorrow's drafts automatically (it does — tier gating is
  in `build_queue`, re-evaluated every run).

## 3. Outreach: triggers → draft queue → human send

Implemented in `outreach_queue.py` (stdlib, tested). Pipeline states per
player: `found → verified → queued → drafted → sent → replied →
package_sent → closed_won / closed_lost / opted_out / no_reply_cooldown`.

**Triggers** (narrower than picks on purpose — cold DMs must be earned):
30+ pts, 25+ pts, double-double, triple-double, career high, weekly
honor, stat-stuffer (15 reb / 12 ast / 6 stl / 6 blk), all-around
(20+ pts with 8 reb or 7 ast). Priority score ranks the queue;
send-ready tier always outranks check-first.

**Offer mapping:** headline lines (30+, triple-double, career high,
28+ pts) → Game Feature $50; everything else → Write-Up $30. One offer
per draft; the inbound template (`templates/dm_inbound_package.txt`)
presents both when a player asks.

**Tier + channel rules (enforced in code, not UI):**
- high/confirmed/sheet + handle → `send_ready`, DM draft.
- medium + handle → `check_first`: human verifies the handle against
  school evidence before sending; never auto-ready.
- unproven/blank → **blocked, no draft, never DM.** Sole exception: a
  separately verified email address gets an email draft that does not
  use the unproven handle.
- Opted out → blocked permanently, all channels.
- Replied → leaves cold queue for the conversation queue.
- Converted → no more cold outreach (repeat business is a human call).

**Touch discipline:** max **2 cold touches per player per season**.
Follow-up (#2) requires a *new* trigger game ("another big one"), ≥5
days since touch #1, and no reply; its copy includes an explicit stop
line. After #2: cooldown to next season. State lives in
`outreach-state.json` (`--mark-sent`, `--opt-out`, `--record-reply`,
`--record-conversion`); the queue builder reads it every run, so caps
survive restarts and operator changes.

**Morning one-tap UI spec** (for Claude to build on the bot page):
ranked card list, one player per card — photo/handle link, school,
division/gender, stat line, tier badge (READY green / CHECK amber),
offer + price, draft text pre-filled and editable, buttons:
`[Copy + open profile] [Sent ✓] [Skip] [Opt-out]`. Check-first cards
show the evidence link and require an explicit "handle verified" tap
before Copy unlocks. Header shows: queue count, cap, yesterday's
reply/opt-out rates, fulfillment slots remaining. Keyboard: `c` copy,
`s` sent, `x` skip — a 60-send session should never touch the mouse.
Every button writes an event row (see §5); "Sent" is the only thing
that increments touches, and it records exactly what was sent.

**Conversion flow:** reply → human conversation with
`dm_inbound_package.txt` as the pricing draft → payment link → intake
(name, film/pictures, game) → fulfillment queue (§4) → collab post →
`dm_delivery.txt`. Package-sent and paid are logged events; unpaid
package interest gets one human follow-up, not an automated drip.

## 4. Video/clips workflow

`intake → edit checklist → caption → collab queue`, templates in
`templates/carousel_game_feature.md` and `templates/carousel_write_up.md`
(brand: black/white, magenta #990D5B accent only, Oswald uppercase,
Arimo body, white RHM diamond watermark top-left, white rounded headline
banner, black ALL-CAPS + 🔥😳👀).

- **Intake:** payment confirmed → form/DM collects name, school, jersey
  number, game + opponent, film link or pictures, handle. Auto-check:
  handle matches queue tier record; jersey/school match roster. Mismatch
  = human resolves before editing, never guess.
- **Edit queue:** FIFO by payment time, SLA shown per order ("posted
  fast" is the product). Game Feature structure: best play 0–2 s hook,
  6–10 plays, stat card, end card. Write-Up: 5-slide carousel (cover,
  stat line, story, season context, CTA).
- **Caption:** `caption_game_feature.txt` / `caption_write_up.txt`,
  stat-filled, third-person impact framing, 0–4 hashtags, collab does
  distribution.
- **Collab queue:** post → collab invite to verified handle only →
  delivery DM → log `posted` event with post URL. Unaccepted collab
  after 48 h gets one human nudge.
- **Website video section:** embed/link reel URLs (no downloading via
  scraping — against bot rules). Seed from EXAMPLES.md top performers:
  Michigan-at-Mackey narrative reel, Mikey Williams scoring clinic,
  Kiyan Anthony dunk; write-up carousels (San Diego guard vs USC,
  Jaden Calloway, Adebayo, Bilal Abdur-Rahman, Chiante' Tramble).
  Layout: black bg, Oswald headings, magenta CTA to products; refresh
  monthly from the `posted` log's best performers.

## 5. Business dashboard

`dashboard.py` (stdlib, tested) aggregates the queue + an append-only
event log (`date,event,player,handle,division,gender,channel,
trigger_type,offer,amount`; events: drafted/sent/replied/package_sent/
paid/posted/opt_out/closed_lost) into Markdown + JSON:

- Funnel counts and rates: reply %, close % of replies and of sends,
  opt-out % (the health metric — spike = cut volume, tighten triggers).
- Economics: revenue, orders, AOV, revenue per send / per reply.
- Splits by division, gender, offer, trigger, channel — this is how
  hooks get A/B tested with real data (e.g. D2/D3 vs D1 reply rates,
  30-piece vs double-double hooks, DM vs email).
- Daily series + today's queue summary (ready/check/blocked reasons,
  pipeline value upper bound).
- Revenue hooks for later: payment-provider webhook → `paid` event;
  post URL + engagement snapshot → `posted` event; weekly auto-report
  appended to the morning queue header. No new data collection on
  players beyond what the funnel itself generates.

## 6. Guardrails (non-negotiable)

1. A person presses Send on every DM/email. Auto-replies OFF. No bulk
   or automated mass DM, no scraping, no Instagram login automation.
2. Unproven handles are never DM'd; mediums are checked first, every
   time, against school-tie evidence.
3. Max 2 cold touches/player/season; follow-up only on a new big game;
   opt-outs permanent and honored across channels.
4. Stats in drafts/captions/graphics come from box scores verbatim —
   no invented numbers, honors, or career highs.
5. Volume follows account health: warnings, restriction, or opt-out
   spike → halve volume immediately, investigate before resuming.
6. Prices/offers stated in drafts must match the live offer; one config
   source of truth (resolve the $50 vs $70 question above).

## 7. Phased roadmap

- **Phase 0 (now, done here):** queue builder + state + templates +
  dashboard + tests; sample data smoke-tested. Nash resolves price.
- **Phase 1 (Claude, days):** wire picks export → `outreach_queue.py`
  into the nightly run; morning one-tap page (§3 spec); event log
  written by UI buttons; two-run schedule + quality gates (§2).
- **Phase 2 (week 1–2 of sending):** 30–40 sends/day, log everything,
  dashboard review every morning; validate reply/close assumptions;
  A/B two DM hooks; tune trigger thresholds by division/gender splits.
- **Phase 3:** fulfillment queue with SLA + intake form; carousel/reel
  template production (batch stat cards from box scores); website video
  section from posted-log winners.
- **Phase 4:** scale to cap (60/day) only on healthy metrics; email
  channel for verified addresses; repeat-buyer and team/coach packages
  as human-led upsells; weekly report automation.

## Files in this folder

- `outreach_queue.py` — triggers, tier gating, touch caps, drafts (CLI).
- `dashboard.py` — funnel/revenue aggregation (CLI, Markdown + JSON).
- `templates/` — DM (big game, follow-up, inbound, delivery), email
  (big game, follow-up), captions, carousel/reel production templates.
- `test_outreach_queue.py`, `test_dashboard.py` — 25 tests, stdlib.
- `examples/` — sample picks/events + generated queue/dashboard.
- `CLAUDE-BUSINESS-SECTION.md` — snippet to merge into the ultracode prompt.
- `README.md` — quickstart commands.
