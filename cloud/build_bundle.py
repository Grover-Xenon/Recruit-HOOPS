"""PC side: pack what the cloud run needs into cloud/dist (bot.json + handles.json). Reads the database only."""
import base64
import json
import sqlite3
from pathlib import Path

import sheet_match
from match import compact

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODULES = ('__init__', 'analytics', 'college', 'espn', 'handles', 'http', 'models', 'school_box',
           'selection', 'stat_quality', 'storage', 'timeutil')
TIER = {'confirmed': 'c', 'human confirmed': 'c', 'likely': 'l', 'needs review': 'r', 'wrong': 'x'}


def code_of(tier, source):
    code = TIER.get(tier, 'r')
    return 's' if code == 'l' and (source or '').startswith(sheet_match.FROM_SHEET) else code  # from Nash's list, not checked by the bot itself


def export(db):
    handles, contacted, human = {}, set(), set()
    stale = sheet_match.off_list(sheet_match.load_rows(), sheet_match.load_retired())
    for key, handle, tier, source, confirmed, league, name in db.execute('''SELECT i.id,h.handle,h.tier,h.source,h.human_confirmed,p.league,p.name
            FROM player_ids i JOIN handles h ON h.player_id=i.player_id JOIN players p ON p.id=i.player_id WHERE h.handle<>'' '''):
        if not confirmed and stale(league, name, handle, source):
            continue
        handles[key] = [handle, code_of(tier, source)]
        if confirmed:
            human.add(key)
    reviewed = {k: v[:2] for k, v in json.loads((HERE / 'handle_review.json').read_text(encoding='utf-8')).items()}
    people = [(*row[:4], code_of(*row[4:6])) for row in db.execute('''SELECT p.league,p.school,p.name,h.handle,h.tier,h.source,h.human_confirmed
            FROM handles h JOIN players p ON p.id=h.player_id WHERE h.handle<>'' ''')
              if row[6] or not stale(row[0], row[2], row[3], row[5])]
    rows, sheet, second = sheet_match.run(db, [p for p in people if p[4] in ('c', 'l')])
    new_second = len(second.keys() - handles.keys() - sheet.by_key.keys())
    handles, disagree = sheet_match.merge(handles, human, reviewed, sheet.by_key_entries, second)  # codes preserved: unproven never becomes sheet
    for key, theirs, ours in disagree:
        print('DISAGREE', key, 'sheet', theirs, 'database', ours)
    print(f'sheet: {len(rows) - len(sheet.unplaced)} of {len(rows)} rows placed, {len(sheet.unplaced)} unplaced, '
          f'{len(disagree)} disagreements, {len(sheet.by_key)} keys, {len(sheet.by_name)} names, {new_second} second records')
    for key, handle in db.execute('''SELECT i2.id,q.handle FROM queue q JOIN player_ids i ON i.id=q.player_key
            JOIN player_ids i2 ON i2.player_id=i.player_id WHERE q.stage='sent' '''):
        contacted.add(key)
        if handle:
            contacted.add(handle.lower())
    contacted.update(r[0].lower() for r in db.execute('SELECT sender FROM suppressed'))
    # Compact on disk (bare handles where the code is the default); every
    # reader goes through match.prepare(), which also reads the old form.
    return compact({'handles': handles, 'names': {k: list(v) for k, v in sheet.by_name_entries.items()},
                    'contacted': sorted(contacted),
                    'ask': sorted({r['handle'] for r in rows if r.get('confidence') in ('medium', 'unproven')})})  # look before messaging; unproven is never ready


def season(db):
    rows = db.execute('''SELECT league,division,count(*),sum(final) FROM games GROUP BY 1,2 ORDER BY 1,2''').fetchall()
    first, last = db.execute('SELECT min(day),max(day) FROM games WHERE final=1').fetchone()
    nights = db.execute('SELECT count(DISTINCT day) FROM games WHERE final=1').fetchone()[0]
    handles = db.execute("SELECT count(*) FROM handles WHERE handle<>'' AND tier<>'wrong'").fetchone()[0]
    return {'season': {'rows': [{'l': a, 'd': b, 'games': c, 'finals': d} for a, b, c, d in rows],
                       'first': first, 'last': last, 'nights': nights, 'handles': handles}}


def main():
    db = sqlite3.connect(f'file:{(ROOT / "data/hopper.sqlite3").as_posix()}?mode=ro', uri=True, timeout=60)
    dist = HERE / 'dist'
    dist.mkdir(exist_ok=True)
    index, static = export(db), season(db)
    static['messages'] = {k: (ROOT / 'templates' / f).read_text(encoding='utf-8')
                          for k, f in (('original', 'balled_out_original.txt'), ('personal', 'balled_out.txt'))}
    static['logo'] = 'data:image/png;base64,' + base64.b64encode((ROOT / 'ui/rhm-mark.png').read_bytes()).decode()
    static['audit'] = json.loads((HERE / 'audit.json').read_text(encoding='utf-8'))
    (HERE / 'handles.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (HERE / 'static.json').write_text(json.dumps(static, ensure_ascii=False), encoding='utf-8')
    files = {f'recruit_hoops/{m}.py': (ROOT / f'recruit_hoops/{m}.py').read_text(encoding='utf-8') for m in MODULES}
    for name in ('run_cloud.py', 'match.py', 'picks.py', 'static.json', 'page.html'):
        files[name] = (HERE / name).read_text(encoding='utf-8')
    (dist / 'bot.json').write_text(json.dumps(files, ensure_ascii=False), encoding='utf-8')
    (dist / 'handles.json').write_bytes((HERE / 'handles.json').read_bytes())
    print(len(index['handles']), 'handle keys;', {p.name: p.stat().st_size for p in dist.iterdir()})


if __name__ == '__main__':
    main()
