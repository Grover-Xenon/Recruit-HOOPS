"""PC side: swap in a new version of Nash's handle list, for the cloud bot and the PC bot together.

    .venv/Scripts/python cloud/new_list.py LIST.csv            compare only, changes nothing
    .venv/Scripts/python cloud/new_list.py LIST.csv --apply    swap it in, test it, write the import report
    .venv/Scripts/python cloud/new_list.py MORE.csv --add      same, but add these players to the list in use
    .venv/Scripts/python cloud/new_list.py --report            test and report on the list in use

LIST.csv is all-divisions-combined.csv: every player, with the handle left blank when there is none.
Every handle on it is taken as right. A handle that is no longer on it is retired everywhere, and
neither bot picks it up again unless a later list has it back.
With --add, MORE.csv holds only some players (cloud/missing_list.py makes one). Rows still blank are skipped.
"""
import argparse
import csv
import difflib
import json
import shutil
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

import build_bundle  # noqa: E402
import fill_database  # noqa: E402
import sheet_match  # noqa: E402
from match import find, name_key, normalize_division, normalize_gender, prepare  # noqa: E402
from recruit_hoops.handles import clean_handle  # noqa: E402

NEEDED = {'player_name', 'school', 'division', 'gender', 'instagram_handle', 'confidence'}
GROUPS = [(d, g) for d in '123' for g in 'MW']


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    missing = NEEDED - set(rows[0] if rows else ())
    if missing:
        raise SystemExit(f'Not a handle list: no column {", ".join(sorted(missing))}')
    return rows


def who(r):
    return (name_key(r.get('player_name') or ''), (r.get('school') or '').strip(),
            normalize_division(r.get('division')), normalize_gender(r.get('gender')))


def handle_of(r):
    return clean_handle(r.get('instagram_handle') or '').lower()


def compare(old, new):
    """(changes, players gone from the list, players new to it). A change is (row, old handle, new handle)."""
    before = {who(r): handle_of(r) for r in old}
    now = {who(r) for r in new}
    changes = [(r, before.get(who(r), ''), handle_of(r)) for r in new if before.get(who(r), '') != handle_of(r)]
    return changes, [r for r in old if who(r) not in now], [r for r in new if who(r) not in before]


def add(old, more):
    """The list in use with these players' handles put in: changed where they are on it, else added at the end.
    Two filled rows for one player with different handles stop the add: picking
    one silently could message a stranger."""
    fresh = {}
    for r in more:
        if not handle_of(r):
            continue
        if who(r) in fresh and handle_of(fresh[who(r)]) != handle_of(r):
            raise SystemExit(f"Two different handles for {r['player_name']} at {r['school']}: "
                             f"@{handle_of(fresh[who(r)])} and @{handle_of(r)}. Fix the list and run again.")
        fresh[who(r)] = r
    rows = [dict(r, **{k: v for k, v in fresh.pop(who(r)).items() if k in r}) if who(r) in fresh else r for r in old]
    return rows + [{k: r.get(k) or '' for k in old[0]} for r in fresh.values()]


def retire(known, old, new):
    """Every handle that has ever left the list and is not on it now."""
    on = {handle_of(r) for r in new}
    return sorted((set(known) | {handle_of(r) for r in old}) - on - {''})


def prove(index, rows, seen):
    """Look every player up the way the live bot does, for every box score line of the season.

    key: by the player's number. name: as if the number had never been seen, so by school and name only.
    wrong: a box score player who was given a listed handle that belongs to another name.
    spelled: the same, but the two names are nearly equal (Matt and Matthew), so it's listed to look at."""
    index = prepare(index)
    owners = defaultdict(set)
    for r in rows:
        if r['handle']:
            owners[r['handle']].add((r['gender'], name_key(r['player_name'])))
    by_name = prepare({'names': index.names})
    found, wrong, spelled = {'key': set(), 'name': set()}, set(), set()
    for league, school, name, key in {s[:4] for s in seen}:
        player = SimpleNamespace(key=key, league=league, school=school, name=name)  # all that find() reads
        for how, use in (('key', index), ('name', by_name)):
            handle, code = find(use, player)
            if code in ('', 'x', 'u') or handle.lower() not in owners:
                continue  # unproven is a candidate, not a found (or wrong) handle
            if (league, name_key(name)) not in owners[handle.lower()]:
                near = any(g == league and difflib.SequenceMatcher(None, n, name_key(name)).ratio() >= 0.85 for g, n in owners[handle.lower()])
                (spelled if near else wrong).add((name, school, handle))
            elif code != 'r':  # r would show as 'check first', so it isn't a clean match
                found[how].add((league, name_key(name), handle.lower()))
    return found, sorted(wrong), sorted(spelled)


