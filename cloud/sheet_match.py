"""PC only: give every player in Nash's spreadsheet the handle on it, matched exactly, never guessed.

Used by build_bundle.py. A row goes to a board player only when league and name key are equal and the
school is the same school (ranked in school_rule, chosen in Boards.pick).
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from import_nash_csv import abbreviates, registry, school_names
from match import name_id, name_key, normalize_division, normalize_gender
from recruit_hoops.handles import clean_handle, normalize
from recruit_hoops.registry import resolve_school

SHEET = ROOT / 'data/nash_handles.csv'
RETIRED = HERE / 'retired_handles.json'  # handles an earlier list had and the one in use doesn't; new_list.py keeps it
FROM_SHEET = 'Nash CSV'  # how the database marks a handle that came from the list
SAME_NAME = 'two players with this name on one team'


@dataclass
class Result:
    by_key: dict  # player key -> handle
    by_name: dict  # name_id -> handle
    unplaced: list  # row + why
    # Same placements with the row's index code: 's' for a plain sheet row,
    # or the row's own 'code' (import_master passes 'l' high / 'r' medium /
    # 'u' unproven, so a medium lands as check-first, a high as ready, and
    # an unproven candidate stays unproven). When several rows reach one
    # key/name with the same handle, the weakest code wins.
    by_key_entries: dict = None  # player key -> (handle, code)
    by_name_entries: dict = None  # name_id -> (handle, code)


_CODE_STRENGTH = {'x': -2, 'u': -1, 'r': 0, 's': 1, 'l': 2, 'c': 3}  # weakest wins


def load_rows(path=SHEET):
    """Rows that have a handle, with it cleaned (instagram.com is case-blind, so lower case). A handle
    that fails cleaning stays as '' and assign() lists the row; a blank one is ignored.

    Accepts the master CSV format too (extra columns such as
    minutes_or_games/source_batch/source are ignored). For a master file,
    filter on confidence, never on status: high/medium are found, unproven
    is a name-only candidate (kept, coded 'u', never found/ready/check),
    and any other confidence is ignored whatever its status says. An
    unproven row's candidate may sit in possible_handle (its proper home)
    or instagram_handle; a possible_handle WITHOUT confidence=unproven is
    a stale queue guess (often already rejected) and is never imported.
    A plain sheet row with a handle and no confidence still counts."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        master = bool({'minutes_or_games', 'source_batch'} & set(reader.fieldnames or ()))
        rows = []
        for r in reader:
            confidence = (r.get('confidence') or '').strip().lower()
            if master and confidence not in ('high', 'medium', 'unproven'):
                continue
            raw = (r.get('possible_handle') or '') if confidence == 'unproven' else ''
            raw = raw.strip() or (r.get('instagram_handle') or '').strip()
            if raw:
                rows.append(dict(r, _raw_handle=raw))
    # Gender, division and confidence are normalized here, once: 'Women', 'D1'
    # and 'High' from a filled-in list must not silently unmatch every row.
    # Filter on confidence, never on status. The code travels with the row so
    # assign()/merge() can never upgrade a medium or unproven row to sheet.
    code = {'high': 'l', 'medium': 'r', 'unproven': 'u'}
    return [dict(r, handle=clean_handle(r['_raw_handle']),
                 player_name=(r.get('player_name') or '').strip(), school=(r.get('school') or '').strip(),
                 gender=normalize_gender(r.get('gender')), division=normalize_division(r.get('division')),
                 confidence=(r.get('confidence') or '').strip().lower(),
                 code=code.get((r.get('confidence') or '').strip().lower(), 's')) for r in rows]


def load_retired():
    return json.loads(RETIRED.read_text(encoding='utf-8')) if RETIRED.exists() else []


def off_list(rows, retired):
    """stale(league, name, handle, source): the list in use has taken this handle away from this player."""
    on, gone = {(r['gender'], name_key(r['player_name']), r['handle']) for r in rows}, set(retired)

    def stale(league, name, handle, source):
        low = handle.lower()
        return low in gone or ((source or '').startswith(FROM_SHEET) and (league, name_key(name), low) not in on)
    return stale


def box_scores(db):
    """(league, school, name, player key, game id) for every stat line of the season."""
    return [(j['league'], j['school'], j['name'], key, game)
            for key, stats, game in db.execute('SELECT source_key,stats,game_id FROM stat_lines')
            for j in [json.loads(stats)]]


