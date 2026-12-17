"""Who needs a handle next: rostered players by division, starters (20+ min/game) first."""
import threading
import time

USABLE = ('confirmed', 'likely', 'human confirmed')


def _players_sql(division):
    """The ranked-players query; handle columns are joined live."""
    if division == 1:
        facts_join, div_where = 'JOIN roster_facts f ON f.player_id = p.id AND f.division = ?', ''
    else:
        facts_join = 'LEFT JOIN roster_facts f ON f.player_id = p.id'
        div_where = '''AND (f.division = ? OR (f.player_id IS NULL AND COALESCE(p.division,
                 (SELECT g2.division FROM stat_lines s2 JOIN games g2 ON g2.id = s2.game_id
                  WHERE s2.player_id = p.id GROUP BY g2.division ORDER BY count(*) DESC, g2.division LIMIT 1)) = ?))'''
    return f'''
        SELECT p.id AS player_id, p.name, COALESCE(f.school, p.school) AS school, p.league,
               round(a.mpg, 1) AS mpg, round(a.ppg, 1) AS ppg, a.gp, COALESCE(f.jersey, p.number, '') AS jersey,
               COALESCE(f.class_year, p.class_year, '') AS class_year, COALESCE(f.hometown, '') AS hometown,
               COALESCE(f.position, '') AS position
        FROM (SELECT s.player_id, avg(s.minutes) mpg, avg(s.pts) ppg, count(*) gp
              FROM stat_lines s JOIN games g ON g.id = s.game_id
              WHERE s.active = 1 AND g.final = 1 GROUP BY s.player_id) a
        JOIN players p ON p.id = a.player_id
        {facts_join}
        WHERE a.mpg >= ? {div_where}
        ORDER BY a.ppg DESC'''


_PLAYERS_CACHE = {}
_PLAYERS_TTL = 300.0
_FILL_LOCK = threading.RLock()  # one cold computation at a time; concurrent requests wait instead of repeating it


def _players_key(db):
    return (_top_scorers_key(db), db.total_changes,
            db.execute('SELECT count(*) FROM games WHERE final = 1').fetchone()[0],
            db.execute('SELECT count(*) FROM players').fetchone()[0])


def _base_players(db, division, min_minutes):
    """Every rostered player of a division averaging min_minutes+, ranked by points per game, handles left out.

    The season aggregate behind this takes seconds on the full database, so it is cached until stats, rosters
    or the player list change (or two minutes pass); handle/tier are overlaid fresh by players()."""
    key = (_players_key(db), division, float(min_minutes))
    hit = _PLAYERS_CACHE.get(key)
    if hit and time.monotonic() - hit[0] < _PLAYERS_TTL:
        return hit[1]
    with _FILL_LOCK:
        hit = _PLAYERS_CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _PLAYERS_TTL:
            return hit[1]
        params = [division, min_minutes] if division == 1 else [min_minutes, division, division]
        rows = [dict(r) for r in db.execute(_players_sql(division), params)]
        for old in [k for k in _PLAYERS_CACHE if k[1:] == key[1:] or k[0] != key[0]]:
            del _PLAYERS_CACHE[old]
        _PLAYERS_CACHE[key] = (time.monotonic(), rows)
        return rows


def load_handles(db):
    """{player_id: (handle, tier)} for every player, read once (the table has ~42k rows).
    Pass it to players/summary/top_scorers via handles= when a report calls them several times."""
    return {r['player_id']: (r['handle'] or '', r['tier'] or '')
            for r in db.execute('SELECT player_id, handle, tier FROM handles')}


def players(db, division=1, min_minutes=20.0, missing_only=True, league='', limit=5000, handles=None):
    """Rows ordered by points per game.

    D1 requires an ESPN roster_facts row (so non-D1 opponents in D1 games are excluded).
    ESPN rosters exist only for D1, so for D2/D3 a player without any roster_facts row
    (i.e. not a known D1 player) counts when players.division, or else the most common
    games.division among their stat lines, equals the requested division.
    """
    base = _base_players(db, division, min_minutes)
    if handles is None:
        handles = load_handles(db)
    out = []
    for r in base:
        if league and r['league'] != league:
            continue
        handle, tier = handles.get(r['player_id'], ('', ''))
        if missing_only and handle and tier in USABLE:
            continue
        out.append(dict(r, handle=handle, tier=tier))
        if len(out) >= limit:
            break
    return out


def summary(db, division=1, min_minutes=20.0, handles=None):
    out = {}
    everyone = players(db, division, min_minutes, missing_only=False, limit=10 ** 9, handles=handles)
    for league in ('M', 'W'):
        rows = [r for r in everyone if r['league'] == league]
        have = sum(1 for r in rows if r['handle'] and r['tier'] in USABLE)
        out[league] = {'players': len(rows), 'with_handle': have, 'missing': len(rows) - have}
    return out


_TOP_SCORERS_CACHE = {}


def _top_scorers_key(db):
    path = next(r[2] for r in db.execute('PRAGMA database_list') if r[1] == 'main')
    # Separate private in-memory databases, which have no file path.
    source = path or db
    return (source, db.execute('SELECT max(rowid) FROM stat_lines').fetchone()[0],
            # No handles part: handle/tier are re-read on every call, so saves keep the cache warm.
            db.execute('SELECT count(*) FROM roster_facts').fetchone()[0])