def report(index, rows, unplaced, seen, changes=()):
    """The import report: counts by division and team, then every name that needs a person."""
    found, wrong, spelled = prove(index, rows, seen)
    count, first, lost = defaultdict(Counter), set(), []
    for r in rows:
        group = count[normalize_division(r.get('division')), normalize_gender(r.get('gender'))]
        hit = (r['gender'], name_key(r['player_name']), r['handle'])
        if not (r['instagram_handle'] or '').strip():
            group['blank'] += 1
        elif r['handle'] in first:
            group['duplicate'] += 1
        elif hit in found['key']:
            group['matched'] += 1
            group['flagged'] += (r.get('confidence') or '').strip().lower() in ('medium', 'unproven')
            group['by name alone'] += hit in found['name']
        else:
            group['error'] += 1
            lost.append(r)
        first.add(r['handle'])
    cols = ('matched', 'by name alone', 'flagged', 'blank', 'duplicate', 'error')
    lines = [f'# Handle import report, {time.strftime("%Y-%m-%d %H:%M")}', '',
             '| | ' + ' | '.join(cols) + ' |', '|---' * (len(cols) + 1) + '|']
    sums = [(f'D{d} {g}', count[d, g]) for d, g in GROUPS]
    for label, pick in (('Women', 'W'), ('Men', 'M'), ('All', 'MW')):
        sums.append((label, sum((count[d, g] for d, g in GROUPS if g in pick), Counter())))
    lines += [f'| {label} | ' + ' | '.join(str(c[k]) for k in cols) + ' |' for label, c in sums]
    lines += ['', '"By name alone" repeats the search with every player number hidden, as for a player the bot meets for the first time.',
              '', f'Handles given to the wrong name: {len(wrong)}']
    lines += [f'- {name}, {school}: @{handle}' for name, school, handle in wrong]
    for title, items in (('Not matched', [f'{r["player_name"]}, {r["school"]} (D{r["division"]} {r["gender"]})' for r in lost]),
                         ('Why', [f'{r["player_name"]}, {r["school"]}: {r["why"]}' for r in unplaced]),
                         ('Box score spells the name differently', [f'{name}, {school}: @{handle}' for name, school, handle in spelled]),
                         ('Flagged on the list, check before messaging (medium) or prove first (unproven)', [f'{r["player_name"]}, {r["school"]}: @{r["handle"]}' for r in rows if (r.get('confidence') or '').strip().lower() in ('medium', 'unproven')]),
                         ('Changed in this version', [f'{r["player_name"]}, {r["school"]}: {"@" + a if a else "none"} to {"@" + b if b else "none"}' for r, a, b in changes])):
        if items:
            lines += ['', f'## {title} ({len(items)})', *(f'- {i}' for i in items)]
    return '\n'.join(lines) + '\n', sums[-1][1], wrong


def check(changes=()):
    """Test and report on what is in place now."""
    index = prepare(json.loads((HERE / 'handles.json').read_text(encoding='utf-8')))
    with closing(sqlite3.connect(f'file:{fill_database.DB.as_posix()}?mode=ro', uri=True, timeout=60)) as db:
        seen = sheet_match.box_scores(db)
    rows = [dict(r, handle=handle_of(r), gender=normalize_gender(r.get('gender')),
                 division=normalize_division(r.get('division')),
                 confidence=(r.get('confidence') or '').strip().lower()) for r in read(sheet_match.SHEET)]
    with open(HERE / 'unplaced.csv', encoding='utf-8-sig', newline='') as f:
        text, total, wrong = report(index, rows, list(csv.DictReader(f)), seen, changes)
    path = ROOT / 'reports' / f'handle-import-{time.strftime("%Y%m%d-%H%M")}.md'
    path.write_text(text, encoding='utf-8')
    print(dict(total), 'wrong:', len(wrong), '\n' + str(path))
    return 1 if wrong or total['error'] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('list', type=Path, nargs='?')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--add', action='store_true')
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()
    if args.report or not args.list:
        return check()
    old, new = read(sheet_match.SHEET), read(args.list)
    if args.add:
        new = add(old, new)
    changes, gone, added = compare(old, new)
    for r, a, b in changes:
        print(f'{r["player_name"]} | {r["school"]} | {a or "none"} -> {b or "none"}')
    bad = [r['player_name'] for r in new if (r['instagram_handle'] or '').strip() and not handle_of(r)]
    have = [sum(bool(handle_of(r)) for r in rows) for rows in (old, new)]
    print(f'{len(changes)} changes, {len(gone)} players gone, {len(added)} new players, handles {have[0]} -> {have[1]}, not valid: {bad}')
    if have[1] < 0.9 * have[0]:
        raise SystemExit('Stopped: this list has far fewer handles than the one in use, so it looks cut short.')
    if not args.apply:
        return 0
    stamp = time.strftime('%Y%m%d-%H%M%S')
    retired = sheet_match.RETIRED
    for path in (sheet_match.SHEET, retired):
        if path.exists():
            shutil.copy2(path, HERE / 'backups' / f'{path.stem}-{stamp}{path.suffix}')
    retired.write_text(json.dumps(retire(sheet_match.load_retired(), old, new), indent=0), encoding='utf-8')
    if args.add:
        with open(sheet_match.SHEET, 'w', encoding='utf-8', newline='') as f:
            out = csv.DictWriter(f, list(old[0]))
            out.writeheader()
            out.writerows(new)
    else:
        shutil.copyfile(args.list, sheet_match.SHEET)
    build_bundle.main()
    print('PC bot:', fill_database.update(apply=True))
    build_bundle.main()  # again, now that the PC bot's own records agree with the list
    return check(changes)


if __name__ == '__main__':
    raise SystemExit(main())
