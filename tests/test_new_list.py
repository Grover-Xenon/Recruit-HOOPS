"""A new version of the handle list replaces the old one completely: made-up rows only, never the database."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
import fill_database
import missing_list
import new_list
import sheet_match


def row(name, handle, school='Alpha', league='M', confidence='high', division='1'):
    return {'player_name': name, 'school': school, 'division': division, 'gender': league,
            'instagram_handle': handle, 'handle': handle, 'confidence': confidence}


OLD = [row('Al One', 'al_old'), row('Bo Two', 'bo'), row('Cy Three', ''), row('Di Four', 'di_dead', league='W')]
NEW = [row('Al One', 'al_new'), row('Bo Two', 'bo'), row('Cy Three', 'cy'), row('Di Four', '', league='W')]


class Compare(unittest.TestCase):
    def test_changed_added_removed(self):
        changes, gone, added = new_list.compare(OLD, NEW)
        self.assertEqual([(r['player_name'], a, b) for r, a, b in changes],
                         [('Al One', 'al_old', 'al_new'), ('Cy Three', '', 'cy'), ('Di Four', 'di_dead', '')])
        self.assertEqual((gone, added), ([], []))

    def test_retired_until_it_is_back(self):
        self.assertEqual(new_list.retire(['older'], OLD, NEW), ['al_old', 'di_dead', 'older'])
        self.assertEqual(new_list.retire(['al_old', 'older'], NEW, OLD), ['al_new', 'cy', 'older'])

    def test_stale(self):
        stale = sheet_match.off_list(NEW, ['al_old', 'di_dead'])
        self.assertTrue(stale('M', 'Al One', 'AL_old', 'finder'))  # retired, whoever found it
        self.assertTrue(stale('M', 'Al One', 'bo', 'Nash CSV 2026'))  # the list gives it to someone else now
        self.assertFalse(stale('M', 'Al One', 'bo', 'finder'))  # the bot's own find is not the list's to retire
        self.assertFalse(stale('M', 'One, Al', 'al_new', 'Nash CSV 2026'))


class Database(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.executescript('''CREATE TABLE players(id,league,name); CREATE TABLE player_ids(id,player_id);
            CREATE TABLE handles(player_id,handle,tier,source,human_confirmed); CREATE TABLE games(id,day);
            CREATE TABLE stat_lines(player_id,game_id); INSERT INTO games VALUES('g','2026-12-15');''')

    def add(self, pid, name, handle, source='Nash CSV', human=0, tier='likely', played=True):
        self.db.execute('INSERT INTO players VALUES(?,?,?)', (pid, 'M', name))
        self.db.execute('INSERT INTO player_ids VALUES(?,?)', ('M:' + pid, pid))
        self.db.execute('INSERT INTO handles VALUES(?,?,?,?,?)', (pid, handle, tier, source, human))
        if played:
            self.db.execute("INSERT INTO stat_lines VALUES(?,'g')", (pid,))

    def plan(self, handles, rows, retired=()):
        plans, counts, swap = fill_database.plan(self.db, {'handles': handles}, sheet_match.off_list(rows, retired))
        return {p: h for p, h, _ in plans}, swap

    def test_replace_clear_fill_and_leave_alone(self):
        self.add('1', 'Al One', 'al_old')
        self.add('2', 'Bo Two', 'bo')
        self.add('3', 'Cy Three', '')
        self.add('4', 'Di Four', 'di_dead')
        self.add('5', 'Ed Five', 'ed_own', source='finder')
        self.add('6', 'Flo Six', 'flo_weak', source='finder', tier='needs review')
        rows = NEW[:3] + [row('Flo Six', 'flo')]
        plans, swap = self.plan({'M:1': ['al_new', 's'], 'M:2': ['bo', 's'], 'M:3': ['cy', 's'], 'M:5': ['ed_own', 'l'],
                                 'M:6': ['flo', 's']}, rows, ['al_old', 'di_dead'])
        self.assertEqual(plans, {'1': 'al_new', '3': 'cy', '4': '', '6': 'flo'})
        self.assertEqual(swap, {'1': 'al_old', '4': 'di_dead', '6': 'flo_weak'})

    def test_a_person_s_choice_stays(self):
        self.add('1', 'Al One', 'al_old', human=1)
        self.assertEqual(self.plan({'M:1': ['al_new', 's']}, NEW, ['al_old']), ({}, {}))

    def test_twin_records_get_one_handle(self):
        self.add('1', 'Al One', 'al_old')
        self.add('1b', 'Al One', '', played=False)
        plans, _ = self.plan({'M:1': ['al_new', 's'], 'M:1b': ['al_new', 's']}, NEW, ['al_old'])
        self.assertEqual(plans, {'1': 'al_new'})


class Report(unittest.TestCase):
    def test_counts_and_wrong_names(self):
        rows = [row('Al One', 'al'), row('One, Al', 'al'), row('Bo Two', 'bo', confidence='medium'), row('Cy Three', ''), row('Di Four', 'di')]
        index = {'handles': {'M:1': ['al', 's'], 'M:9': ['bo', 's']}, 'names': {'M|alpha|botwo': ['bo', 's'], 'M|alpha|alone': ['al', 's']}}
        seen = [('M', 'Alpha', 'Al One', 'M:1', 'g'), ('M', 'Alpha', 'Bo Two', 'M:2', 'g'), ('M', 'Beta', 'Someone Else', 'M:9', 'g')]
        text, total, wrong = new_list.report(index, rows, [], seen)
        self.assertEqual({k: total[k] for k in ('matched', 'flagged', 'blank', 'duplicate', 'error')},
                         {'matched': 1, 'flagged': 0, 'blank': 1, 'duplicate': 1, 'error': 2})
        self.assertEqual(wrong, [('Someone Else', 'Beta', 'bo')])
        self.assertIn('Di Four, Alpha (D1 M)', text)


class Add(unittest.TestCase):
    def test_add_keeps_everyone_else(self):
        more = [dict(row('Cy Three', 'cy'), times_listed='4'), row('Ed Five', 'ed'), row('Fay Six', ''), row('Bo Two', '', school='Alpha')]
        got = new_list.add(OLD, more)
        self.assertEqual([(r['player_name'], r['instagram_handle']) for r in got],
                         [('Al One', 'al_old'), ('Bo Two', 'bo'), ('Cy Three', 'cy'), ('Di Four', 'di_dead'), ('Ed Five', 'ed')])
        self.assertTrue(all(list(r) == list(OLD[0]) for r in got))  # no extra columns reach the list
        self.assertEqual(OLD[2]['instagram_handle'], '')
        self.assertEqual(new_list.retire([], OLD, got), [])


class Missing(unittest.TestCase):
    def test_listed_players_without_a_handle(self):
        db = sqlite3.connect(':memory:')
        db.executescript("""CREATE TABLE players(id,name,school,league); CREATE TABLE games(id,day,division,final,issue);
            CREATE TABLE stat_lines(game_id,player_id,source_key,stats,active); CREATE TABLE player_ids(id,player_id);
            CREATE TABLE candidates(player_id,handle,status,score);""")
        names = ('Al One', 'Bo Two', 'Cy Three', 'Di Four', 'Ed Five', 'Fay Six', 'Gus Seven')
        for i, name in enumerate(names):
            db.execute('INSERT INTO players VALUES(?,?,?,?)', (i, name, 'Alpha', 'M'))
            db.execute('INSERT INTO player_ids VALUES(?,?)', (f'M:{i}', i))
        db.executemany('INSERT INTO games VALUES(?,?,?,?,?)', [('a', '2026-12-01', 3, 1, ''), ('b', '2026-12-02', 3, 1, ''), ('c', '2026-12-03', 1, 1, ''), ('d', '2026-12-04', 1, 0, ''),
                                                              ('e', '2026-12-05', 1, 1, 'Player points do not add up')])  # the report skips d and e
        for game, points in (('a', (30, 20, 10, 5, 4, 1, 0)), ('b', (30, 20, 10, 5, 4, 1, 0)), ('c', (30, 2, 10, 5, 4, 3, 0)), ('d', (0, 0, 0, 0, 0, 0, 50)), ('e', (0, 0, 0, 0, 0, 0, 50))):
            db.executemany('INSERT INTO stat_lines VALUES(?,?,?,?,1)', [
                (game, i, f'M:{i}', json.dumps(dict(id=str(i), name=names[i], team='Alpha', school='Alpha', team_id='1', league='M', game_id=game, opponent='Beta',
                                                     minutes=20, pts=p, blk=4 if (game, i) == ('b', 5) else 0))) for i, p in enumerate(points)])
        db.execute("INSERT INTO candidates VALUES(2,'maybe_cy','needs_evidence',1)")
        index = {'handles': {'M:0': ['al', 's'], 'M:1': ['bo_guess', 'r']}, 'names': {}}
        got = [(r['player_name'], r['times_listed'], r['last_listed'], r['division'], r['ppg'], r['possible_handle']) for r in missing_list.missing(db, index)]
        self.assertEqual(got, [('Cy Three', 3, '2026-12-03', 3, 10.0, 'maybe_cy'), ('Di Four', 3, '2026-12-03', 3, 5.0, ''), ('Ed Five', 3, '2026-12-03', 3, 4.0, ''),
                               ('Bo Two', 2, '2026-12-02', 3, 14.0, 'bo_guess'), ('Fay Six', 2, '2026-12-03', 3, 1.7, '')])


if __name__ == '__main__':
    unittest.main()
