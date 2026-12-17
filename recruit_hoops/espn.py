"""ESPN scoreboards and labeled box scores, with permanent successful final caches."""
import logging
from pathlib import Path

from .http import FetchError
from .models import Game, Player
from .storage import read_json, write_json

LOG = logging.getLogger(__name__)
BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/"
LEAGUES = {"M": "mens-college-basketball", "W": "womens-college-basketball"}
TERMINAL = {"STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_FORFEIT"}


def game_from_event(event, league):
    competition = event.get("competitions", [{}])[0]
    status = competition.get("status") or event.get("status", {})
    kind = status.get("type", {})
    name = kind.get("name", "UNKNOWN")
    final = bool(kind.get("completed")) and (name.startswith("STATUS_FINAL") or name == "STATUS_FULL_TIME")
    teams = competition.get("competitors", [])
    score = " / ".join(f"{t.get('team', {}).get('abbreviation', '?')} {t.get('score', '-')}" for t in teams)
    return Game(str(event["id"]), league, event.get("name", "Unknown game"), score,
                kind.get("detail") or kind.get("description") or name, kind.get("state", "pre"),
                final, final or name in TERMINAL, event=event)


def number(value):
    if str(value).strip() in ("", "--", "-", "N/A"):
        raise ValueError(f"Missing numeric stat: {value!r}")
    if isinstance(value, float) and value.is_integer():
        return int(value)
    text = str(value).strip().replace(",", "")
    if text.endswith(".0"):
        text = text[:-2]
    return int(text)  # '10.0' and '1,000' from a feed are stats, not a held game


def minutes_played(value):
    value = str(value).strip()
    if value in ("--", "-", "", "DNP"):
        return 0.0
    if ":" in value:
        mins, secs = value.split(":", 1)
        if not 0 <= int(secs) < 60:
            raise ValueError(f"Invalid minutes: {value!r}")
        return int(mins) + int(secs) / 60
    return float(value)


def shooting(value):
    parts = str(value).replace("/", "-").split("-")
    if len(parts) != 2:
        raise ValueError(f"Invalid shooting line: {value!r}")
    return number(parts[0]), number(parts[1])


def parse_players(summary, game):
    groups = summary.get("boxscore", {}).get("players", [])
    if not groups:
        return []
    players, seen = [], set()
    teams = {str(g["team"]["id"]): g["team"].get("displayName", "") for g in groups}
    for group in groups:
        team = group["team"]
        team_id = str(team["id"])
        opponent = next((n for i, n in teams.items() if i != team_id), "Unknown opponent")
        for block in group.get("statistics", []):
            labels = block.get("labels") or block.get("names", [])
            for entry in block.get("athletes", []):
                if entry.get("didNotPlay"):
                    continue
                stats = dict(zip(labels, entry.get("stats", [])))
                try:
                    minutes = minutes_played(stats.get("MIN", ""))
                except ValueError as exc:
                    raise ValueError(f"{game.league} {game.id}: incomplete box score ({exc})") from exc
                if minutes <= 0 and not any(str(v).strip() not in ("", "-", "--", "0", "0-0") for k, v in stats.items() if k not in ("MIN", "PF")):
                    continue  # truly did not play; a 0/'-' minute scorer (ESPN rounds <1 min down) must still count toward team points
                athlete = entry["athlete"]
                # An absent provider ID must not merge same-name players on
                # opposing teams. Player.key uses name + team when id is blank.
                identity = str(athlete.get("id") or "")
                dedupe_key = (team_id, identity or athlete["displayName"])
                if dedupe_key in seen:
                    continue
                try:
                    fgm, fga = shooting(stats["FG"])
                    tpm, tpa = shooting(stats.get("3PT", stats.get("3P")))
                    ftm, fta = shooting(stats["FT"])
                    line = {key.lower(): number(stats[key]) for key in ("PTS", "REB", "AST", "STL", "BLK", "TO")}
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f"{game.league} {game.id}, {athlete['displayName']}: incomplete box score ({exc})") from exc
                seen.add(dedupe_key)
                players.append(Player(identity, athlete["displayName"], team.get("displayName", ""),
                                      team.get("location") or team.get("shortDisplayName") or team.get("displayName", ""),
                                      team_id, game.league, game.id, opponent, minutes,
                                      **line, fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta))
    return players


def validate_final(summary, game, players):
    groups = summary.get("boxscore", {}).get("players", [])
    actual = {str(group.get("team", {}).get("id", "")) for group in groups}
    competitors = game.event.get("competitions", [{}])[0].get("competitors", [])
    expected = {str(t.get("team", {}).get("id", "")) for t in competitors}
    if len(actual) != 2 or (expected and actual != expected):
        raise ValueError("Final box score must contain both competing teams; will retry next pass")
    if {p.team_id for p in players} != actual:
        raise ValueError("Final box score has no positive-minute players for one team; will retry next pass")


class ESPN:
    def __init__(self, http, data_dir):
        self.http = http
        self.data_dir = Path(data_dir)

    def scoreboard(self, day, league):
        data = self.http.json(BASE + LEAGUES[league] + "/scoreboard",
                              {"dates": day.strftime("%Y%m%d"), "groups": 50, "limit": 500})
        if not isinstance(data.get("events"), list):
            raise FetchError(f"Missing events list in {league} scoreboard")
        if len(data["events"]) >= 500:
            raise FetchError(f"{league} scoreboard reached 500-event limit; coverage cannot be verified")
        games = [game_from_event(event, league) for event in data["events"]]
        write_json(self.data_dir / day.isoformat() / f"scoreboard-{league}.json", data)
        return games

    def load_players(self, day, game):
        path = self.data_dir / day.isoformat() / f"{game.league}-{game.id}.json"
        if path.exists():
            # A valid final cache is authoritative; no second summary request.
            cached = read_json(path)
            if cached.get("final"):
                players = parse_players(cached["summary"], game)
                validate_final(cached["summary"], game, players)
                game.players = players
                return
            raise ValueError(f"Non-final data in final cache: {path}")
        if game.terminal and not game.final:
            return
        if game.state == "pre" and not game.final:
            return
        data = self.http.json(BASE + LEAGUES[game.league] + "/summary", {"event": game.id})
        players = parse_players(data, game)
        if game.final:
            if not players:
                raise ValueError("Final game has no usable player box score; will retry next pass")
            validate_final(data, game, players)
            # Cache only after a complete parse, so incomplete finals can be retried.
            write_json(path, {"final": True, "event": game.event, "summary": data})
        game.players = players
