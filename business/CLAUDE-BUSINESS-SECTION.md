<!-- Merge into CLAUDE-ULTRACODE-PROMPT.txt as a new section. -->
## Business automation (outreach queue, dashboard, fulfillment)

Design + working stdlib code live in `business/` — read
`BUSINESS-AUTOMATION.md` first, then wire it in; do not reinvent it.

Build, in this order:
1. Nightly picks export (player, school, division, gender, handle, tier,
   pts/reb/ast/stl/blk, opponent, game_date, game_id) feeding
   `business/outreach_queue.py`. Two ET runs (01:00 early, 07:00
   final), idempotent by game_id, per-game retry/skip, quality gates
   (finals only, stat sanity, tier present), morning run summary split
   men/women per division. Alert if ready-tier count drops >30% vs
   7-day median or a division/gender goes missing.
2. Morning one-tap queue page: ranked cards (handle link, school,
   stat line, READY/CHECK tier badge, offer+price, editable draft),
   buttons [Copy + open profile] [Sent] [Skip] [Opt-out], keyboard
   c/s/x. Check-first cards require an explicit "handle verified" tap
   (evidence link shown) before Copy unlocks. Header: queue count vs
   daily cap, yesterday reply/opt-out rates, fulfillment slots left.
3. Append-only event log written by every UI action
   (date,event,player,handle,division,gender,channel,trigger_type,
   offer,amount; drafted/sent/replied/package_sent/paid/posted/
   opt_out/closed_lost) feeding `business/dashboard.py`; render
   its Markdown in the page header / weekly report.
4. Fulfillment queue: paid orders FIFO with SLA, intake fields
   (name/school/jersey/game/film-or-pictures/handle), edit checklists
   and caption/carousel templates from `business/templates/`
   (brand: black/white, magenta #990D5B, Oswald/Arimo, RHM watermark).

Hard rules — enforce in code, never only in UI copy:
- A person sends every DM/email. Auto-replies OFF. No mass-DM
  automation, no Instagram scraping or login automation.
- Tier high/confirmed/sheet = send-ready; medium = check-first;
  unproven/blank = never drafted, never DM'd (verified-email exception
  only, not using the unproven handle).
- Max 2 cold touches per player per season; follow-up only on a new
  trigger game, ≥5 days later, no reply. Opt-outs permanent, all
  channels. Replied/converted players leave the cold queue.
- Daily send cap is a config value (start 40, max 60) tied to
  fulfillment capacity; overflow rolls to the next big game, it does
  not queue-jump or get sent anyway.
- One price source of truth. Brand guide: Game Feature $50, Write-Up
  $30; bot template says $70 — Nash confirms, then set it once in
  config and use it in drafts, page, and dashboard.
- Stats in drafts/captions/graphics come from box scores verbatim.

Keep `business/` tests green (`python3 -m unittest discover`)
and add tests for any rule you touch. Report queue counts
(ready/check/blocked with reasons), sends, reply/opt-out/close rates,
and revenue split by division/gender in every checkpoint.
