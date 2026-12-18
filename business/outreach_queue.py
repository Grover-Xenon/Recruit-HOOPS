#!/usr/bin/env python3
"""RecruitHoops outreach draft queue. Stdlib only. Never sends anything.

Input : nightly picks (CSV or JSON) already matched to handle tiers.
Output: a ranked draft queue (CSV + JSON) for a human to copy/send, plus a
        blocked list explaining every suppression.

Guardrails enforced here (not left to the UI):
  * A person sends every DM/email. This module only drafts.
  * Tier high/confirmed/sheet  -> action "send_ready".
  * Tier medium                -> action "check_first" (verify handle first).
  * Tier unproven / blank      -> blocked, never drafted for DM. The only
    exception is a separately verified email address (email_verified=true),
    which does not use the unproven handle at all.
  * Opt-outs are permanent and block every channel.
  * Max 2 cold touches per player per season. Touch #2 (follow-up) requires
    a NEW trigger game, >=5 days since touch #1, and no reply.
  * Players who replied leave the cold queue (conversation queue instead);
    players who already bought are suppressed from cold outreach.

Prices are config, defaulting to the brand guide (Game Feature $50,
Write-Up $30). NOTE: the bot's templates/balled_out.txt says $70 for a game
feature -- confirm the live price and set it in one place (OFFERS / --config).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

OFFERS = {
    "game_feature": {"name": "Game Feature", "price": 50},
    "write_up": {"name": "Player Write-Up", "price": 30},
}
DEFAULT_EXAMPLE_URL = ""  # set per offer in config; never invent a link
MAX_COLD_TOUCHES_PER_SEASON = 2
FOLLOW_UP_MIN_DAYS = 5
DEFAULT_DAILY_CAP = 60

READY_TIERS = {"high", "confirmed", "sheet", "l", "c", "s", "ready"}
CHECK_TIERS = {"medium", "r", "check", "check_first"}
BLOCKED_TIERS = {"unproven", "u", "", "none", "blank", "wrong", "x"}

QUEUE_FIELDS = [
    "rank", "status", "action", "channel", "player_name", "school",
    "division", "gender", "handle", "instagram_url", "tier", "trigger_type",
    "game_date", "opponent", "stat_line", "offer", "offer_price", "score",
    "touches_before", "draft_subject", "draft", "blocked_reason",
]


def _num(row, *keys, default=0):
    for k in keys:
        v = row.get(k)
        if v not in (None, ""):
            try:
                return float(v)
            except (TypeError, ValueError):
                pass
    return default


def _truthy(v):
    return str(v).strip().lower() in {"1", "true", "yes", "y", "t"}


def _clean_handle(h):
    return str(h or "").strip().lstrip("@").strip("/").lower()


def normalize_tier(row):
    raw = str(row.get("tier") or row.get("confidence") or "").strip().lower()
    raw = raw.replace("(unproven)", "unproven").strip()
    if raw in READY_TIERS:
        return "high" if raw in {"high", "l", "ready"} else raw
    if raw in CHECK_TIERS:
        return "medium"
    return "unproven" if raw in {"unproven", "u"} else "none"


def player_key(row):
    """Stable identity for touch/opt-out state: handle if known, else name+school."""
    handle = _clean_handle(row.get("handle") or row.get("instagram_handle"))
    if handle:
        return f"ig:{handle}"
    name = re.sub(r"[^a-z0-9]+", "-", str(row.get("player_name") or row.get("name") or "").lower()).strip("-")
    school = re.sub(r"[^a-z0-9]+", "-", str(row.get("school") or "").lower()).strip("-")
    return f"name:{name}|{school}"


@dataclass
class Pick:
    row: dict
    pts: float = 0
    reb: float = 0
    ast: float = 0
    stl: float = 0
    blk: float = 0
    trigger_type: str = ""
    score: float = 0.0

    @classmethod
    def from_row(cls, row):
        p = cls(
            row=row,
            pts=_num(row, "pts", "points"),
            reb=_num(row, "reb", "rebounds"),
            ast=_num(row, "ast", "assists"),
            stl=_num(row, "stl", "steals"),
            blk=_num(row, "blk", "blocks"),
        )
        p.trigger_type, p.score = classify_trigger(p)
        return p

    @property
    def name(self):
        return str(self.row.get("player_name") or self.row.get("name") or "").strip()

    @property
    def first_name(self):
        return self.name.split()[0] if self.name else "there"

    @property
    def opponent(self):
        return str(self.row.get("opponent") or self.row.get("opp") or "").strip()

    @property
    def game_date(self):
        return str(self.row.get("game_date") or self.row.get("date") or "").strip()

    @property
    def game_id(self):
        return str(self.row.get("game_id") or "").strip() or f"{self.game_date}|{self.opponent}"

    def stat_line(self):
        parts = [f"{int(self.pts)} pts"]
        if self.reb >= 5:
            parts.append(f"{int(self.reb)} reb")
        if self.ast >= 4:
            parts.append(f"{int(self.ast)} ast")
        if self.stl >= 3:
            parts.append(f"{int(self.stl)} stl")
        if self.blk >= 3:
            parts.append(f"{int(self.blk)} blk")
        line = " / ".join(parts)
        if self.opponent:
            line += f" vs {self.opponent}"
        return line


def classify_trigger(p: Pick):
    """Return (trigger_type, priority score). '' trigger = does not qualify.

    Picks list (top-5 scorers + 10 reb/7 ast/4 stl/4 blk) is the supply;
    outreach triggers are deliberately narrower so cold DMs stay earned.
    """
    row = p.row
    doubles = sum(1 for v in (p.pts, p.reb, p.ast, p.stl, p.blk) if v >= 10)
    score = p.pts + 1.2 * p.reb + 1.5 * p.ast + 2.5 * p.stl + 2.5 * p.blk
    if _truthy(row.get("career_high")):
        return "career_high", score + 15
    if _truthy(row.get("honor")) or str(row.get("honor") or "").strip():
        return "honor", score + 12
    if doubles >= 3:
        return "triple_double", score + 15
    if p.pts >= 30:
        return "big_game_30", score + 10
    if p.pts >= 25:
        return "big_game_25", score + 6
    if doubles >= 2:
        return "double_double", score + 5
    if p.reb >= 15 or p.ast >= 12 or p.stl >= 6 or p.blk >= 6:
        return "stat_stuffer", score + 4
    if p.pts >= 20 and (p.reb >= 8 or p.ast >= 7):
        return "all_around", score + 2
    return "", score


def choose_offer(p: Pick):
    """Game Feature for headline lines (film sells itself); Write-Up otherwise."""
    if p.trigger_type in {"big_game_30", "triple_double", "career_high"} or p.pts >= 28:
        return "game_feature"
    return "write_up"


# ---------------------------------------------------------------- state ----
def empty_state():
    return {"players": {}}


def load_state(path):
    if path and Path(path).exists():
        return json.loads(Path(path).read_text())
    return empty_state()


def save_state(state, path):
    Path(path).write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def _player_state(state, key):
    return state.setdefault("players", {}).setdefault(
        key, {"touches": [], "opt_out": False, "replied": False, "converted": False})


def cold_touches(pstate, season):
    return [t for t in pstate.get("touches", [])
            if t.get("kind", "cold") == "cold" and t.get("season") == season]


def record_opt_out(state, key, when=None, note=""):
    ps = _player_state(state, key)
    ps["opt_out"] = True
    ps["opt_out_at"] = str(when or date.today())
    if note:
        ps["opt_out_note"] = note
    return ps


def record_reply(state, key, when=None):
    ps = _player_state(state, key)
    ps["replied"] = True
    ps["replied_at"] = str(when or date.today())
    return ps


def record_conversion(state, key, when=None, offer="", amount=None):
    ps = _player_state(state, key)
    ps["converted"] = True
    ps["converted_at"] = str(when or date.today())
    ps["converted_offer"] = offer
    if amount is not None:
        ps["converted_amount"] = amount
    return ps


def mark_sent(state, queue_rows, season, when=None):
    """Record human-confirmed sends. Only rows the human actually sent."""
    when = str(when or date.today())
    n = 0
    for r in queue_rows:
        if r.get("status") != "queued":
            continue
        ps = _player_state(state, r["_key"])
        ps["touches"].append({
            "date": when, "season": season, "kind": "cold",
            "channel": r.get("channel"), "trigger_type": r.get("trigger_type"),
            "game_id": r.get("_game_id"), "offer": r.get("offer"),
        })
        n += 1
    return n


# ------------------------------------------------------------ templates ----
class _Safe(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def render(template, values):
    return template.format_map(_Safe(values)).strip()


FALLBACK_TEMPLATES = {
    "dm_big_game": (
        "{first_name}, {stat_line} 👀 You balled out.\n\n"
        "We'd like to turn that game into a {offer_name} on Recruit Hoops Media — "
        "collab post with your account so it shows on your page too. ${offer_price}.\n\n"
        "Want me to send the details?"
    ),
    "dm_follow_up": (
        "{first_name}, another big one — {stat_line} 🔥\n\n"
        "Still open to a {offer_name} (${offer_price})? Collab post, posted fast. "
        "Reply and I'll set it up — or tell me to stop and I will."
    ),
    "email_big_game": (
        "Subject: {stat_line} — feature idea\n\n"
        "Hi {first_name},\n\n{stat_line} for {school} was different. "
        "Recruit Hoops Media makes {offer_name} posts for college hoopers "
        "(${offer_price}, collab post on Instagram).\n\n"
        "Want details? Reply here.\n\n— Recruit Hoops Media"
    ),
    "email_follow_up": (
        "Subject: Another big game — {stat_line}\n\n"
        "Hi {first_name},\n\nFollowing up once: {stat_line}. "
        "Still interested in a {offer_name} (${offer_price})? "
        "If not, reply 'stop' and we won't email again.\n\n— Recruit Hoops Media"
    ),
}


def load_templates(templates_dir=None):
    templates = dict(FALLBACK_TEMPLATES)
    if templates_dir:
        d = Path(templates_dir)
        for name in list(templates):
            f = d / f"{name}.txt"
            if f.exists():
                templates[name] = f.read_text().strip()
    return templates


def split_subject(text):
    if text.lower().startswith("subject:"):
        first, _, rest = text.partition("\n")
        return first.split(":", 1)[1].strip(), rest.strip()
    return "", text


# ---------------------------------------------------------------- queue ----
def build_queue(rows, state=None, season="2026-27", today=None,
                daily_cap=DEFAULT_DAILY_CAP, templates=None, offers=None,
                example_urls=None):
    """Return (queued, blocked). Queued rows are ranked and capped."""
    state = state or empty_state()
    templates = templates or load_templates()
    offers = offers or OFFERS
    example_urls = example_urls or {}
    today = today or date.today()
    if isinstance(today, str):
        today = date.fromisoformat(today)

    # Dedupe: one row per player, keep the best stat line.
    best = {}
    for row in rows:
        p = Pick.from_row(row)
        key = player_key(row)
        if key not in best or p.score > best[key][1].score:
            best[key] = (key, p)

    queued, blocked = [], []
    for key, p in best.values():
        row = p.row
        tier = normalize_tier(row)
        handle = _clean_handle(row.get("handle") or row.get("instagram_handle"))
        if tier in {"unproven", "none"}:
            # Possible handle is a lead for verification, never a DM target.
            handle_for_display = _clean_handle(row.get("possible_handle")) or handle
        else:
            handle_for_display = handle
        offer_key = str(row.get("offer") or "").strip() or choose_offer(p)
        offer = offers.get(offer_key, offers["write_up"])
        base = {
            "_key": key, "_game_id": p.game_id, "player_name": p.name,
            "school": str(row.get("school") or ""), "division": str(row.get("division") or ""),
            "gender": str(row.get("gender") or ""), "handle": handle_for_display,
            "instagram_url": f"https://www.instagram.com/{handle_for_display}/" if handle_for_display else "",
            "tier": tier, "trigger_type": p.trigger_type, "game_date": p.game_date,
            "opponent": p.opponent, "stat_line": p.stat_line(),
            "offer": offer_key, "offer_price": offer["price"], "score": round(p.score, 1),
            "draft_subject": "", "draft": "", "blocked_reason": "",
        }

        def block(reason, action="blocked"):
            blocked.append({**base, "status": "blocked", "action": action,
                            "channel": "", "touches_before": len(cold_touches(
                                state.get("players", {}).get(key, {}), season)),
                            "blocked_reason": reason})

        if not p.trigger_type:
            block("no_outreach_trigger")
            continue
        ps = state.get("players", {}).get(key, {})
        touches = cold_touches(ps, season)
        base["touches_before"] = len(touches)
        if ps.get("opt_out"):
            block("opted_out_permanent")
            continue
        if ps.get("converted"):
            block("already_converted_no_cold")
            continue
        if ps.get("replied"):
            block("already_replied_conversation_queue")
            continue
        if len(touches) >= MAX_COLD_TOUCHES_PER_SEASON:
            block("cold_touch_cap_2_per_season")
            continue
        is_follow_up = len(touches) == 1
        if is_follow_up:
            last = touches[-1]
            last_date = date.fromisoformat(last["date"]) if last.get("date") else None
            if last.get("game_id") == p.game_id:
                block("follow_up_needs_new_trigger_game")
                continue
            if last_date and today - last_date < timedelta(days=FOLLOW_UP_MIN_DAYS):
                block(f"follow_up_too_soon_min_{FOLLOW_UP_MIN_DAYS}_days")
                continue

        email = str(row.get("email") or "").strip()
        email_verified = _truthy(row.get("email_verified"))
        if tier in {"high", "confirmed", "sheet"} and handle:
            action, channel = "send_ready", "dm"
        elif tier == "medium" and handle:
            action, channel = "check_first", "dm"
        elif email and email_verified:
            # Verified school/roster email; unproven handle is not used.
            action, channel = "send_ready", "email"
        elif tier in {"unproven", "none"}:
            block("unproven_or_missing_handle_never_dm")
            continue
        else:
            block("missing_handle")
            continue

        values = {
            "first_name": p.first_name, "player_name": p.name,
            "school": base["school"] or "your school", "opponent": p.opponent,
            "pts": int(p.pts), "reb": int(p.reb), "ast": int(p.ast),
            "stl": int(p.stl), "blk": int(p.blk), "stat_line": p.stat_line(),
            "handle": handle_for_display, "offer_name": offer["name"],
            "offer_price": offer["price"],
            "example_url": example_urls.get(offer_key, DEFAULT_EXAMPLE_URL),
            "division_label": f"D{base['division']}" if base["division"] else "",
        }
        tname = f"{channel}_{'follow_up' if is_follow_up else 'big_game'}"
        subject, draft = split_subject(render(templates[tname], values))
        # Drop an empty example line rather than sending a dangling label.
        draft = re.sub(r"\n[^\n]*\{example_url\}[^\n]*", "", draft)
        draft = re.sub(r"\n{3,}", "\n\n", draft).strip()
        queued.append({**base, "status": "queued", "action": action,
                       "channel": channel, "draft_subject": subject, "draft": draft,
                       "is_follow_up": is_follow_up})

    # Ready before check-first, then best stat lines first.
    queued.sort(key=lambda r: (0 if r["action"] == "send_ready" else 1, -r["score"], r["player_name"]))
    overflow = queued[daily_cap:] if daily_cap else []
    queued = queued[:daily_cap] if daily_cap else queued
    for i, r in enumerate(queued, 1):
        r["rank"] = i
    for r in overflow:
        r.update(status="blocked", action="held_over_daily_cap",
                 blocked_reason="over_daily_cap_roll_to_next_big_game")
        blocked.append(r)
    for r in blocked:
        r.setdefault("rank", "")
    return queued, blocked


# ------------------------------------------------------------------- IO ----
def read_rows(path):
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text())
        return data if isinstance(data, list) else data.get("picks", [])
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def public_row(r):
    return {k: r.get(k, "") for k in QUEUE_FIELDS}


def write_queue(queued, blocked, out_prefix):
    out_prefix = Path(out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    csv_path = out_prefix.with_suffix(".csv")
    json_path = out_prefix.with_suffix(".json")
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=QUEUE_FIELDS)
        w.writeheader()
        for r in queued + blocked:
            w.writerow(public_row(r))
    payload = {
        "generated_for_human_send": True,
        "auto_send": False,
        "queued": [{**public_row(r), "_key": r["_key"], "_game_id": r["_game_id"]} for r in queued],
        "blocked": [{**public_row(r), "_key": r["_key"], "_game_id": r["_game_id"]} for r in blocked],
    }
    json_path.write_text(json.dumps(payload, indent=2) + "\n")
    return csv_path, json_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--picks", help="picks CSV/JSON with handle tiers")
    ap.add_argument("--state", default="outreach-state.json")
    ap.add_argument("--out-prefix", default="queue")
    ap.add_argument("--season", default="2026-27")
    ap.add_argument("--today", help="YYYY-MM-DD (default: today)")
    ap.add_argument("--cap", type=int, default=DEFAULT_DAILY_CAP)
    ap.add_argument("--templates", help="templates directory")
    ap.add_argument("--mark-sent", help="queue JSON the human actually sent (all queued rows)")
    ap.add_argument("--opt-out", help="player key, e.g. ig:handle")
    ap.add_argument("--record-reply", help="player key")
    ap.add_argument("--record-conversion", help="player key")
    args = ap.parse_args(argv)

    state = load_state(args.state)
    mutated = False
    if args.opt_out:
        record_opt_out(state, args.opt_out); mutated = True
    if args.record_reply:
        record_reply(state, args.record_reply); mutated = True
    if args.record_conversion:
        record_conversion(state, args.record_conversion); mutated = True
    if args.mark_sent:
        payload = json.loads(Path(args.mark_sent).read_text())
        n = mark_sent(state, payload.get("queued", []), args.season, args.today)
        print(f"marked {n} sends in state")
        mutated = True
    if mutated:
        save_state(state, args.state)

    if args.picks:
        rows = read_rows(args.picks)
        queued, blocked = build_queue(
            rows, state=state, season=args.season, today=args.today,
            daily_cap=args.cap, templates=load_templates(args.templates))
        csv_path, json_path = write_queue(queued, blocked, args.out_prefix)
        ready = sum(1 for r in queued if r["action"] == "send_ready")
        check = sum(1 for r in queued if r["action"] == "check_first")
        print(f"queued {len(queued)} ({ready} send-ready, {check} check-first), "
              f"blocked {len(blocked)} -> {csv_path}, {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
