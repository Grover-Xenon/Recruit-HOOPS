"""PC side: list every player the report has picked this season (cloud/picks.py) who has no handle to message.

    .venv/Scripts/python cloud/missing_list.py      writes reports/missing-handles-DATE.csv, changes nothing else

Same columns as the handle list, so it can be filled in and added with: cloud/new_list.py FILE.csv --add --apply
Players who come up most often are first. possible_handle is an unchecked guess the bot already had (or an unproven candidate, code 'u'); it is never used as a found handle, and its player stays in this queue.
"""
import csv
import json
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from match import find, name_key, prepare, suffix_token  # noqa: E402
from picks import picks  # noqa: E402
from recruit_hoops.models import Player  # noqa: E402

LIST = ['player_name', 'school', 'division', 'gender', 'ppg', 'instagram_handle', 'instagram_url', 'confidence', 'match_evidence', 'status']
EXTRA = ['times_listed', 'last_listed', 'best_line', 'possible_handle']


def missing(db, index):
    """One row per person, most appearances on the report first.

    name_key merges 'John Smith' and 'John Smith Jr.' on purpose (sources
    disagree about the suffix), so one person under two numbers stays one
    row. But when both spellings play in the same game they are two
    teammates: those identities split by suffix (or by source key when even
    the suffix agrees), both lines count for picks, and a handle matched by
    name alone no longer hides either of them.
    """
    index = prepare(index)
    seen = list(db.execute('''SELECT s.game_id,s.source_key,s.stats,g.day,p.league,g.division,p.name,p.school
            FROM stat_lines s JOIN games g ON g.id=s.game_id JOIN players p ON p.id=s.player_id
            WHERE g.final=1 AND g.issue='' AND s.active=1 ORDER BY s.game_id'''))
    in_game = defaultdict(set)  # (game, name key, school, league) -> {(key, suffix)}
    for game, key, _stats, _day, league, _division, name, school in seen:
        in_game[game, name_key(name), school, league].add((key, suffix_token(name)))
    split = {}  # (name key, school, league) -> 'suffix' or 'key'
    for (_game, nk, school, league), who_keys in in_game.items():
        if len({k for k, _s in who_keys}) > 1:
            split[nk, school, league] = 'suffix' if len({s for _k, s in who_keys}) > 1 else 'key'

    def identity(key, name, school, league):
        base = (name_key(name), school, league)
        how = split.get(base)
        return base + ((how, suffix_token(name) if how == 'suffix' else key) if how else None,)

    people, points, lines, listed, last, best = {}, defaultdict(dict), defaultdict(dict), Counter(), {}, {}
    for game, key, stats, day, league, division, name, school in seen:
        who = identity(key, name, school, league)
        person = people.setdefault(who, {'keys': set(), 'name': name, 'divisions': Counter()})
        person['keys'].add(key)
        person['divisions'][division] += 1  # a small school's one game against D1 does not make it D1
        player = Player(**json.loads(stats))
        points[who][game] = player.pts
        lines[game, day][who] = player  # one line per person, even when a game has them under two numbers
    for (game, day), players in lines.items():
        owner = {id(p): who for who, p in players.items()}
        for player, _ in picks(players.values()):
            who = owner[id(player)]
            listed[who] += 1
            last[who] = max(day, last.get(who, ''))
            best[who] = max(best.get(who, (-99, '')), (player.efficiency, f'{player.pts} pts, {player.reb} reb, {player.ast} ast, {player.stl} stl, {player.blk} blk vs {player.opponent} {day}'))
    guess = dict(db.execute("""SELECT i.id,c.handle FROM candidates c JOIN player_ids i ON i.player_id=c.player_id
                               WHERE c.status IN ('new','needs_evidence') ORDER BY c.score"""))
    rows = []
    for who, times in listed.items():
        person, (_nk, school, league, split_by) = people[who], who
        name, division = person['name'], person['divisions'].most_common(1)[0][0]
        hits = [find(index, SimpleNamespace(key=k, league=league, school=school, name=name)) for k in person['keys']]
        if split_by:
            # A name-matched handle belongs to one of the teammates, unknown
            # which; only a handle on this person's own key settles it.
            hits = [index.handles.get(k, ('', '')) for k in person['keys']]
        if any(h and code in ('c', 'l', 's') for h, code in hits):
            continue
        maybe = [h for h, code in hits if h and code in ('r', 'u')] + [guess[k] for k in person['keys'] if k in guess]
        scored = points[who].values()
        rows.append({'player_name': name, 'school': school, 'division': division, 'gender': league, 'ppg': round(sum(scored) / len(scored), 1),
                     'status': 'needs_handle', 'times_listed': times, 'last_listed': last[who], 'best_line': best[who][1],
                     'possible_handle': maybe[0] if maybe else ''})
    return sorted(rows, key=lambda r: (-r['times_listed'], -r['ppg'], r['player_name']))


def main():
    index = prepare(json.loads((HERE / 'handles.json').read_text(encoding='utf-8')))
    with closing(sqlite3.connect(f'file:{(ROOT / "data/hopper.sqlite3").as_posix()}?mode=ro', uri=True, timeout=60)) as db:
        rows = missing(db, index)
    (ROOT / 'reports').mkdir(exist_ok=True)
    path = ROOT / 'reports' / f'missing-handles-{time.strftime("%Y%m%d")}.csv'
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        out = csv.DictWriter(f, LIST + EXTRA)
        out.writeheader()
        out.writerows(rows)
    print(f'{len(rows)} players, {sum(bool(r["possible_handle"]) for r in rows)} with an unchecked guess\n{path}')


if __name__ == '__main__':
    main()