def school_rule(reg):
    """rank(sheet school, board school): 3 same registry school or equal name, 2 prefix, 1 abbreviation,
    0 nothing says so, -1 two different registry schools (never the same)."""
    resolved, names, cache = {}, {}, {}

    def rank(x, b):
        if (x, b) in cache:
            return cache[x, b]
        cache[x, b] = value = _rank(x, b)
        return value

    def _rank(x, b):
        school, known, raw = names.setdefault(x, school_names(reg, x))
        other = resolved.setdefault(b, resolve_school(reg, b))
        n = normalize(b)
        if n in known or (school and other and school['name'] == other['name']):
            return 3
        if school and other:
            return -1
        # normalize() drops spaces, so 'Malone' prefixes 'maloneuniversity'
        if any(a.startswith(c) for a, c in ((n, raw), (raw, n)) if len(c) >= 5):
            return 2
        return 1 if abbreviates(b, x) else 0
    return rank


class Boards:
    """Who the box scores say played for which board spelling, by league."""

    def __init__(self, seen):
        self.cands = defaultdict(lambda: defaultdict(set))  # (league, name key) -> board school -> {(source key, game id)}
        self.roster = defaultdict(set)  # (league, board school) -> name keys
        self.spellings = defaultdict(set)  # league -> board schools
        self.links = {}
        for league, school, name, key, game in seen:
            nk = name_key(name)
            self.cands[league, nk][school].add((key, game))
            self.roster[league, school].add(nk)
            self.spellings[league].add(school)

    def same_team(self, league, school):
        """Other spellings of one team: in this league they share 3 or more name keys."""
        if (league, school) not in self.links:
            shared = Counter(s for nk in self.roster[league, school] for s in self.cands[league, nk])
            self.links[league, school] = {s for s, n in shared.items() if n >= 3 and s != school}
        return self.links[league, school]

    def pick(self, league, nk, ranks):
        """ranks: board school -> rank. Keep the highest rank, plus lower ranks that are the same team as
        a kept board. None when several top boards are not all one team."""
        top = [b for b, r in ranks.items() if r == max(ranks.values())]
        if any(b not in self.same_team(league, a) for a in top for b in top if a != b):
            return None
        return top + [b for b in ranks if b not in top and any(b in self.same_team(league, a) for a in top)]


def one_game_twice(cands, kept):
    """True when two different source keys of one name sit in one game: two people, not one."""
    games = defaultdict(set)
    for b in kept:
        for key, game in cands[b]:
            games[b, game].add(key)
    return any(len(k) > 1 for k in games.values())


def assign(rows, seen, rank, aliases):
    boards = Boards(seen)
    unplaced = [dict(r, why='handle is not a valid Instagram name') for r in rows if not r['handle']]
    rows = [r for r in rows if r['handle']]
    on_board = defaultdict(set)  # board school -> (league, name key), either team
    for (league, nk), by_school in boards.cands.items():
        for school in by_school:
            on_board[school].add((league, nk))
    ours = defaultdict(set)  # sheet school -> (league, name key) of its spreadsheet players
    for r in rows:
        ours[r['school']].add((r['gender'], name_key(r['player_name'])))
    # school_aliases.json: sheet school -> board spelling, or a list of them.
    # These are the schools whose board spelling no rule can derive (Caltech,
    # Sewanee, King (TN)); without them placement depended on two of the
    # school's players happening to share a board.
    alias = {}
    for x, targets in (aliases or {}).items():
        alias.setdefault(normalize(x), set()).update(
            normalize(b) for b in ([targets] if isinstance(targets, str) else targets))
    verdicts = {}

    def verdict(x, b):
        if (x, b) not in verdicts:
            verdicts[x, b] = 3 if normalize(b) in alias.get(normalize(x), ()) else rank(x, b)
        return verdicts[x, b]

    chosen = []
    for r in rows:
        league, x, nk = r['gender'], r['school'], name_key(r['player_name'])
        cands = boards.cands.get((league, nk), {})
        ranks = {b: v for b in cands if (v := verdict(x, b)) >= 1}
        if not ranks:  # two or more of this school's players on the same board
            ranks = {b: 0 for b in cands if verdict(x, b) == 0 and len(ours[x] & on_board[b]) >= 2}
        if not ranks:
            unplaced.append(dict(r, why='name on no board' if not cands else 'no board with this name is clearly this school'))
            continue
        kept = boards.pick(league, nk, ranks)
        if kept is None:
            unplaced.append(dict(r, why='two schools fit this player'))
            continue
        if one_game_twice(cands, kept):
            unplaced.append(dict(r, why=SAME_NAME))
            continue
        chosen.append((r, kept))

    # By name a school covers every board kept for any of its rows (either team), plus their same-team spellings.
    spelled = defaultdict(set)
    for r, kept in chosen:
        spelled[r['school']].update(kept)
    placed = []  # (row, keys, name ids)
    covered = {}  # (league, sheet school) -> every board spelling that school covers
    for r, kept in chosen:
        league = r['gender']
        keys = {key for b in kept for key, _ in boards.cands[league, name_key(r['player_name'])][b]}
        if (league, r['school']) not in covered:
            covered[league, r['school']] = spelled[r['school']].union(
                *(boards.same_team(league, b) for b in spelled[r['school']]))
        schools = covered[league, r['school']]
        placed.append((r, keys, {name_id(league, b, r['player_name']) for b in schools}))

    # Two handles reaching one key or one name id: use neither, list both.
    reached = defaultdict(set)
    for r, keys, ids in placed:
        for k in keys | ids:
            reached[k].add(r['handle'])
    by_key_entries, by_name_entries = {}, {}

    def put(entries, k, handle, code):
        old = entries.get(k)
        if old is None or _CODE_STRENGTH.get(code, 1) < _CODE_STRENGTH.get(old[1], 1):
            entries[k] = (handle, code)

    for r, keys, ids in placed:
        if any(len(reached[k]) > 1 for k in keys | ids):
            unplaced.append(dict(r, why='another row reaches the same player with a different handle'))
            continue
        code = r.get('code') or 's'
        for k in keys:
            put(by_key_entries, k, r['handle'], code)
        for k in ids:
            put(by_name_entries, k, r['handle'], code)
    return Result({k: h for k, (h, _c) in by_key_entries.items()},
                  {k: h for k, (h, _c) in by_name_entries.items()},
                  unplaced, by_key_entries, by_name_entries)


