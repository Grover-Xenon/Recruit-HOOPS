"""One self-contained Recruit Hoops pass for a machine with no database.

Collects one game day with the same modules as the PC bot, takes the players picks.py asks for from
every final, attaches handles from handles.json and writes one finished page. Never sends anything.

Exit codes: 0 = page written, publish it. 3 = do not publish (sources unreachable or no finals yet).
"""
import argparse
import hashlib
import html
import json
import logging
import os
import sys
import threading
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in (HERE, HERE.parent):
    if (folder / 'recruit_hoops').is_dir():
        sys.path.insert(0, str(folder))
        break

from match import find, name_id, prepare
from picks import picks, rule
from recruit_hoops.college import FIELDS, lower_divisions
from recruit_hoops.espn import ESPN
from recruit_hoops.http import PublicHTTP
from recruit_hoops.school_box import fallback_espn
from recruit_hoops.stat_quality import verify_player_line
from recruit_hoops.timeutil import ET, now_eastern

DAY_ROLLS_AT = 12  # noon Eastern: before it we are still finishing last night's games
LIMIT = 540  # seconds for the whole run; the hourly job must never overlap the next one


def stop_when_late(state, limit=LIMIT):
    """A timer, because a web call inside the shared college code has no limit of its own."""
    def stop():
        page = state['page']
        print(f'PUBLISH: {page}' if page else 'DO NOT PUBLISH: ran out of time.')
        sys.stdout.flush()
        os._exit(0 if page else 3)
    timer = threading.Timer(limit, stop)
    timer.daemon = True
    timer.start()
    return timer


def write_page(path, text):
    """Whole file or nothing: a stop in the middle must not leave half a page."""
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(text, encoding='utf-8')
    os.replace(temp, path)


def game_day(now):
    return now.date() if now.hour >= DAY_ROLLS_AT else now.date() - timedelta(days=1)


def verify_points(game):
    for player in game.players:
        verify_player_line(player)
    for team in game.event.get('competitions', [{}])[0].get('competitors', []):
        total, tid = str(team.get('score', '')), str(team.get('team', {}).get('id', ''))
        if total.isdigit() and sum(p.pts for p in game.players if p.team_id == tid) != int(total):
            raise ValueError('Player points do not add up to the final score')


def collect(day, data_dir):
    http = PublicHTTP(delay=0.35, retries=2, timeout=20)
    espn, games, problems = ESPN(http, data_dir), [], []
    try:
        for league in ('M', 'W'):
            try:
                board = {g.id: g for g in espn.scoreboard(day, league)}.values()
            except Exception as exc:
                problems.append(f'{league} D1 scoreboard: {exc}')
                continue
            for game in board:
                if game.final:
                    try:
                        espn.load_players(day, game)
                        try:
                            verify_points(game)
                        except ValueError:
                            if not fallback_espn(game, Path(data_dir) / day.isoformat(), FIELDS):
                                raise
                            verify_points(game)
                    except Exception as exc:
                        game.players, game.issue = [], str(exc)
                games.append(game)
        try:
            extra, gaps = lower_divisions(day, Path(data_dir), http)
        except Exception as exc:  # one malformed row must stop the publish, not crash the run
            extra, gaps = [], []
            problems.append(f'NCAA: {exc}')
        games.extend(extra)
        # Per-game gaps are shown on the page as held games; only source failures stop a publish.
        problems.extend(g for g in gaps if g.startswith('NCAA '))
    finally:
        http.close()
    return games, problems


def source_problems(games, day):
    """A source that answers but is gutted would publish an empty-looking page, so catch it here."""
    found = []
    for league in 'MW':
        mine = [g for g in games if g.league == league]
        for division in (1, 2, 3):
            finals = [g for g in mine if g.final and g.event.get('division', 1) == division]
            if len(finals) >= 10 and sum(not g.players for g in finals) * 2 > len(finals):
                found.append(f'{league} D{division}: most finals have no player lines')
        top = sum(g.event.get('division', 1) == 1 for g in mine)
        # D2/D3 really are absent on tournament days (March, April); D1 is never absent
        no_lower = top >= 20 and top == len(mine) and day.month in (11, 12, 1, 2)
        if no_lower or (len(mine) - top >= 20 and top == 0):
            found.append(f'{league}: Division 1 or Divisions 2-3 are missing')
    return found


def score_of(game):
    teams = all_scores(game)
    played = game.final or any(str(score or 0) != '0' for _, score in teams)
    return teams if played else [[name, None] for name, _ in teams]  # 0-0 is a placeholder


