"""Regression tests for the 2026-12-17 code review: every fix has one here."""
import csv
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import coverage
import fill_database
import match
import missing_list
import new_list
import run_cloud
import sheet_match
from import_nash_csv import abbreviates
from recruit_hoops import college
from recruit_hoops.espn import minutes_played, number
from recruit_hoops.handles import clean_handle, name_matches, roster_key
from recruit_hoops.models import Game, Player
from recruit_hoops.timeutil import ET


def player(key='M:9', name='Ray Horry', school='Maryville (MO)', league='M', **stats):
    return Player(key.split(':', 1)[1] if ':' in key else key, name, 'T', school, '1',
                  league, 'g', 'O', stats.pop('minutes', 10), **stats)


class NameKey(unittest.TestCase):
    def test_suffix_like_first_name_with_a_suffix(self):
        # The known left-alone bug: 'IV Pettit Jr.' never matched 'IV Pettit'.
        self.assertEqual(match.name_key('IV Pettit Jr.'), match.name_key('IV Pettit'))
        self.assertEqual(match.name_key('Pettit, IV Jr.'), match.name_key('IV Pettit'))
        self.assertEqual(match.name_key('JR Smith Jr.'), match.name_key('JR Smith'))

    def test_initials_that_look_like_suffixes(self):
        self.assertEqual(match.name_key('V. J. Edgecombe'), match.name_key('VJ Edgecombe'))
        self.assertEqual(match.name_key('J.R. Smith'), match.name_key('JR Smith'))
        self.assertEqual(match.name_key('B.J. Davis'), match.name_key('BJ Davis'))

    def test_two_word_suffix_name_stays_distinct(self):
        self.assertNotEqual(match.name_key('James Jr.'), match.name_key('James'))

    def test_mojibake_and_undecomposed_letters(self):
        # Real rows: 'Nayeli Nidez AcuÃ±a' in the sheet, 'LÃ©a-line Romain' in a list.
        self.assertEqual(match.name_key('Nayeli Nidez AcuÃ±a'), match.name_key('Nayeli Nidez Acuña'))
        self.assertEqual(match.name_key('LÃ©a-line Romain'), match.name_key('Léa-line Romain'))
        self.assertEqual(match.name_key('Søren Larsen'), match.name_key('Soren Larsen'))
        self.assertEqual(match.name_key('Łukasz Nowak'), match.name_key('Lukasz Nowak'))

    def test_suffix_token(self):
        self.assertEqual(match.suffix_token('John Smith Jr.'), 'jr')
        self.assertEqual(match.suffix_token('Smith, Jr., John'), 'jr')
        self.assertEqual(match.suffix_token('IV Pettit'), '')
        self.assertEqual(match.suffix_token('John Smith'), '')

    def test_roster_key_agrees_with_name_key(self):
        for name in ('Hoban, Siena', 'IV Pettit', 'IV Pettit Jr.', 'JR Bartelus', 'James Jr.'):
            self.assertEqual(roster_key(name).replace(' ', ''), match.name_key(name), name)

    def test_name_matches_suffix_first_names(self):
        self.assertTrue(name_matches('IV Pettit', 'IV Pettit scored 20'))
        self.assertTrue(name_matches('John Smith Jr.', 'John Smith scored 20'))

    def test_clean_handle_odd_input(self):
        self.assertEqual(clean_handle(None), '')
        self.assertEqual(clean_handle('instagram.com/RayHorry/'), 'rayhorry')
        self.assertEqual(clean_handle('www.instagram.com/rayhorry'), 'rayhorry')
        self.assertEqual(clean_handle('@RayHorry'), 'rayhorry')

    def test_gender_and_division_spellings(self):
        self.assertEqual([match.normalize_gender(v) for v in ('Women', 'Female', 'F', 'Men', 'x')],
                         ['W', 'W', 'W', 'M', ''])
        self.assertEqual([match.normalize_division(v) for v in ('D1', 'Division 2', 3.0, '4')],
                         ['1', '2', '3', ''])