def top_scorers(db, per_team=5, division=None, league='', missing_only=True, handles=None):
    """Cache season rankings across filters; always read current handle status (or the handles= snapshot)."""
    key = _top_scorers_key(db)
    cached = _TOP_SCORERS_CACHE.get(key)
    if cached is None:
        with _FILL_LOCK:  # a second request waits for the first fill instead of repeating the 3 s query
            cached = _TOP_SCORERS_CACHE.get(key)
            if cached is None:
                cached = _ranked_top_scorers(db)
                # Retain only the latest snapshot of each database.
                for old in list(_TOP_SCORERS_CACHE):
                    if old[0] == key[0]:
                        del _TOP_SCORERS_CACHE[old]
                _TOP_SCORERS_CACHE[key] = cached
    if handles is None:
        handles = load_handles(db)
    identities, rows = cached
    divisions = (division,) if division is not None else (1, 2, 3)
    identity = {pid: r for d in divisions for pid, r in identities.get(d, {}).items()
                if not league or r['league'] == league}
    counts, out = {}, []
    for row in rows:
        pid, team = row['player_id'], row['team_id']
        if pid not in identity:
            continue
        counts[team] = counts.get(team, 0) + 1
        if counts[team] > per_team:
            continue
        handle, tier = handles.get(pid, ('', ''))
        r = dict(identity[pid], team=row['team'], team_rank=counts[team],
                 ppg=round(row['ppg'], 1), mpg=round(row['mpg'], 1), gp=row['gp'],
                 handle=handle, tier=tier)
        if not missing_only or not (handle and tier in USABLE):
            out.append(r)
    return out


def _ranked_top_scorers(db):
    """Season leaders on each player's latest active, final team; filter after ranking."""
    identities = {d: {} for d in (1, 2, 3)}
    identity_rows = db.execute("""
        SELECT p.id player_id, p.name, COALESCE(f.school,p.school) school, p.league,
               round(a.mpg,1) mpg, round(a.ppg,1) ppg, a.gp,
               COALESCE(f.jersey,p.number,'') jersey,
               COALESCE(f.class_year,p.class_year,'') class_year,
               COALESCE(f.hometown,'') hometown, COALESCE(f.position,'') position,
               CASE WHEN f.player_id IS NOT NULL THEN f.division
                    ELSE COALESCE(p.division,
                        (SELECT g2.division FROM stat_lines s2 JOIN games g2 ON g2.id=s2.game_id
                         WHERE s2.player_id=p.id GROUP BY g2.division
                         ORDER BY count(*) DESC,g2.division LIMIT 1)) END worklist_division,
               f.player_id fact_player
        FROM (SELECT s.player_id, avg(s.minutes) mpg, avg(s.pts) ppg, count(*) gp
              FROM stat_lines s JOIN games g ON g.id=s.game_id
              WHERE s.active=1 AND g.final=1 GROUP BY s.player_id) a
        JOIN players p ON p.id=a.player_id
        LEFT JOIN roster_facts f ON f.player_id=p.id
        WHERE a.mpg >= 0 ORDER BY a.ppg DESC
    """)
    for row in identity_rows:
        r = dict(row)
        d = r.pop('worklist_division')
        fact_player = r.pop('fact_player')
        if d in identities and (d != 1 or fact_player is not None):
            r.update(handle='', tier='')
            identities[d][r['player_id']] = r
    rows = db.execute("""
        WITH lines AS (
            SELECT s.*, g.day, g.tip FROM stat_lines s JOIN games g ON g.id=s.game_id
            WHERE s.active=1 AND g.final=1
        ), latest AS (
            SELECT player_id, team_id, row_number() OVER
                (PARTITION BY player_id ORDER BY day DESC, tip DESC, game_id DESC) n FROM lines
        ), averages AS (
            SELECT s.player_id, s.team_id, avg(s.pts) ppg, avg(s.minutes) mpg,
                   sum(s.pts) points, sum(s.minutes) minutes, count(*) gp
            FROM lines s JOIN latest l ON l.player_id=s.player_id AND l.team_id=s.team_id AND l.n=1
            GROUP BY s.player_id, s.team_id
        ) SELECT a.*, t.name team FROM averages a JOIN teams t ON t.id=a.team_id
        ORDER BY a.team_id, a.ppg DESC, a.points DESC, a.minutes DESC, a.player_id
    """).fetchall()
    return identities, [dict(r) for r in rows]


def lookup_pool(db, division=1, min_minutes=20., max_minutes=None, missing_only=True, limit=100000):
    """Missing team leaders first, then the original minutes pool."""
    top = top_scorers(db, division=division)
    rest = players(db, division, min_minutes, missing_only=missing_only, limit=limit)
    rest = [r for r in rest if max_minutes is None or (r['mpg'] or 0) < max_minutes]
    seen = {r['player_id'] for r in top}
    return top + [r for r in rest if r['player_id'] not in seen]


def priority_order(order, ranked, checked=(), done=()):
    """Keep all completed indices fixed; prioritize only the untouched suffix."""
    seen = set(order)
    order = list(order) + [p for p in ranked if p not in seen]
    checked = set(checked)
    cut = max([0] + [i + 1 for i, p in enumerate(order) if p in checked]
              + [int(r.get('end_index', 0)) for r in done])
    tail = order[cut:]
    wanted = set(ranked)
    return order[:cut] + [p for p in ranked if p in tail] + [p for p in tail if p not in wanted]
