"""Strict fallback for reviewed Sidearm box-score URLs; no inferred scores or stats."""
import re
from pathlib import Path
from urllib.parse import urlsplit

from .espn import minutes_played, number, shooting
from .handles import Document, normalize
from .http import PublicHTTP
from .models import Player
from .storage import read_json, write_json

ESPN_REVIEWED_BOXES = {
    '401918466': 'https://lionathletics.com/boxscore.aspx?id=11074&path=wbball',
    '401913865': 'https://fiusports.com/boxscore.aspx?id=15614&path=wbball',
}


def sidearm_box(html, original, expected_scores):
    tables = []
    for table in Document(html).root.walk():
        if table.tag != 'table':
            continue
        trs = [[n for n in tr.children if n.tag in ('th', 'td')] for tr in table.walk() if tr.tag == 'tr']
        trs = [row for row in trs if row]
        if not trs:
            continue
        heads = [n.text().upper() for n in trs[0]]
        required = {'PLAYER', 'MIN', 'FG', '3PT', 'FT', 'REB', 'A', 'TO', 'BLK', 'STL', 'PTS', 'GS'}
        if not required <= set(heads):
            continue
        players, points = [], None
        for cells in trs[1:]:
            if len(cells) != len(heads):
                continue
            row = dict(zip(heads, cells))
            name_cell = row['PLAYER']
            label = name_cell.text().strip()
            if label.lower() == 'totals':
                points = number(row['PTS'].text())
                break
            if label.lower() in ('team', 'team total %'):
                continue
            anchors = [a.text() for a in name_cell.walk() if a.tag == 'a' and a.text()]
            name = anchors[0] if anchors else re.sub(r'^\d+\s+|\s+\d+$', '', label)
            if ',' in name:
                last, first = name.split(',', 1)
                name = first.strip() + ' ' + last.strip()
            minute = row['MIN'].text().strip()
            if not minute or (minute != '0+' and minutes_played(minute) <= 0):
                continue
            raw = {'firstName': name, 'lastName': '', 'minutesPlayed': minute}
            for stat, field in [('PTS','points'), ('REB','totalRebounds'), ('A','assists'), ('TO','turnovers'),
                                ('BLK','blockedShots'), ('STL','steals')]:
                raw[field] = number(row[stat].text())
            for stat, field in [('FG','fieldGoals'), ('3PT','threePoints'), ('FT','freeThrows')]:
                raw[field+'Made'], raw[field+'Attempted'] = shooting(row[stat].text())
            players.append(raw)
        if points is not None and players:
            tables.append((points, players))
    teams = original.get('teams', [])
    if len(teams) != 2 or len(tables) != 2 or sorted(p for p, _ in tables) != sorted(expected_scores.values()):
        raise ValueError('Official player tables do not agree with final scoreboard')
    groups = []
    old_groups = {str(g['teamId']): g.get('playerStats', []) for g in original.get('teamBoxscore', [])}
    for team in teams:
        points = expected_scores[team['isHome']]
        ps = next(p for score,p in tables if score == points)
        if sum(p['points'] for p in ps) != points:
            raise ValueError('Official player points do not sum to final score')
        existing = {}
        for p in old_groups.get(str(team['teamId']), []):
            first, last = p.get('firstName') or '', p.get('lastName') or ''
            existing.setdefault(normalize(first + ' ' + last), set()).add((first, last))
        for p in ps:
            names = existing.get(normalize(p['firstName']), set())
            if len(names) == 1:
                p['firstName'], p['lastName'] = next(iter(names))
        groups.append({'teamId': team['teamId'], 'playerStats': ps, 'teamStats': {'points': points}})
    return {**original, 'teamBoxscore': groups}


def fetch_box(url):
    path = urlsplit(url).path
    if urlsplit(url).scheme != 'https' or ('/boxscore/' not in path and path != '/boxscore.aspx'):
        raise ValueError('Invalid reviewed official source')
    http = PublicHTTP(delay=0, retries=0, timeout=7)
    try:
        r = http.get(url)
        if (urlsplit(r.url).hostname or '').removeprefix('www.') != (urlsplit(url).hostname or '').removeprefix('www.'):
            raise ValueError('Official fallback left the approved athletics domain')
        return r.content.decode('utf-8', errors='replace')
    finally:
        http.close()


def fallback(url, game, original):
    rows = game.event['ncaa']
    return sidearm_box(fetch_box(url), original, {True: int(rows['home']['score']), False: int(rows['away']['score'])})


def fallback_espn(game, directory, fields):
    """Use a reviewed official box when ESPN's final player table is incomplete."""
    url = ESPN_REVIEWED_BOXES.get(game.id)
    if not url:
        return False
    competitors = game.event['competitions'][0]['competitors']
    teams = [{'teamId': str(t['team']['id']), 'isHome': t['homeAway'] == 'home',
              'school': t['team']['location'], 'name': t['team']['displayName']}
             for t in competitors]
    scores = {t['homeAway'] == 'home': int(t['score']) for t in competitors}
    cache = Path(directory) / ('verified-school-' + game.id + '.json')
    if cache.exists():
        box = read_json(cache)
    else:
        box = sidearm_box(fetch_box(url), {'teams': teams}, scores)
    updated = []
    known = {(p.team_id, normalize(p.name)): p for p in game.players}
    for team in teams:
        opponent = next(t for t in teams if t['teamId'] != team['teamId'])
        existing_team = [p for p in game.players if p.team_id == team['teamId']]
        # A complete ESPN team must stay byte-for-byte faithful to its source.
        # School pages can round minutes differently or use different first names.
        if sum(p.pts for p in existing_team) == scores[team['isHome']]:
            updated.extend(existing_team)
            continue
        row = next(g for g in box['teamBoxscore'] if str(g['teamId']) == team['teamId'])
        if sum(p['points'] for p in row['playerStats']) != scores[team['isHome']]:
            raise ValueError('Reviewed school box score no longer agrees with ESPN scoreboard')
        for p in row['playerStats']:
            name = p['firstName']
            previous = known.get((team['teamId'], normalize(name)))
            if previous:
                # Repair omissions, never silently replace a conflicting ESPN line.
                if any(getattr(previous, key) != p[field] for key, field in fields.items()):
                    raise ValueError('Official and ESPN player statistics conflict; drafts held for review')
                updated.append(previous)
                continue
            identity = previous.id if previous else 'official:' + team['teamId'] + ':' + normalize(name)
            minute = p['minutesPlayed']
            athlete = Player(identity, previous.name if previous else name, team['name'], team['school'],
                             team['teamId'], game.league, game.id, opponent['name'],
                             0.0 if minute == '0+' else minutes_played(minute),
                             **{key: p[field] for key, field in fields.items()})
            if minute == '0+':
                athlete.minutes_source = '0+ (under one minute; exact seconds not reported)'
            updated.append(athlete)
        if any(p.key not in {q.key for q in updated} for p in existing_team):
            raise ValueError('Official roster identity differs from ESPN; drafts held for review')
    if not cache.exists():
        write_json(cache, box)
    game.players = updated
    game.event['box_url'] = url
    return True
