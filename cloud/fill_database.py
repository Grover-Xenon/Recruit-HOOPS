"""PC side: give the PC bot's own database the handles the cloud index already has.

    .venv/Scripts/python cloud/fill_database.py            dry run, counts only
    .venv/Scripts/python cloud/fill_database.py --apply    write them
    .venv/Scripts/python cloud/fill_database.py --undo FILE

Fills players with no handle, and replaces a handle the list in use has changed or dropped. A handle
a person confirmed is never touched. One person can sit in the database twice; the bot's own rule allows
a handle on one of those records only, so a record whose twin already has it is left alone.
"""
import argparse
import json
import sqlite3
import sys
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import sheet_match  # noqa: E402
from match import prepare  # noqa: E402
from recruit_hoops.worklist import USABLE  # noqa: E402

DB = ROOT / 'data/hopper.sqlite3'
SHEET = 'Nash CSV 2026-12-11 (Muse confirming)'  # build_bundle.py reads this prefix as "from the spreadsheet"
COPY = 'Copied from the same player under another record'
OFF = "Off Nash's list"  # also the reason on the bot's own block list, so its finder can't bring the handle back
KEEP = ('handle', 'tier', 'evidence', 'last_checked', 'result')


def plan(db, index, stale=lambda *_: False):
    index = prepare(index)
    """([(player id, handle, source)] to save, a count of every case, {player id: handle being replaced})."""
    last = dict(db.execute('SELECT s.player_id,max(g.day) FROM stat_lines s JOIN games g ON g.id=s.game_id GROUP BY 1'))
    held = dict(db.execute("SELECT player_id,handle FROM handles WHERE handle<>''"))
    listed, swap = {}, {}
    for key, pid in db.execute('SELECT id,player_id FROM player_ids'):
        handle, code = index.handles.get(key, ('', ''))
        if code == 's':
            listed.setdefault(pid, set()).add(handle.lower())
    for pid, handle, source, human, league, name in db.execute('''SELECT h.player_id,h.handle,h.source,h.human_confirmed,p.league,p.name
            FROM handles h JOIN players p ON p.id=h.player_id WHERE h.handle<>'' '''):
        if not human and (stale(league, name, handle, source) or handle.lower() not in listed.get(pid, {handle.lower()})):
            swap[pid] = handle
            del held[pid]
    owners = {h for pid, h in db.execute(f"SELECT player_id,lower(handle) FROM handles WHERE handle<>'' AND tier IN {USABLE}") if pid in last and pid not in swap}
    counts, people, best = Counter(), {}, {}
    for key, pid in db.execute('SELECT id,player_id FROM player_ids'):
        handle, code = index.handles.get(key, ('', ''))
        if handle and code in ('c', 'l', 's') and pid not in held:
            people.setdefault(pid, {})[handle.lower()] = (handle, SHEET if code == 's' else COPY)
    for pid, found in people.items():
        if len(found) > 1:
            counts['two handles for one player, skipped'] += 1
            continue
        (low, hit), = found.items()
        if low in owners:
            counts['twin record already has it'] += 1
        elif low not in best or last.get(pid, '') > last.get(best[low][0], ''):
            counts['twin record already has it'] += low in best
            best[low] = (pid, *hit)
        else:
            counts['twin record already has it'] += 1
    plans = list(best.values())
    plans += [(pid, '', OFF) for pid in swap.keys() - {p[0] for p in plans}]
    counts['to fill'] = sum(p[0] not in swap for p in plans)
    counts['to replace'] = sum(p[0] in swap and p[1] != '' for p in plans)
    counts['to clear'] = sum(p[1] == '' for p in plans)
    return plans, counts, swap


def save(plans, swap):
    from recruit_hoops.board import Board
    folder = HERE / 'backups'
    undo = folder / f'fill-database-undo-{time.strftime("%Y%m%d-%H%M%S")}.json'
    with closing(sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True, timeout=60)) as db:
        before = {pid: list(db.execute(f'SELECT {",".join(KEEP)} FROM players WHERE id=?', (pid,)).fetchone()) for pid, _, _ in plans}
    undo.write_text(json.dumps(before), encoding='utf-8')
    print('undo file:', undo)
    board, done = Board(ROOT), Counter()
    for pid, handle, source in plans:
        why = 'Matched on name, school and league by cloud/sheet_match.py'
        result = {'handle': handle, 'tier': 'likely', 'status': source, 'note': why, 'checked_at': time.time(),
                  'candidates': [{'handle': handle, 'evidence': [{'source': '', 'score': 50, 'reason': why, 'kind': 'nash_csv'}]}]}
        if not handle:
            result.update(tier='needs review', note=OFF, candidates=[])
        done[board.save_handle(pid, result, source) or 'saved'] += 1
    with closing(sqlite3.connect(DB, timeout=60)) as db, db:
        db.executemany('DELETE FROM blocklist WHERE player_id=? AND handle=? AND reason=?', [(pid, h.lower(), OFF) for pid, h, _ in plans])
        db.executemany('INSERT OR IGNORE INTO blocklist VALUES(?,?,?,?)', [(pid, old.lower(), OFF, time.time()) for pid, old in swap.items()])
    return done


def update(apply):
    """Bring the PC bot's database in line with cloud/handles.json and the list in use."""
    index = json.loads((HERE / 'handles.json').read_text(encoding='utf-8'))
    with closing(sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True, timeout=60)) as db:
        plans, counts, swap = plan(db, index, sheet_match.off_list(sheet_match.load_rows(), sheet_match.load_retired()))
    return dict(counts), dict(save(plans, swap)) if apply and plans else {}


def restore(path):
    with closing(sqlite3.connect(DB, timeout=60)) as db, db:
        for pid, old in json.loads(Path(path).read_text(encoding='utf-8')).items():
            db.execute(f'UPDATE players SET {",".join(k + "=?" for k in KEEP)} WHERE id=?', (*old, pid))
            db.execute('DELETE FROM blocklist WHERE player_id=? AND reason=?', (pid, OFF))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--undo', type=Path)
    args = parser.parse_args()
    if args.undo:
        return restore(args.undo)
    print(*update(args.apply))


if __name__ == '__main__':
    main()