def all_scores(game):
    if 'ncaa' in game.event:
        row = game.event['ncaa']
        return [[row[s]['names']['short'], row[s].get('score')] for s in ('away', 'home')]
    teams = game.event.get('competitions', [{}])[0].get('competitors', [])
    teams = sorted(teams, key=lambda t: t.get('homeAway') != 'away')
    return [[t.get('team', {}).get('location') or t.get('team', {}).get('displayName', '?'), t.get('score')] for t in teams]


def hold_reason(text):
    text = text.lower()
    if 'no usable player' in text or 'must contain both' in text or 'no positive-minute' in text:
        return 'No usable player lines were published for a team'
    if 'do not sum' in text or 'add up' in text:
        return 'Player points do not add up to the final score'
    if 'incomplete box' in text or 'do not match made shots' in text or 'inconsistent' in text:
        return 'The box score has a missing or impossible stat line'
    return 'The box score could not be loaded'


def day_data(day, games, problems, index, now, source):
    """Everything the page shows, as plain data."""
    out, held, waiting, seen = [], [], [], set()
    index = prepare(index)
    contacted, ask = index.contacted, index.ask
    for game in games:
        division = game.event.get('division', 1)
        base = {'l': game.league, 'd': division, 't': score_of(game)}
        # One side can be held while the other is sound, so a held game may still have scorers.
        why = game.issue or (game.event.get('held_reason', '') if game.event.get('held_teams') else '')
        sides = [v['school'] for v in (game.event.get('held_teams') or {}).values()]
        if game.final and why and not game.players:
            held.append(dict(base, why=hold_reason(why)))
        elif game.final and sides:
            base['miss'] = sides  # the other team's players only; the page says so
        elif not game.final:
            waiting.append(dict(base, why='Suspended' if 'suspend' in game.status.lower() else game.status if game.terminal or game.state == 'in' else 'No final score posted'))
        rows = []
        # Two teammates whose names fold to one key (John Smith and John Smith
        # Jr.) must not both be handed the one handle matched by name: the
        # bundle was built before they shared a game, so it cannot tell them
        # apart. By-key handles are still exact; name matches need a check.
        counts = Counter(name_id(p.league, p.school, p.name) for p in game.players)
        twins = {t for t, n in counts.items() if n > 1}
        for p, reason in picks(game.players) if game.final and not game.issue else []:
            handle, tier = find(index, p)
            if handle and tier not in ('x', 'u') and p.key not in index.handles and name_id(p.league, p.school, p.name) in twins:
                tier = 'r'  # twin ambiguity demotes to check; 'u' stays unproven, never upgraded
            # Unproven first: it is never ready/check/done and never counted
            # as found, even if the candidate handle was contacted before.
            state = ('unproven' if handle and tier == 'u' else
                     'done' if p.key in contacted or handle.lower() in contacted else
                     'none' if not handle or tier == 'x' else 'check' if tier == 'r' else
                     'sheet' if tier == 's' else 'ready')
            if tier == 'x':
                handle = ''
            rows.append([p.name, p.school, p.opponent, p.pts, p.reb, p.ast, p.stl, p.blk,
                         f'{p.fgm}-{p.fga}', f'{p.tpm}-{p.tpa}', f'{p.ftm}-{p.fta}', handle, state, int(handle.lower() in ask), reason])
        if rows:
            url = game.event.get('box_url') or ('https://www.espn.com/' + {'M': 'mens', 'W': 'womens'}[game.league]
                                                + f'-college-basketball/boxscore/_/gameId/{game.id}')
            out.append(dict(base, u=url, p=rows))
    cover = [{'l': l, 'd': d, 'games': sum(g.league == l and g.event.get('division', 1) == d for g in games),
              'finals': sum(g.league == l and g.event.get('division', 1) == d and g.final for g in games)}
             for l in 'MW' for d in (1, 2, 3)]
    states = Counter(r[12] for g in out for r in g['p'])
    return {'day': day.isoformat(), 'updated': now.isoformat(timespec='minutes'), 'source': source, 'rule': rule(),
            'games': out, 'held': held, 'waiting': waiting, 'cover': cover,
            'totals': {'games': len(games), 'oneside': sum('miss' in g for g in out), 'finals': sum(g.final for g in games),
                       'scorers': sum(states.values()),
                       **{k: states[k] for k in ('ready', 'sheet', 'check', 'unproven', 'none', 'done')}},
            'problems': problems}


def mark_messaged(day, contacted):
    """A night kept from the live page: players messaged since it was built lose their Copy button."""
    moved = Counter()

    def row(r):
        if r[12] in ('done', 'unproven') or not r[11] or r[11].lower() not in contacted:
            return r  # unproven stays labelled unproven; it was never ready to send
        moved[r[12]] -= 1
        moved['done'] += 1
        return [*r[:12], 'done', *r[13:]]
    games = [dict(g, p=[row(r) for r in g['p']]) for g in day.get('games', [])]
    return dict(day, games=games, totals={k: v + moved[k] for k, v in day['totals'].items()})


