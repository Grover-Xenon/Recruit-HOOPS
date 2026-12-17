"""Lower-division NCAA scoreboard/box-score adapter. Missing boxes remain retryable."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
import json
from threading import Lock

from .espn import minutes_played, number
from .http import PublicHTTP, FetchError
from .models import Game, Player
from .storage import read_json, write_json
from .school_box import fallback
from .stat_quality import verify_player_line

OFFICIAL_DATA = 'https://sdataprod.ncaa.com/'
BOARD_QUERY = '7287cda610a9326931931080cb3a604828febe6fe3c9016a7e4a36db99efdb7c'
BOX_QUERY = '4a7fa26398db33de3ff51402a90eb5f25acef001cca28d239fe5361315d1419a'
SPORTS = {'M': 'basketball-men', 'W': 'basketball-women'}
BOX_RATE = Lock()
last_box_request = 0.0
FIELDS = dict(pts='points', reb='totalRebounds', ast='assists', stl='steals',
              blk='blockedShots', to='turnovers', fgm='fieldGoalsMade',
              fga='fieldGoalsAttempted', tpm='threePointsMade', tpa='threePointsAttempted',
              ftm='freeThrowsMade', fta='freeThrowsAttempted')
REVIEWED_BOXES = {
    'ncaa-6657814': 'https://griffinathletics.com/sports/womens-basketball/stats/2026-2027/molloy-university/boxscore/9985',
    'ncaa-6679092': 'https://snhupenmen.com/sports/mens-basketball/stats/2026-27/dominican-university-of-new-york/boxscore/14669',
    'ncaa-6676137': 'https://csidolphins.com/boxscore.aspx?id=12088&path=mbball',
    'ncaa-6662761': 'https://posteagles.com/boxscore.aspx?id=18457&path=mbball',
}


def query(http, query_hash, variables):
    raw = http.json(OFFICIAL_DATA, {
        'extensions': json.dumps({'persistedQuery': {'version': 1, 'sha256Hash': query_hash}}, separators=(',', ':')),
        'variables': json.dumps(variables, separators=(',', ':')),
    })
    if raw.get('errors') or not isinstance(raw.get('data'), dict):
        raise FetchError('Official NCAA data response unavailable')
    return raw['data']


def scoreboard_from_official(data):
    contests = data.get('contests')
    if not isinstance(contests, list):
        raise ValueError('Official NCAA scoreboard missing contests')
    games = []
    for c in contests:
        teams = c.get('teams', [])
        # Future TBD slots have no teams; an incomplete final is not a valid scoreboard.
        if len(teams) != 2 or {t.get('isHome') for t in teams} != {True, False}:
            if c.get('gameState') == 'F':
                raise ValueError('Official NCAA final missing a team')
            continue
        def side(team):
            return {'score': team.get('score', ''), 'names': {'short': team['nameShort']}}
        by_side = {t['isHome']: side(t) for t in teams}
        state = c.get('statusCodeDisplay') or {'F': 'final', 'I': 'live'}.get(c.get('gameState'), 'pre')
        if c.get('gameState') == 'F':
            state = 'final'
        games.append({'game': {'gameID': str(c['contestId']), 'gameState': state, 'startDate': c.get('startDate'),
            'home': by_side[True], 'away': by_side[False],
            'finalMessage': c.get('finalMessage'), 'currentPeriod': c.get('currentPeriod')}})
    return {'games': games, 'origin': 'NCAA official public scoreboard'}


def official_board(http, day, league, division):
    # NCAA uses starting season year (Nov 2026 and Mar 2027 both use 2026).
    year = day.year if day.month >= 7 else day.year - 1
    data = query(http, BOARD_QUERY, {'sportCode': {'M':'MBB','W':'WBB'}[league], 'division':division,
                                   'seasonYear':year, 'contestDate':day.strftime('%Y/%m/%d')})
    return scoreboard_from_official(data)


def official_box(http, game_id):
    global last_box_request
    with BOX_RATE:
        time.sleep(max(0, last_box_request + .25 - time.monotonic()))
        last_box_request = time.monotonic()
    data = query(http, BOX_QUERY, {'contestId': game_id, 'staticTestEnv': None})
    box = data.get('boxscore')
    if not isinstance(box, dict):
        raise FetchError('Official NCAA box score not published')
    return box


def game_from_ncaa(row, league, division):
    gid = str(row['gameID'])
    if not gid.isascii() or not gid.isdigit():
        raise ValueError('Invalid NCAA game ID')
    away, home = row['away'], row['home']
    state = str(row['gameState']).lower()
    status = str(row.get('finalMessage') or row.get('currentPeriod') or state)
    terminal = state == 'final' or state in {'canceled', 'cancelled', 'postponed'} or any(
        v in status.lower() for v in ('canceled', 'cancelled', 'postponed'))
    return Game('ncaa-' + gid, league,
                str(away['names']['short']) + ' at ' + str(home['names']['short']),
                str(away.get('score', '')) + '–' + str(home.get('score', '')),
                status, state, state == 'final', terminal,
                event={'division': division, 'ncaa': row, 'box_url': 'https://www.ncaa.com/game/' + gid})


def read_players(game, box, *, partial=False):
    if str(box.get('contestId')) != game.id.removeprefix('ncaa-') or box.get('sportCode') != {'M': 'MBB', 'W': 'WBB'}[game.league]:
        raise ValueError('NCAA box score does not match the game')
    if box.get('status') != 'F':
        raise ValueError('NCAA box score is not final')
    teams = {str(t['teamId']): t for t in box.get('teams', [])}
    groups = box.get('teamBoxscore', [])
    if (len(teams) != 2 or len(groups) != 2 or {str(r['teamId']) for r in groups} != teams.keys()
            or {t.get('isHome') for t in teams.values()} != {True, False}):
        raise ValueError('NCAA box score missing a team')
    failures = {}
    players = []
    seen = set()
    for row in groups:
        tid = str(row['teamId'])
        team = teams[tid]
        opponent = next(t for key, t in teams.items() if key != tid)
        school = team.get('nameShort') or team['nameFull']
        before = len(players)
        try:
            count = 0
            points = 0
            for raw in row['playerStats']:
                raw_minutes = raw.get('minutesPlayed')
                if raw_minutes in (None, '', 'DNP', '-', '--'):
                    continue
                minutes = 0.0 if raw_minutes == '0+' else minutes_played(raw_minutes)
                stats = {key: number(raw[field]) for key, field in FIELDS.items()}
                if any(value < 0 for value in stats.values()):
                    raise ValueError('NCAA box score contains a negative counting stat')
                if minutes <= 0 and not any(stats.values()) and raw_minutes != '0+':
                    continue
                name = ' '.join(str(raw.get(k) or '') for k in ('firstName', 'lastName')).strip()
                if not name or name.lower() == 'team':
                    continue
                # Feed player IDs are often lineup-local; don't use them as person IDs.
                identity = 'ncaa:' + tid + ':' + ' '.join(name.casefold().split())
                if identity in seen:
                    raise ValueError('Ambiguous NCAA player identity')
                seen.add(identity)
                players.append(Player(identity, name, school, school, tid, game.league, game.id,
                                      opponent.get('nameShort') or opponent['nameFull'], minutes, **stats))
                verify_player_line(players[-1])
                if raw_minutes == '0+':
                    players[-1].minutes_source = '0+ (under one minute; exact seconds not reported)'
                count += 1
                points += stats['pts']
            if not count:
                raise ValueError('NCAA box score has no usable player lines for ' + school)
            total = str(row.get('teamStats', {}).get('points', ''))
            home = team.get('isHome')
            if not isinstance(home, bool) or not total.isdigit():
                raise ValueError('NCAA final missing a home/away flag or team points')
            side = game.event['ncaa']['home' if home else 'away']
            score = str(side.get('score', ''))
            if not score.isdigit():
                raise ValueError('NCAA final scoreboard missing a numeric team score')
            if int(total) != int(score):
                raise ValueError('NCAA team total disagrees with scoreboard')
            if points != int(score):
                raise ValueError('NCAA player points do not sum to the final scoreboard')
        except (ValueError, KeyError, TypeError) as exc:
            del players[before:]
            if not partial:
                raise
            failures[tid] = {'school': school, 'reason': str(exc)}
    if partial:
        game.event['held_teams'] = failures
    return players


def espn_box(http, game, directory, *, partial=False):
    """Match both named sides on the dated scoreboard; retain NCAA identities."""
    from .espn import BASE, LEAGUES, parse_players, game_from_event
    from .handles import normalize
    from urllib.robotparser import RobotFileParser
    from urllib.parse import urlsplit

    base = BASE + LEAGUES[game.league]
    blocked_path = directory.parent / 'espn-robots-blocked.json'
    blocked = read_json(blocked_path) if blocked_path.exists() else {}
    if blocked.get('retry_at', 0) > time.time():
        raise FetchError(blocked['reason'] + ' (ESPN skipped for 24 h)')
    robots_path = directory / 'espn-robots.json'
    if robots_path.exists() and time.time() - robots_path.stat().st_mtime < 21600:
        robots = read_json(robots_path)['text']
    else:
        try:
            robots = http.get('https://site.api.espn.com/robots.txt').text
        except FetchError as exc:
            if '403' in str(exc):
                write_json(blocked_path, {'reason': str(exc), 'retry_at': time.time() + 86400})
            raise
        write_json(robots_path, {'text': robots})
    rules = RobotFileParser()
    rules.parse(robots.splitlines())
    def get(url, params):
        if not rules.can_fetch('RecruitHoopsReports/1.0', url):
            raise FetchError('ESPN robots disallows ' + urlsplit(url).path)
        return http.json(url, params)

    expected = {side: game.event['ncaa'][side] for side in ('home', 'away')}
    matches = {}
    # ESPN group 50 is D1; 100 and 55 are D2 and D3 respectively.
    for group in (50, 100, 55):
        path = directory / f'scoreboard-espn-{game.league}-{group}.json'
        d1 = directory / f'scoreboard-{game.league}.json'
        if group == 50 and d1.exists():
            data = read_json(d1)
        elif path.exists() and time.time() - path.stat().st_mtime < 270:
            data = read_json(path)
        else:
            try:
                data = get(base + '/scoreboard', {'dates': directory.name.replace('-', ''), 'groups': group, 'limit': 500})
            except FetchError:
                continue  # Some leagues do not expose every lower-division group.
            write_json(path, data)
        if len(data.get('events', [])) >= 500:
            raise ValueError('ESPN scoreboard truncated')
        for event in data.get('events', []):
            if event.get('date', '')[:10] != directory.name:
                continue
            competitors = event.get('competitions', [{}])[0].get('competitors', [])
            if len(competitors) != 2:
                continue
            by_side = {t.get('homeAway'): t for t in competitors}
            if all(side in by_side and normalize(expected[side]['names']['short']) in {
                    normalize(by_side[side]['team'].get(key, ''))
                    for key in ('displayName', 'shortDisplayName', 'location', 'name')}
                   for side in expected):
                matches[str(event['id'])] = event
    if len(matches) != 1:
        raise ValueError('ESPN dated matchup missing or ambiguous')
    event = next(iter(matches.values()))
    candidate = game_from_event(event, game.league)
    if not candidate.final:
        raise ValueError('ESPN game is not final')
    summary = get(base + '/summary', {'event': candidate.id})
    players = parse_players(summary, candidate)
    totals = summary.get('boxscore', {}).get('teams', [])
    teams, groups = [], []
    for t in event['competitions'][0]['competitors']:
        tid = str(t['team']['id'])
        side = t['homeAway']
        score = int(expected[side]['score'])
        team_total = next((r for r in totals if str(r['team']['id']) == tid), {})
        header_teams = summary.get('header', {}).get('competitions', [{}])[0].get('competitors', [])
        header_score = next((r.get('score') for r in header_teams if str(r.get('team', {}).get('id')) == tid), None)
        if header_score is not None and int(header_score) != score and not partial:
            raise ValueError('ESPN summary total disagrees with scoreboard')
        points = next((r.get('displayValue') for r in team_total.get('statistics', [])
                       if r.get('name') == 'points'), header_score)
        mismatch = (int(t['score']) != score or points is None or int(points) != score
                    or (header_score is not None and int(header_score) != score))
        if mismatch:
            if not partial:
                raise ValueError('ESPN team total disagrees with scoreboard')
            points = -1
        teams.append({'teamId': tid, 'nameShort': expected[side]['names']['short'], 'isHome': side == 'home'})
        lines = []
        for player in players:
            if player.team_id == tid:
                raw = {field: getattr(player, key) for key, field in FIELDS.items()}
                raw.update(firstName=player.name, lastName='', minutesPlayed=str(player.minutes))
                lines.append(raw)
        groups.append({'teamId': tid, 'teamStats': {'points': points}, 'playerStats': lines})
    box = {'contestId': game.id.removeprefix('ncaa-'), 'sportCode': {'M': 'MBB', 'W': 'WBB'}[game.league],
           'status': 'F', 'teams': teams, 'teamBoxscore': groups, 'rhm_box_source': 'espn',
           'rhm_official_box_url': f'https://www.espn.com/{LEAGUES[game.league]}/boxscore/_/gameId/{candidate.id}'}
    read_players(game, box, partial=partial)
    return box


def load_box(game, directory):
    path = directory / (game.id + '.json')
    waiting = directory / ('unresolved-' + game.id + '.json')
    previous = read_json(waiting) if waiting.exists() else {}
    tried = ['ncaa']
    errors = []
    http = None
    game.players = []
    verified = {}
    held = {}
    def accept(box):
        players = read_players(game, box, partial=True)
        held.update(game.event['held_teams'])
        for player in players:
            verified[player.team_id] = [p for p in players if p.team_id == player.team_id]
            held.pop(player.team_id, None)
        game.players = [p for group in verified.values() for p in group]
        game.event['held_teams'] = dict(held)
        if held:
            write_json(path, box)
            raise ValueError('; '.join(v['school'] + ': ' + v['reason'] for v in held.values()))
        box.setdefault('rhm_sources_tried', tried[:])
        write_json(path, box)
        game.players, game.issue = [p for group in verified.values() for p in group], ''
        game.event.pop('held_reason', None)
        game.event['box_source'] = box.get('rhm_box_source', 'ncaa')
        game.event['sources_tried'] = box.get('rhm_sources_tried', tried[:])
        if box.get('rhm_official_box_url'):
            game.event['box_url'] = box['rhm_official_box_url']
    try:
        saved = read_json(path) if path.exists() else previous.get('invalid_box')
        if saved is not None:
            try:
                accept(saved)
                return
            except (ValueError, KeyError, TypeError) as exc:
                errors.append(str(exc))
        if previous.get('retry_at', 0) > time.time():
            game.issue = '' if game.players else previous['issue']
            game.event['held_reason'] = previous['issue']
            game.event['sources_tried'] = previous.get('sources_tried', tried)
            return
        http = PublicHTTP(delay=0.6, retries=0, timeout=7)
        if saved is None:
            try:
                saved = official_box(http, game.id.removeprefix('ncaa-'))
                accept(saved)
                return
            except (FetchError, ValueError, KeyError, TypeError) as exc:
                errors.append(str(exc))
                if saved is not None:
                    previous['invalid_box'] = saved
        if not game.final:
            raise ValueError('Fallback requires a final game')
        tried.append('espn')
        try:
            recovered = espn_box(http, game, directory, partial=True)
            # Keep NCAA person keys so existing held drafts reconcile normally.
            old_ids = {t.get('isHome'): str(t['teamId']) for t in (saved or {}).get('teams', [])}
            remap = {str(t['teamId']): old_ids.get(t['isHome'], str(t['teamId']))
                     for t in recovered['teams']}
            for row in recovered['teamBoxscore']:
                row['teamId'] = remap[str(row['teamId'])]
            for team in recovered['teams']:
                team['teamId'] = remap[str(team['teamId'])]
            accept(recovered)
            return
        except (FetchError, OSError, ValueError, KeyError, TypeError) as exc:
            errors.append('ESPN: ' + str(exc))
        if previous.get('refetch_at', 0) <= time.time() - 21600:
            tried.append('ncaa-refetch')
            previous['refetch_at'] = time.time()
            # Persist before I/O, including failed requests and interrupted runs.
            write_json(waiting, dict(previous, issue='NCAA fresh refetch pending', sources_tried=tried))
            try:
                fresh = official_box(http, game.id.removeprefix('ncaa-'))
                fresh['rhm_box_source'] = 'ncaa-refetch'
                accept(fresh)
                return
            except (FetchError, ValueError, KeyError, TypeError) as exc:
                errors.append('NCAA fresh: ' + str(exc))
        else:
            errors.append('NCAA fresh refetch rate-limited (6 h)')
        if game.id in REVIEWED_BOXES and saved:
            tried.append('reviewed-school')
            recovered = fallback(REVIEWED_BOXES[game.id], game, saved)
            recovered['rhm_official_box_url'] = REVIEWED_BOXES[game.id]
            recovered['rhm_box_source'] = 'reviewed-school'
            accept(recovered)
            return
    except (FetchError, OSError, KeyError, ValueError, TypeError) as exc:
        errors.append(str(exc))
    finally:
        if http is not None:
            http.close()
    game.issue = '' if game.players else '; '.join(errors)
    game.event['held_reason'] = '; '.join(errors)
    game.event['held_teams'] = held
    game.event['sources_tried'] = tried
    write_json(waiting, dict(previous, issue='; '.join(errors), retry_at=time.time() + 270,
                             origin='ncaa-official', sources_tried=tried))


def lower_divisions(day, data_dir, http, divisions=(2, 3)):
    directory = Path(data_dir) / day.isoformat()
    games, issues, seen = [], [], set()
    def load_board(league, division):
        path = directory / f'scoreboard-ncaa-{league}-d{division}.json'
        cached = read_json(path) if path.exists() else None
        try:
            fresh = official_board(http, day, league, division)
            if not fresh['games'] and cached and cached.get('games'):
                raise FetchError('Unexpectedly empty official scoreboard; retaining prior games')
            # Verify parsable game rows before replacing a useful snapshot.
            _ = [game_from_ncaa(row['game'], league, division) for row in fresh['games']]
            write_json(path, fresh)
            return fresh
        except (FetchError, OSError, KeyError, TypeError, ValueError) as exc:
            if cached is None:
                raise
            issues.append(f'NCAA {league} D-{division} scoreboard stale: {exc}')
            return cached
    for league in SPORTS:
        try:
            d1 = load_board(league, 1)
            excluded = {str(item['game']['gameID']) for item in d1['games']}
        except (FetchError, KeyError, TypeError) as exc:
            # Don't risk double drafts for cross-division games if dedup source is down.
            issues.append(f'NCAA {league} D-I cross-division check unavailable: {exc}')
            continue
        for division in divisions:
            try:
                board = load_board(league, division)
                staged = [game_from_ncaa(item['game'], league, division) for item in board['games']]
                for g in staged:
                    if (league, g.id) not in seen and g.id.removeprefix('ncaa-') not in excluded:
                        seen.add((league, g.id))  # contest ids are only unique within a league
                        games.append(g)
            except (FetchError, OSError, KeyError, TypeError, ValueError) as exc:
                issues.append(f'NCAA {league} D-{division} scoreboard: {exc}')
    finals = [g for g in games if g.final]
    # Bounded I/O pool. Cached finals never hit the external endpoint again.
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda g: load_box(g, directory), finals))
    issues.extend(f'{g.id} {g.name}: {g.issue}' for g in finals if g.issue)
    return games, issues
