#!/usr/bin/env python3
"""RecruitHoops business dashboard aggregation. Stdlib only, read-only.

Inputs:
  --queue   queue JSON/CSV from outreach_queue.py (today's draft supply)
  --events  event/conversion log CSV or JSON. One row per event:
            date,event,player_name,handle,division,gender,channel,
            trigger_type,offer,amount
            event in: drafted,sent,replied,package_sent,paid,posted,
                      opt_out,closed_lost
            (paid rows carry amount; offer = game_feature|write_up)
Outputs: Markdown report (+ optional JSON) with funnel, rates, revenue,
per-send economics, and splits by division/gender/offer/trigger/channel.
No network, no sending, no scraping.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

FUNNEL = ["drafted", "sent", "replied", "package_sent", "paid", "posted"]


def read_rows(path):
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text())
        if isinstance(data, list):
            return data
        return data.get("events") or data.get("queued", []) + data.get("blocked", [])
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _amount(row):
    try:
        return float(row.get("amount") or 0)
    except (TypeError, ValueError):
        return 0.0


def _rate(n, d):
    return round(n / d, 4) if d else None


def aggregate(events, queue_rows=None):
    counts = Counter(str(e.get("event") or "").strip().lower() for e in events)
    paid = [e for e in events if str(e.get("event") or "").lower() == "paid"]
    revenue = round(sum(_amount(e) for e in paid), 2)
    funnel = {stage: counts.get(stage, 0) for stage in FUNNEL}
    rates = {
        "reply_rate": _rate(funnel["replied"], funnel["sent"]),
        "package_rate_of_replies": _rate(funnel["package_sent"], funnel["replied"]),
        "close_rate_of_replies": _rate(funnel["paid"], funnel["replied"]),
        "close_rate_of_sends": _rate(funnel["paid"], funnel["sent"]),
        "opt_out_rate": _rate(counts.get("opt_out", 0), funnel["sent"]),
    }
    economics = {
        "revenue": revenue,
        "orders": len(paid),
        "avg_order_value": round(revenue / len(paid), 2) if paid else None,
        "revenue_per_send": round(revenue / funnel["sent"], 2) if funnel["sent"] else None,
        "revenue_per_reply": round(revenue / funnel["replied"], 2) if funnel["replied"] else None,
    }

    def split(field):
        groups = defaultdict(lambda: Counter())
        rev = defaultdict(float)
        for e in events:
            key = str(e.get(field) or "unknown").strip() or "unknown"
            groups[key][str(e.get("event") or "").lower()] += 1
            if str(e.get("event") or "").lower() == "paid":
                rev[key] += _amount(e)
        out = {}
        for key in sorted(groups):
            c = groups[key]
            out[key] = {
                "sent": c.get("sent", 0), "replied": c.get("replied", 0),
                "paid": c.get("paid", 0), "opt_out": c.get("opt_out", 0),
                "reply_rate": _rate(c.get("replied", 0), c.get("sent", 0)),
                "close_rate_of_sends": _rate(c.get("paid", 0), c.get("sent", 0)),
                "revenue": round(rev[key], 2),
            }
        return out

    by_day = defaultdict(lambda: Counter())
    day_rev = defaultdict(float)
    for e in events:
        day = str(e.get("date") or "unknown")[:10]
        by_day[day][str(e.get("event") or "").lower()] += 1
        if str(e.get("event") or "").lower() == "paid":
            day_rev[day] += _amount(e)
    daily = {d: {"sent": by_day[d].get("sent", 0), "replied": by_day[d].get("replied", 0),
                 "paid": by_day[d].get("paid", 0), "revenue": round(day_rev[d], 2)}
             for d in sorted(by_day)}

    queue_summary = None
    if queue_rows is not None:
        queue_summary = {
            "queued": sum(1 for r in queue_rows if r.get("status") == "queued"),
            "send_ready": sum(1 for r in queue_rows if r.get("action") == "send_ready"),
            "check_first": sum(1 for r in queue_rows if r.get("action") == "check_first"),
            "blocked": sum(1 for r in queue_rows if r.get("status") == "blocked"),
            "blocked_reasons": dict(Counter(
                r.get("blocked_reason") for r in queue_rows if r.get("blocked_reason"))),
            "by_offer": dict(Counter(r.get("offer") for r in queue_rows
                                     if r.get("status") == "queued")),
            "pipeline_value_if_all_closed": round(sum(
                float(r.get("offer_price") or 0) for r in queue_rows
                if r.get("status") == "queued"), 2),
        }

    return {
        "funnel": funnel, "rates": rates, "economics": economics,
        "opt_outs": counts.get("opt_out", 0),
        "closed_lost": counts.get("closed_lost", 0),
        "by_division": split("division"), "by_gender": split("gender"),
        "by_offer": split("offer"), "by_trigger": split("trigger_type"),
        "by_channel": split("channel"), "daily": daily,
        "queue": queue_summary,
    }


def _pct(v):
    return "—" if v is None else f"{v * 100:.1f}%"


def _money(v):
    return "—" if v is None else f"${v:,.2f}"


def render_markdown(report, title="RecruitHoops business dashboard"):
    f, r, e = report["funnel"], report["rates"], report["economics"]
    lines = [f"# {title}", "", "## Funnel", "",
             "| Stage | Count |", "|---|---:|"]
    lines += [f"| {s} | {f[s]} |" for s in FUNNEL]
    lines += [f"| opt_out | {report['opt_outs']} |",
              f"| closed_lost | {report['closed_lost']} |", "",
              "## Rates & economics", "",
              f"- Reply rate (replied/sent): {_pct(r['reply_rate'])}",
              f"- Close rate of replies: {_pct(r['close_rate_of_replies'])}",
              f"- Close rate of sends: {_pct(r['close_rate_of_sends'])}",
              f"- Opt-out rate: {_pct(r['opt_out_rate'])}",
              f"- Revenue: {_money(e['revenue'])} from {e['orders']} orders "
              f"(AOV {_money(e['avg_order_value'])})",
              f"- Revenue per send: {_money(e['revenue_per_send'])}; "
              f"per reply: {_money(e['revenue_per_reply'])}", ""]
    if report.get("queue"):
        q = report["queue"]
        lines += ["## Today's queue", "",
                  f"- Queued: {q['queued']} ({q['send_ready']} send-ready, "
                  f"{q['check_first']} check-first); blocked/held: {q['blocked']}",
                  f"- Pipeline value if every queued draft closed: "
                  f"{_money(q['pipeline_value_if_all_closed'])} (upper bound, not a forecast)",
                  f"- Blocked reasons: {q['blocked_reasons']}", ""]
    for heading, key in [("By division", "by_division"), ("By gender", "by_gender"),
                         ("By offer", "by_offer"), ("By trigger", "by_trigger"),
                         ("By channel", "by_channel")]:
        if not report[key]:
            continue
        lines += [f"## {heading}", "",
                  "| Segment | Sent | Replied | Reply % | Paid | Revenue |",
                  "|---|---:|---:|---:|---:|---:|"]
        for seg, v in report[key].items():
            lines.append(f"| {seg} | {v['sent']} | {v['replied']} | "
                         f"{_pct(v['reply_rate'])} | {v['paid']} | {_money(v['revenue'])} |")
        lines.append("")
    if report["daily"]:
        lines += ["## Daily", "", "| Date | Sent | Replied | Paid | Revenue |",
                  "|---|---:|---:|---:|---:|"]
        for d, v in report["daily"].items():
            lines.append(f"| {d} | {v['sent']} | {v['replied']} | {v['paid']} | {_money(v['revenue'])} |")
        lines.append("")
    lines += ["_Guardrail check: opt-out rate and reply rate are the health "
              "signals. If opt-outs spike or replies crater, cut volume and "
              "tighten triggers — never compensate by sending more._", ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--events", help="event/conversion log CSV/JSON")
    ap.add_argument("--queue", help="queue CSV/JSON from outreach_queue.py")
    ap.add_argument("--out", help="write Markdown here (default: stdout)")
    ap.add_argument("--json-out", help="also write JSON report here")
    args = ap.parse_args(argv)
    events = read_rows(args.events) if args.events else []
    queue_rows = read_rows(args.queue) if args.queue else None
    report = aggregate(events, queue_rows)
    md = render_markdown(report)
    if args.out:
        Path(args.out).write_text(md)
        print(f"wrote {args.out}")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n")
        print(f"wrote {args.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