def page(days, static, template):
    data = days[0]
    if '/*DATA*/null' not in template:
        raise ValueError('The page template has no place for the data')
    blob = json.dumps(dict({'days': days}, **{k: v for k, v in static.items() if k != 'logo'}), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    day = date.fromisoformat(data['day'])
    return (template.replace('{{DAY_TITLE}}', html.escape(f'{day:%B} {day.day}')).replace('{{LOGO}}', static['logo']).replace('/*DATA*/null', blob))


def days_in(path):
    """The days a page already shows, by date. Anything unreadable gives {}: the run goes on without it."""
    try:
        text = Path(path).read_text(encoding='utf-8')
        days = json.JSONDecoder().raw_decode(text, text.index('const ALL=') + len('const ALL='))[0]['days']
        return {d['day']: d for d in days if isinstance(d, dict) and isinstance(d.get('day'), str)
                and isinstance(d.get('totals'), dict) and all(type(d['totals'].get(k)) is int for k in ('finals', 'scorers'))}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def main(argv=None):
    state = {'page': None}  # the Path of the page once one has been written
    timer = stop_when_late(state)
    try:
        return run(argv, state)
    finally:
        timer.cancel()


def run(argv, state):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--day', type=date.fromisoformat, help='Default: the current basketball day, Eastern')
    parser.add_argument('--data-dir', type=Path, default=HERE / 'work')
    parser.add_argument('--out', type=Path, default=HERE / 'index.html')
    parser.add_argument('--source', default='cloud')
    parser.add_argument('--previous', type=Path, default='', help='The page that is live now')
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    now = now_eastern()
    day = args.day or game_day(now)
    raw = (HERE / 'handles.json').read_bytes()
    # sig: which handles and which rule a day's list was built with
    index, sig = prepare(json.loads(raw)), hashlib.sha256(raw + repr(rule()).encode()).hexdigest()[:12]
    static = json.loads((HERE / 'static.json').read_text(encoding='utf-8'))
    template = (HERE / 'page.html').read_text(encoding='utf-8')
    games, problems = collect(day, args.data_dir)
    problems += source_problems(games, day)
    data = dict(day_data(day, games, problems, index, now, args.source), index=sig)
    summary = {'day': data['day'], 'totals': data['totals'], 'held': len(data['held']),
               'waiting': len(data['waiting']), 'problems': problems}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if problems:
        print('DO NOT PUBLISH: a score source could not be read, so the page would be missing games.')
        return 3
    if not data['totals']['finals']:
        print('DO NOT PUBLISH: no final games yet for this day. The last good page stays up.')
        return 3
    if not data['totals']['scorers']:
        print('DO NOT PUBLISH: finals but no scorers, so the page would be empty.')
        return 3
    previous = days_in(args.previous)
    old = previous.get(data['day'], {}).get('totals', {})
    for key, slack in (('finals', 3), ('scorers', 9)):  # small real corrections must not lock the page
        if data['totals'][key] < 0.9 * old.get(key, 0) and old[key] - data['totals'][key] > slack:
            print(f"DO NOT PUBLISH: {key} fell from {old[key]} to {data['totals'][key]} against the live page.")
            return 3
    # From noon the page moves on to today's games; keep last night's list one click away for sending.
    wants = not args.day and day == now.date()
    before = day - timedelta(days=1)
    extra = previous.get(before.isoformat()) if wants else None

    def pages(last):
        last = last and mark_messaged(last, index.contacted)
        return page([data, last] if last and last['totals']['scorers'] else [data], static, template)
    write_page(args.out, pages(extra))  # the old list is on the page before anything slow starts
    state['page'] = args.out
    fresh = extra and extra.get('updated', '')[:13] >= f'{day.isoformat()}T04' and extra.get('index') == sig
    if wants and not fresh:
        # missing, frozen part-way by failed overnight runs, or built with older handles: collect it again,
        # but keep the old one when the new one is bad or smaller
        try:
            games, trouble = collect(before, args.data_dir)
            trouble += source_problems(games, before)
            new = None if trouble else dict(day_data(before, games, trouble, index, now, args.source), index=sig)
        except Exception as exc:
            new = None
            print(f"Last night's list was not collected again: {exc}")
        if new and not (extra and any(new['totals'][k] < extra['totals'][k] for k in ('finals', 'scorers'))):
            write_page(args.out, pages(new))
    print(f'PUBLISH: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