class Find(unittest.TestCase):
    def test_malformed_index_entries_are_ignored_not_guessed(self):
        index = {'handles': {'M:9': 'rayhorry'}, 'names': {'M|maryvillemo|rayhorry': ['rayh']}}
        self.assertEqual(match.find(index, player()), ('rayhorry', 'l'))  # compact bare handle
        index = {'handles': {'M:9': []}, 'names': {'M|maryvillemo|rayhorry': 'rayh'}}
        self.assertEqual(match.find(index, player()), ('rayh', 's'))
        index = {'handles': {'M:9': [None, 'c']}, 'names': {}}
        self.assertEqual(match.find(index, player()), ('', ''))

    def test_key_without_a_colon_does_not_crash(self):
        index = {'names': {'M|maryvillemo|rayhorry': ['rayh', 's']}}
        odd = SimpleNamespace(key='nocolon', league='M', school='Maryville (MO)', name='Ray Horry')
        self.assertEqual(match.find(index, odd), ('rayh', 's'))

    def test_new_school_spelling_surfaces_as_check_first(self):
        index = {'names': {'M|maryvillemo|rayhorry': ['rayh', 's']}}
        # 'Maryville' alone is a spelling the index has never seen.
        self.assertEqual(match.find(index, player(school='Maryville')), ('rayh', 'r'))
        # No shared word with the known spelling: no guess at all.
        self.assertEqual(match.find(index, player(school='Elsewhere')), ('', ''))

    def test_name_fallback_never_picks_between_two_people(self):
        index = {'names': {'M|northcentralmn|johnsmith': ['one', 's'],
                           'M|northcentralil|johnsmith': ['two', 's']}}
        self.assertEqual(match.find(index, player(name='John Smith', school='North Central')), ('', ''))

    def test_prepare_and_compact_round_trip(self):
        legacy = {'handles': {'M:1': ['a', 'l'], 'M:2': ['b', 'r']},
                  'names': {'M|x|albo': ['ab', 's']}, 'contacted': ['M:1', 'A'], 'ask': ['B']}
        prepared = match.prepare(legacy)
        self.assertIs(match.prepare(prepared), prepared)
        again = match.prepare(json.loads(json.dumps(match.compact(legacy))))
        self.assertEqual((prepared.handles, prepared.names, prepared.contacted, prepared.ask),
                         (again.handles, again.names, again.contacted, again.ask))
        self.assertEqual(match.compact(legacy)['handles'], {'M:1': 'a', 'M:2': ['b', 'r']})


class SheetMatch(unittest.TestCase):
    def test_load_rows_normalizes_filled_in_spellings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sheet.csv'
            path.write_text('player_name,school,division,gender,instagram_handle,confidence,status\n'
                            'Al Bo,Tech,D1,Women,@ab,High,whatever\n'
                            'Cy Di,Tech,2,M,cd\n', encoding='utf-8')
            rows = sheet_match.load_rows(path)
        self.assertEqual([(r['gender'], r['division'], r['confidence']) for r in rows],
                         [('W', '1', 'high'), ('M', '2', '')])

    def test_alias_places_a_single_row_school(self):
        # One Caltech row used to need a teammate on the board to place at all.
        rows = [{'player_name': 'Al Bo', 'school': 'California Institute of Technology',
                 'gender': 'M', 'handle': 'ab'}]
        seen = [('M', 'Caltech', 'Al Bo', 'M:1', 'g1')]
        aliases = json.loads((Path(sheet_match.__file__).parent / 'school_aliases.json')
                             .read_text(encoding='utf-8'))
        result = sheet_match.assign(rows, seen, lambda x, b: 0, aliases)
        self.assertEqual(result.by_key, {'M:1': 'ab'})
        self.assertEqual(result.unplaced, [])

    def test_alias_list_targets_and_second_records(self):
        rows = [{'player_name': 'Al Bo', 'school': 'California State University, Chico',
                 'gender': 'M', 'handle': 'ab'}]
        seen = [('M', 'Chico State', 'Al Bo', 'M:1', 'g1')]
        aliases = {'California State University, Chico': ['Chico St.', 'Chico State']}
        self.assertEqual(sheet_match.assign(rows, seen, lambda x, b: 0, aliases).by_key, {'M:1': 'ab'})
        people = [('M', 'California Institute of Technology', 'Al Bo', 'ab', 'c')]
        seen = [('M', 'Caltech', 'Al Bo', 'M:1', 'g1')]
        self.assertEqual(sheet_match.second_records(
            people, seen, lambda x, b: 0, {'California Institute of Technology': 'Caltech'}),
            {'M:1': ['ab', 'c']})

    def test_abbreviates_trailing_state(self):
        self.assertTrue(abbreviates('Chico St.', 'California State University, Chico'))
        self.assertTrue(abbreviates('Fresno St.', 'California State University, Fresno'))
        self.assertFalse(abbreviates('Chico St.', 'Chico College'))


