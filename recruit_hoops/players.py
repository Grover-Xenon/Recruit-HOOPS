"""Permanent player identities, observations and reviewable CSV interchange."""
import csv
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from contextlib import closing
from contextlib import contextmanager

from .handles import roster_key, normalize, clean_handle
from .rosters import non_player_bio

NICKNAME_GROUPS = (
    {'robert', 'bob', 'bobby', 'rob'}, {'william', 'will', 'bill', 'billy'},
    {'michael', 'mike', 'mikey'}, {'alexander', 'alex'}, {'matthew', 'matt'},
    {'joseph', 'joe', 'joey'}, {'daniel', 'dan', 'danny'}, {'elizabeth', 'liz', 'beth'},
    {'katherine', 'kathryn', 'kate', 'katie'}, {'james', 'jim', 'jimmy'},
)


def identity(name, school, league):
    return hashlib.sha256((roster_key(name) + '|' + normalize(school) + '|' + league).encode()).hexdigest()[:24]


class Players:
    def __init__(self, path):
        path = Path(path)
        legacy = path if path.name == 'players.sqlite3' else path.parent / 'players.sqlite3'
        if path.name == 'players.sqlite3':
            path = path.with_name('hopper.sqlite3')
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as target:
            exists = target.execute("SELECT 1 FROM sqlite_master WHERE name='players'").fetchone()
            if not exists and legacy.exists() and legacy != path:
                folder = path.parent / 'backups'; folder.mkdir(exist_ok=True)
                with closing(sqlite3.connect(folder / f'hopper-before-players-{time.time_ns()}.sqlite3')) as backup:
                    target.backup(backup)
                with closing(sqlite3.connect(legacy)) as source:
                    # Import the existing tables and indexes, never remove the legacy file.
                    for name in ('players', 'observations', 'searches'):
                        schema = source.execute('SELECT sql FROM sqlite_master WHERE type=? AND name=?', ('table', name)).fetchone()
                        if schema:
                            target.execute(schema[0])
                            rows = source.execute('SELECT * FROM ' + name).fetchall()
                            if rows:
                                target.executemany('INSERT INTO ' + name + ' VALUES (' + ','.join('?' for _ in rows[0]) + ')', rows)
                    target.commit()
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS players (
                    id TEXT PRIMARY KEY, name TEXT, name_key TEXT, school TEXT, division INTEGER,
                    league TEXT, number TEXT, class_year TEXT, bio_url TEXT, roster_url TEXT,
                    handle TEXT DEFAULT '', tier TEXT DEFAULT 'needs review', evidence TEXT DEFAULT '[]',
                    last_checked REAL DEFAULT 0, result TEXT DEFAULT '{}', seen_at REAL);
                CREATE INDEX IF NOT EXISTS player_name ON players(name_key);
                CREATE TABLE IF NOT EXISTS observations (
                    id INTEGER PRIMARY KEY, player_id TEXT, checked REAL, result TEXT);
                CREATE TABLE IF NOT EXISTS searches (
                    id INTEGER PRIMARY KEY, name TEXT, school TEXT, league TEXT, searched REAL);
            ''')

    @contextmanager
    def connect(self):
        if getattr(self, '_batch', None) is not None:
            yield self._batch
            return
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @contextmanager
    def batch(self):
        with self.connect() as db:
            self._batch = db
            try:
                yield self
            finally:
                self._batch = None

    def upsert(self, row):
        league = row.get('league', '')
        key = identity(row['name'], row['school'], league)
        with self.connect() as db:
            db.execute('''INSERT INTO players(id,name,name_key,school,division,league,number,class_year,bio_url,roster_url,seen_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                seen_at=excluded.seen_at, division=COALESCE(excluded.division,players.division),
                number=CASE WHEN excluded.number<>'' THEN excluded.number ELSE players.number END,
                class_year=CASE WHEN excluded.class_year<>'' THEN excluded.class_year ELSE players.class_year END,
                bio_url=CASE WHEN excluded.bio_url<>'' THEN excluded.bio_url ELSE players.bio_url END,
                roster_url=CASE WHEN excluded.roster_url<>'' THEN excluded.roster_url ELSE players.roster_url END''',
                (key, row['name'], roster_key(row['name']), row['school'], row.get('division'), league,
                 row.get('number', ''), row.get('class_year', ''), row.get('bio_url', ''), row.get('roster_url', ''), time.time()))
        return self.get(key)

    def get(self, key):
        with self.connect() as db:
            row = db.execute('SELECT * FROM players WHERE id=?', (key,)).fetchone()
        return dict(row) if row else None

    def search(self, name, school='', league=''):
        key = roster_key(name)
        with self.connect() as db:
            # Apply identity constraints before deciding whether to try partial
            # names/nicknames and before the result limit. An exact namesake at
            # another school must not hide the requested school's player.
            db.create_function('normalized_school', 1, normalize)
            db.create_function('non_player_bio', 1, non_player_bio)
            scope, params = ' AND NOT non_player_bio(bio_url)', []
            if school:
                scope += ' AND normalized_school(school)=?'
                params.append(normalize(school))
            if league:
                scope += ' AND league=?'
                params.append(league)
            rows = db.execute('SELECT * FROM players WHERE name_key=?' + scope + ' ORDER BY school,league',
                              (key, *params)).fetchall()
            if not rows:
                # Partial names return choices, never an implicit identity assignment.
                rows = db.execute('SELECT * FROM players WHERE name_key LIKE ?' + scope + ' ORDER BY name,school LIMIT 100',
                                  ('%' + key.replace('%', '').replace('_', '') + '%', *params)).fetchall()
            if not rows and len(key.split()) >= 2:
                first, rest = key.split(' ', 1)
                # Nicknames only supply explicit identity choices. Finder never
                # auto-selects these because their normalized names differ.
                variants = set().union(*(g for g in NICKNAME_GROUPS if first in g)) - {first}
                for variant in sorted(variants):
                    rows.extend(db.execute('SELECT * FROM players WHERE name_key=?' + scope + ' ORDER BY school,league',
                                           (variant + ' ' + rest, *params)).fetchall())
        return [dict(r) for r in rows]

    def save_result(self, key, result):
        evidence = [e for c in result.get('candidates', []) for e in c.get('evidence', [])]
        stamp = result.get('checked_at', time.time())
        payload = json.dumps(result)
        with self.connect() as db:
            # Automated discoveries remain observations but cannot replace a
            # human decision. This also keeps the board handles mirror aligned.
            db.execute('''UPDATE players SET handle=?,tier=?,evidence=?,last_checked=?,result=? WHERE id=?
                AND (COALESCE(json_extract(result,'$.human_confirmed'),0)=0 OR ?=1)''',
                       (result.get('handle', ''), result.get('tier', 'needs review'), json.dumps(evidence), stamp, payload, key,
                        int(bool(result.get('human_confirmed')))))
            db.execute('INSERT INTO observations(player_id,checked,result) VALUES(?,?,?)', (key, stamp, payload))

    def export_csv(self, path):
        with self.connect() as db:
            rows = db.execute('SELECT * FROM players ORDER BY division,school,name').fetchall()
            fields = [r[1] for r in db.execute('PRAGMA table_info(players)')]
        with path.open('w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(dict(r) for r in rows)
        return len(rows)

    def import_csv(self, path):
        count = 0
        with path.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                if not row.get('name') or not row.get('school') or row.get('league', '') not in ('', 'M', 'W'):
                    raise ValueError('CSV requires name, school and league M/W')
                row['division'] = int(row['division']) if row.get('division') else None
                player = self.upsert(row)
                handle = clean_handle(row.get('handle', ''))
                # An import is a candidate, not proof or a human-confirmed override.
                if handle and not player['handle']:
                    self.save_result(player['id'], {'handle': handle, 'tier': 'needs review', 'checked_at': 0,
                        'status': 'imported_unverified', 'candidates': []})
                count += 1
        return count