def second_records(people, seen, rank, aliases=None):
    """people: (league, school, name, handle, code) for database handles coded c or l. The same
    person can sit under another key on the boards; give that key the same handle and code."""
    boards = Boards(seen)
    found = defaultdict(dict)
    alias = {}
    for x, targets in (aliases or {}).items():
        alias.setdefault(normalize(x), set()).update(
            normalize(b) for b in ([targets] if isinstance(targets, str) else targets))
    for league, school, name, handle, code in people:
        nk = name_key(name)
        cands = boards.cands.get((league, nk), {})
        ranks = {b: v for b in cands
                 if (v := 3 if normalize(b) in alias.get(normalize(school), ()) else rank(school, b)) >= 1}
        kept = boards.pick(league, nk, ranks) if ranks else None
        if kept and not one_game_twice(cands, kept):  # two keys in one game are two people
            for b in kept:
                for key, _ in cands[b]:
                    found[key][handle.lower()] = code
    return {k: [h, c] for k, v in found.items() if len(v) == 1 for h, c in v.items()}


def merge(handles, human, reviewed, by_key, second):
    """Per key, in order: a handle a person confirmed, the spreadsheet, other database handles, second
    records, then handle_review.json (x and r only for the handle they name, c and l always). Returns the handles and every (key, sheet, other) disagreement.
    by_key values may be a bare handle (plain sheet row, code 's') or a
    (handle, code) entry; an entry's code is preserved, so a medium stays
    check-first and an unproven candidate is never upgraded to sheet."""
    out, disagree = dict(handles), []
    for key, entry in by_key.items():
        handle, code = entry if isinstance(entry, (list, tuple)) else (entry, 's')
        old = out.get(key)
        if old and old[0].lower() != handle:
            disagree.append((key, handle, old[0]))
            if code == 'u':
                continue  # a candidate never displaces an existing handle
        elif old and old[1] in ('c', 'l', 'x'):
            continue  # the database already has this handle with a better code (or marked it wrong); keep it
        if key not in human:
            # Same handle already held at a stronger code stays stronger.
            if old and old[0].lower() == handle.lower() and \
                    _CODE_STRENGTH.get(old[1], 1) > _CODE_STRENGTH.get(code, 1):
                continue
            out[key] = [handle, code]
    for key, hit in second.items():
        out.setdefault(key, hit)
    for key, (handle, code) in reviewed.items():  # last: a person's review beats every source
        if code in ('c', 'l') or key not in out or out[key][0].lower() == handle:
            out[key] = [handle, code]
    return out, disagree


def run(db, people):
    """Match the spreadsheet against this season's box scores. Returns (rows, Result, second records)."""
    seen = box_scores(db)
    rows, rank = load_rows(), school_rule(registry())
    aliases = json.loads((HERE / 'school_aliases.json').read_text(encoding='utf-8'))
    result = assign(rows, seen, rank, aliases)
    fields = ['player_name', 'school', 'division', 'gender', 'instagram_handle', 'why']
    with open(HERE / 'unplaced.csv', 'w', encoding='utf-8-sig', newline='') as f:
        out = csv.DictWriter(f, fields, extrasaction='ignore')
        out.writeheader()
        out.writerows(result.unplaced)
    for u in result.unplaced:
        print('UNPLACED', u['player_name'], '|', u['school'], '|', u['gender'], '|', u['why'])
    return rows, result, second_records(people, seen, rank, aliases)