class MissingList(unittest.TestCase):
    def db_with(self, games):
        """games: [(day, [(key, name, pts), ...]), ...] on one team, Alpha."""
        db = sqlite3.connect(':memory:')
        db.executescript("""CREATE TABLE players(id,name,school,league);
            CREATE TABLE games(id,day,division,final,issue);
            CREATE TABLE stat_lines(game_id,player_id,source_key,stats,active);
            CREATE TABLE player_ids(id,player_id);
            CREATE TABLE candidates(player_id,handle,status,score);""")
        ids = {}
        for gi, (day, lines) in enumerate(games):
            db.execute('INSERT INTO games VALUES(?,?,?,?,?)', (f'g{gi}', day, 3, 1, ''))
            for key, name, pts in lines:
                if key not in ids:
                    ids[key] = len(ids)
                    db.execute('INSERT INTO players VALUES(?,?,?,?)', (ids[key], name, 'Alpha', 'M'))
                    db.execute('INSERT INTO player_ids VALUES(?,?)', (key, ids[key]))
                stats = dict(id=key.split(':')[1], name=name, team='Alpha', school='Alpha',
                             team_id='1', league='M', game_id=f'g{gi}', opponent='Beta',
                             minutes=20, pts=pts)
                db.execute('INSERT INTO stat_lines VALUES(?,?,?,?,1)',
                           (f'g{gi}', ids[key], key, json.dumps(stats)))
        return db

    def test_jr_teammates_count_as_two_people(self):
        # The known left-alone bug: both used to merge into one missing row,
        # and one stat line overwrote the other before picks ran.
        db = self.db_with([('2026-12-01', [('M:1', 'John Smith', 30), ('M:2', 'John Smith Jr.', 28),
                                           ('M:3', 'Al One', 10), ('M:4', 'Bo Two', 9),
                                           ('M:5', 'Cy Three', 8), ('M:6', 'Di Four', 7)])])
        rows = missing_list.missing(db, {'handles': {}, 'names': {}})
        self.assertEqual(sorted(r['player_name'] for r in rows),
                         ['Al One', 'Bo Two', 'Cy Three', 'John Smith', 'John Smith Jr.'])  # Di Four is 6th scorer

    def test_name_handle_does_not_hide_either_teammate(self):
        db = self.db_with([('2026-12-01', [('M:1', 'John Smith', 30), ('M:2', 'John Smith Jr.', 28)])])
        index = {'handles': {}, 'names': {'M|alpha|johnsmith': ['jsmith', 's']}}
        rows = missing_list.missing(db, index)
        self.assertEqual(sorted(r['player_name'] for r in rows), ['John Smith', 'John Smith Jr.'])
        # A handle on the father's own key settles only the father.
        index['handles'] = {'M:1': ['jsmith', 'c']}
        rows = missing_list.missing(db, index)
        self.assertEqual([r['player_name'] for r in rows], ['John Smith Jr.'])

    def test_same_person_two_numbers_still_one_row(self):
        db = self.db_with([('2026-12-01', [('M:1', 'John Smith', 30)]),
                           ('2026-12-02', [('M:2', 'John Smith Jr.', 28)])])
        rows = missing_list.missing(db, {'handles': {}, 'names': {}})
        self.assertEqual([(r['times_listed'], r['ppg']) for r in rows], [(2, 29.0)])


class PageTwins(unittest.TestCase):
    def test_name_matched_handle_for_twins_needs_a_check(self):
        game = Game('ncaa-1', 'M', 'A at B', '', 'FINAL', 'final', True, True,
                    event={'division': 2, 'ncaa': {'away': {'names': {'short': 'A'}, 'score': 58},
                                                  'home': {'names': {'short': 'B'}, 'score': 50}}})
        game.players = [player('M:1', 'John Smith', 'Alpha', pts=30),
                        player('M:2', 'John Smith Jr.', 'Alpha', pts=28)]
        index = {'handles': {}, 'names': {'M|alpha|johnsmith': ['jsmith', 's']}, 'contacted': []}
        data = run_cloud.day_data(date(2026, 12, 16), [game], [], index,
                                  datetime(2026, 12, 17, tzinfo=ET), 'test')
        self.assertEqual([(r[0], r[11], r[12]) for r in data['games'][0]['p']],
                         [('John Smith', 'jsmith', 'check'), ('John Smith Jr.', 'jsmith', 'check')])
        # A by-key handle is exact and stays ready.
        index['handles'] = {'M:1': ['jsmith', 'c']}
        data = run_cloud.day_data(date(2026, 12, 16), [game], [], index,
                                  datetime(2026, 12, 17, tzinfo=ET), 'test')
        self.assertEqual([r[12] for r in data['games'][0]['p']], ['ready', 'check'])


class Stats(unittest.TestCase):
    def test_number_and_minutes_odd_forms(self):
        self.assertEqual([number(v) for v in ('10.0', '1,000', 7.0, '7')], [10, 1000, 7, 7])
        self.assertEqual(minutes_played('12:30'), 12.5)
        with self.assertRaises(ValueError):
            minutes_played('12:60')

    def test_stat_line_never_shows_sixty_seconds(self):
        self.assertIn('11:00 MIN', player(minutes=10.999).stat_line)

    def test_picks_tie_with_mixed_id_types(self):
        from picks import picks
        lines = [player('M:2', 'Al Bo', pts=10), player('M:x', 'Al Bo', pts=10)]
        lines[1].id = 3  # a feed that hands back an int id must not crash the sort
        self.assertEqual(len(picks(lines)), 2)


class ListsAndIndex(unittest.TestCase):
    def test_add_refuses_two_handles_for_one_player(self):
        old = [{'player_name': 'Al Bo', 'school': 'Tech', 'division': '1', 'gender': 'M',
                'instagram_handle': '', 'confidence': ''}]
        more = [dict(old[0], instagram_handle='one'), dict(old[0], instagram_handle='two')]
        with self.assertRaises(SystemExit):
            new_list.add(old, more)

    def test_who_normalizes_spellings(self):
        row = {'player_name': 'Al Bo', 'school': ' Tech ', 'division': 'D1', 'gender': 'Women'}
        self.assertEqual(new_list.who(row), ('albo', 'Tech', '1', 'W'))

    def test_fill_database_reads_compact_index(self):
        db = sqlite3.connect(':memory:')
        db.executescript("""CREATE TABLE players(id,league,name); CREATE TABLE player_ids(id,player_id);
            CREATE TABLE handles(player_id,handle,tier,source,human_confirmed);
            CREATE TABLE games(id,day); CREATE TABLE stat_lines(player_id,game_id);
            INSERT INTO players VALUES('1','M','Al One');
            INSERT INTO player_ids VALUES('M:1','1');
            INSERT INTO handles VALUES('1','','needs review','',0);
            INSERT INTO games VALUES('g','2026-12-15');
            INSERT INTO stat_lines VALUES('1','g');""")
        plans, _counts, _swap = fill_database.plan(db, {'handles': {'M:1': 'al_one'}})
        self.assertEqual(plans, [('1', 'al_one', fill_database.COPY)])

    def test_lower_divisions_keeps_same_contest_id_in_both_leagues(self):
        def board(_http, _day, league, division):
            if division == 1:
                return {'games': []}
            return {'games': [{'game': {'gameID': '123', 'gameState': 'final',
                                        'away': {'score': '1', 'names': {'short': 'A'}},
                                        'home': {'score': '2', 'names': {'short': 'B'}}}}]}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(college, 'official_board', side_effect=board), \
                mock.patch.object(college, 'load_box', lambda game, directory: None):
            games, issues = college.lower_divisions(date(2026, 12, 16), Path(tmp), http=None)
        self.assertEqual(sorted(g.league for g in games), ['M', 'W'])  # one per league; D2/D3 boards dedupe
        self.assertEqual(issues, [])


class Coverage(unittest.TestCase):
    def test_export_queue_dedupes_and_sorts(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / 'in.csv', Path(tmp) / 'out.csv'
            with open(source, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=['player_name', 'school', 'division',
                                                        'gender', 'ppg', 'times_listed'])
                writer.writeheader()
                writer.writerows([
                    {'player_name': 'Al Bo', 'school': 'Tech', 'division': '1', 'gender': 'M',
                     'ppg': '10', 'times_listed': '2'},
                    {'player_name': 'Bo, Al', 'school': 'Tech', 'division': 'D1', 'gender': 'Men',
                     'ppg': '10', 'times_listed': '5'},
                    {'player_name': 'Cy Di', 'school': 'Tech', 'division': '1', 'gender': 'W',
                     'ppg': '20', 'times_listed': '1'},
                ])
            self.assertEqual(coverage.export_queue(source, out), 2)
            with open(out, encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([(r['player_name'], r['times_listed']) for r in rows],
                             [('Bo, Al', '5'), ('Cy Di', '1')])
            with self.assertRaises(SystemExit):
                coverage.export_queue(source, source)


if __name__ == '__main__':
    unittest.main()
