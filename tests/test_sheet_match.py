"""Spreadsheet players get their handle exactly: made-up rows only, never the database."""
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
import match
import run_cloud
import sheet_match
from recruit_hoops.models import Game, Player
from recruit_hoops.timeutil import ET

REG = {'schools': {
    'mary': {'id': 'mary', 'name': 'Maryville University', 'aliases': ['Maryville (MO)']},
    'oh': {'id': 'oh', 'name': 'Ohio University', 'aliases': ['Ohio']},
    'osu': {'id': 'osu', 'name': 'Ohio State University', 'aliases': ['Ohio State']},
    'ad': {'id': 'ad', 'name': 'Adrian College', 'aliases': []},
    'aam': {'id': 'aam', 'name': 'Alabama A&M University', 'aliases': ['Alabama A&M']}}}


def row(name, school, handle, league='M'):
    return {'player_name': name, 'school': school, 'gender': league, 'handle': handle}


def seen(league, school, name, key, game='g1'):
    return (league, school, name, key, game)


def roster(school, *names):
    return [seen('M', school, n, f'M:{school}{n}', 'r' + school + n) for n in names]


def same(table):
    return lambda x, b: table.get((x, b), 0)  # 3 same school, 2 prefix, 1 abbreviation, 0 nothing, -1 different schools


def assign(rows, boards, table=None, aliases=None):
    return sheet_match.assign(rows, boards, same(table or {}), aliases or {})


class Names(unittest.TestCase):
    def test_name_key(self):
        for a, b in (("Hoban, Siena", "Siena Hoban"), ("D'Yani Bernstine", "Dyani Bernstine")):
            self.assertEqual(match.name_key(a), match.name_key(b))
        self.assertEqual(match.name_key('Reed, Jr., Max'), 'maxreed')
        self.assertEqual(match.name_key('Jr., Ronald Bridges'), 'ronaldbridges')
        self.assertEqual(match.name_key('Maurio Hanson, Jr.'), 'mauriohanson')
        self.assertEqual(match.name_key('José Álvarez III'), 'josealvarez')

    def test_suffix_dropped_only_with_two_other_words_or_after_a_comma(self):
        self.assertEqual(match.name_key('Smith, Jr., John'), match.name_key('John Smith'))
        self.assertEqual(match.name_key('John Smith Jr'), match.name_key('John Smith'))
        self.assertEqual(match.name_key('Anthony V. Jones'), 'anthonyjones')
        self.assertEqual(match.name_key('JR Smith'), 'jrsmith')
        self.assertEqual(match.name_key('IV Pettit'), 'ivpettit')

    def test_name_id(self):
        self.assertEqual(match.name_id('M', 'Maryville (MO)', 'Raynard Horry'), 'M|maryvillemo|raynardhorry')


class Find(unittest.TestCase):
    P = Player('9', 'Ray Horry', 'T', 'Maryville (MO)', '1', 'M', 'g', 'O', 10)
    NAMES = {'names': {'M|maryvillemo|rayhorry': ['rayh', 's']}}

    def test_find(self):
        index = {'handles': {'M:9': ['key', 'c']}, **self.NAMES}
        self.assertEqual(match.find(index, self.P), ('key', 'c'))
        self.assertEqual(match.find({'handles': {}, **self.NAMES}, self.P), ('rayh', 's'))
        self.assertEqual(match.find({'handles': {}, **self.NAMES}, Player('8', 'Ray Horry', 'T', 'Elsewhere', '1', 'M', 'g', 'O', 10)), ('', ''))
        self.assertEqual(match.find({'handles': {}}, self.P), ('', ''))

    def test_two_espn_numbers_with_one_handle_need_a_check(self):
        names = {'names': {'M|maryvillemo|rayhorry': ['rayh', 's']}, 'handles': {'M:5': ['RayH', 'c']}}
        self.assertEqual(match.find(names, self.P), ('rayh', 'r'))  # M:9 and M:5 are two people until checked
        self.assertEqual(match.find(dict(names, handles={'W:5': ['rayh', 'c']}), self.P), ('rayh', 's'))  # other league
        ncaa = Player('ncaa:7:ray horry', 'Ray Horry', 'T', 'Maryville (MO)', '1', 'M', 'g', 'O', 10)
        self.assertEqual(match.find(names, ncaa), ('rayh', 's'))  # NCAA keys as before

    def test_day_data_shows_sheet_handle_for_unknown_key(self):
        g = Game('ncaa-1', 'M', 'A at B', '', 'FINAL', 'final', True, True,
                 event={'division': 2, 'ncaa': {'away': {'names': {'short': 'A'}, 'score': 9}, 'home': {'names': {'short': 'B'}, 'score': 8}}})
        g.players = [Player('77', 'Ray Horry', 'A', 'Maryville (MO)', '1', 'M', g.id, 'B', 10, pts=20),
                     Player('78', 'No Body', 'A', 'Maryville (MO)', '1', 'M', g.id, 'B', 10, pts=10)]
        index = {'handles': {}, 'contacted': [], **Find.NAMES}
        data = run_cloud.day_data(date(2026, 12, 15), [g], [], index, datetime(2026, 12, 16, tzinfo=ET), 'pc')
        self.assertEqual([(r[0], r[11], r[12]) for r in data['games'][0]['p']], [('Ray Horry', 'rayh', 'sheet'), ('No Body', '', 'none')])


class SchoolRule(unittest.TestCase):
    rule = staticmethod(sheet_match.school_rule(REG))

    def test_each_way_of_matching(self):
        self.assertEqual(self.rule('Maryville University', 'Maryville (MO)'), 3)  # same registry school
        self.assertEqual(self.rule('Maryville University', 'maryville university'), 3)  # equal registry name
        self.assertEqual(self.rule('Malone University', 'Malone'), 2)  # prefix
        self.assertEqual(self.rule('Washington & Jefferson College', 'Wash. & Jeff.'), 1)  # abbreviation
        self.assertEqual(self.rule('Malone University', 'Walsh'), 0)  # no evidence

    def test_different_registry_schools_are_refused(self):
        self.assertEqual(self.rule('Ohio State University', 'Ohio'), -1)


class Assign(unittest.TestCase):
    def test_same_name_goes_only_to_the_right_school_and_league(self):
        boards = [seen('M', 'Maryville', 'Ray Horry', 'M:1'), seen('M', 'Other', 'Ray Horry', 'M:2', 'g2'),
                  seen('W', 'Maryville', 'Ray Horry', 'W:3', 'g3')]
        r = assign([row('Horry, Ray', 'Maryville University', 'rh')], boards, {('Maryville University', 'Maryville'): 3, ('Maryville University', 'Other'): -1})
        self.assertEqual(r.by_key, {'M:1': 'rh'})
        self.assertEqual(r.unplaced, [])

    def test_alias(self):
        r = assign([row('Al Bo', 'Central State University', 'ab')], [seen('M', 'Central St. (OH)', 'Al Bo', 'M:1')],
                   aliases={'Central State University': 'Central St. (OH)'})
        self.assertEqual(r.by_key, {'M:1': 'ab'})

    def test_two_players_on_one_board_place_each_other_but_one_does_not(self):
        boards = [seen('M', 'Weird', 'Al Bo', 'M:1'), seen('M', 'Weird', 'Cy Di', 'M:2'), seen('M', 'Weird', 'Ed Fo', 'M:3')]
        rows = [row('Al Bo', 'Long Name', 'ab'), row('Cy Di', 'Long Name', 'cd'), row('Ed Fo', 'Other Name', 'ef')]
        r = assign(rows, boards)
        self.assertEqual(r.by_key, {'M:1': 'ab', 'M:2': 'cd'})
        self.assertEqual([(u['player_name'], bool(u['why'])) for u in r.unplaced], [('Ed Fo', True)])

    def test_overlap_never_crosses_two_registry_schools(self):
        boards = [seen('M', 'Ohio', 'Al Bo', 'M:1'), seen('M', 'Ohio', 'Cy Di', 'M:2')]
        r = assign([row('Al Bo', 'Ohio State University', 'ab'), row('Cy Di', 'Ohio State University', 'cd')], boards,
                   {('Ohio State University', 'Ohio'): -1})
        self.assertEqual((r.by_key, len(r.unplaced)), ({}, 2))

    def test_overlap_only_when_no_board_passed(self):
        boards = [seen('M', 'Good', 'Al Bo', 'M:1'), seen('M', 'Weird', 'Al Bo', 'M:2', 'g2'), seen('M', 'Weird', 'Cy Di', 'M:3', 'g2')]
        rows = [row('Al Bo', 'Long Name', 'ab'), row('Cy Di', 'Long Name', 'cd')]
        r = assign(rows, boards, {('Long Name', 'Good'): 3})
        self.assertEqual(r.by_key, {'M:1': 'ab', 'M:3': 'cd'})  # Al Bo passed on Good, so Weird is not used for him

    def test_two_people_with_one_name_in_one_game_are_left_out(self):
        boards = [seen('M', 'T', 'Al Bo', 'M:1', 'g1'), seen('M', 'T', 'Al Bo', 'M:2', 'g1')]
        r = assign([row('Al Bo', 'T', 'ab')], boards, {('T', 'T'): 3})
        self.assertEqual(r.by_key, {})
        self.assertEqual(r.unplaced[0]['why'], 'two players with this name on one team')

    def test_one_person_under_two_keys_in_different_games_gets_both(self):
        boards = [seen('M', 'T', 'Al Bo', 'M:1', 'g1'), seen('M', 'T', 'Al Bo', 'M:2', 'g2')]
        r = assign([row('Al Bo', 'T', 'ab')], boards, {('T', 'T'): 3})
        self.assertEqual(r.by_key, {'M:1': 'ab', 'M:2': 'ab'})

    def test_two_handles_for_one_key_use_neither(self):
        boards = [seen('M', 'T', 'Al Bo', 'M:1')]
        r = assign([row('Al Bo', 'T', 'one'), row('Bo, Al', 'T', 'two')], boards, {('T', 'T'): 3})
        self.assertEqual((r.by_key, r.by_name, len(r.unplaced)), ({}, {}, 2))

    def test_two_handles_for_one_name_id_use_neither(self):
        # R is the same team as both P and S, so both rows would claim R's spelling of Al Bo
        boards = [seen('M', 'P', 'Al Bo', 'M:1')] + roster('P', 'Cy Di', 'Ed Fo', 'Gi Hu') + roster('R', 'Cy Di', 'Ed Fo', 'Gi Hu', 'Jo Ka', 'Li Mo', 'Ny Op') \
            + roster('S', 'Jo Ka', 'Li Mo', 'Ny Op') + [seen('M', 'S', 'Al Bo', 'M:2', 'g2')]
        table = {('A', 'P'): 3, ('B', 'S'): 3}
        r = assign([row('Al Bo', 'A', 'one'), row('Al Bo', 'B', 'two')], boards, table)
        self.assertEqual((r.by_key, r.by_name, len(r.unplaced)), ({}, {}, 2))

    def test_names_cover_every_board_spelling_of_the_school(self):
        boards = [seen('M', 'Maryville (MO)', 'Ray Horry', 'M:1')] + roster('Maryville (MO)', 'Cy Di', 'Ed Fo', 'Gi Hu') + roster('Maryville', 'Cy Di', 'Ed Fo', 'Gi Hu') \
            + [seen('W', 'Maryville', 'Ray Horry', 'W:3', 'g3'), seen('M', 'Elsewhere', 'Ray Horry', 'M:4', 'g4')]
        r = assign([row('Ray Horry', 'Maryville University', 'rh')], boards, {('Maryville University', 'Maryville (MO)'): 3, ('Maryville University', 'Elsewhere'): 1})
        self.assertEqual(r.by_name, {'M|maryvillemo|rayhorry': 'rh', 'M|maryville|rayhorry': 'rh'})
        self.assertEqual(r.by_key, {'M:1': 'rh'})

    def test_unmatched_row_is_listed_with_a_reason(self):
        r = assign([row('Nobody Here', 'T', 'nh'), row('Al Bo', 'T', 'ab')], [seen('M', 'Z', 'Al Bo', 'M:1')])
        self.assertEqual([u['player_name'] for u in r.unplaced], ['Nobody Here', 'Al Bo'])
        self.assertTrue(all(u['why'] for u in r.unplaced))


class Ranking(unittest.TestCase):
    rule = staticmethod(sheet_match.school_rule(REG))

    def lookalike(self, sheet_school, good, bad):
        boards = [seen('M', good, 'Al Bo', 'M:1'), seen('M', bad, 'Al Bo', 'M:2', 'g2')]
        rows = [row('Al Bo', sheet_school, 'ab')]
        r = sheet_match.assign(rows, boards, self.rule, {})
        self.assertEqual(r.by_key, {'M:1': 'ab'})
        self.assertNotIn(match.name_id('M', bad, 'Al Bo'), r.by_name)

    def test_lookalike_abbreviation_does_not_get_the_handle(self):
        self.lookalike('Adrian College', 'Adrian', 'Coe')
        self.lookalike('Alabama A&M University', 'Alabama A&M', 'Alma')

    def test_two_spellings_of_one_team_both_get_the_key_and_name(self):
        team = [seen('M', s, n, f'M:{s}{n}', 'g' + n) for s in ('T (A)', 'T') for n in ('Cy Di', 'Ed Fo', 'Gi Hu')]
        boards = team + [seen('M', 'T (A)', 'Al Bo', 'M:1', 'g1'), seen('M', 'T', 'Al Bo', 'M:2', 'g2')]
        r = assign([row('Al Bo', 'X', 'ab')], boards, {('X', 'T (A)'): 3, ('X', 'T'): 1})
        self.assertEqual(r.by_key, {'M:1': 'ab', 'M:2': 'ab'})
        self.assertEqual({k for k in r.by_name if k.endswith('|albo')}, {'M|ta|albo', 'M|t|albo'})

    def test_two_unlinked_schools_that_tie_leave_the_row_out(self):
        boards = [seen('M', 'P', 'Al Bo', 'M:1'), seen('M', 'Q', 'Al Bo', 'M:2', 'g2')]
        r = assign([row('Al Bo', 'X', 'ab')], boards, {('X', 'P'): 3, ('X', 'Q'): 3})
        self.assertEqual((r.by_key, r.unplaced[0]['why']), ({}, 'two schools fit this player'))

    def test_second_record_ranks_the_same_way(self):
        boards = [seen('M', 'Adrian', 'Al Bo', 'M:1'), seen('M', 'Coe', 'Al Bo', 'M:2', 'g2')]
        people = [('M', 'Adrian College', 'Al Bo', 'ab', 'c')]
        self.assertEqual(sheet_match.second_records(people, boards, self.rule), {'M:1': ['ab', 'c']})


class SecondRecordTeammates(unittest.TestCase):
    PEOPLE = [('M', 'Kean', 'Jordan Jones', 'x', 'l')]

    def test_two_keys_in_one_game_are_two_people(self):
        boards = [seen('M', 'Kean', 'Jordan Jones', 'M:A', 'g1'), seen('M', 'Kean', 'Jordan Jones', 'M:B', 'g1')]
        self.assertEqual(sheet_match.second_records(self.PEOPLE, boards, same({('Kean', 'Kean'): 3})), {})

    def test_the_same_pair_never_sharing_a_game_still_copies(self):
        boards = [seen('M', 'Kean', 'Jordan Jones', 'M:A', 'g1'), seen('M', 'Kean', 'Jordan Jones', 'M:B', 'g2')]
        self.assertEqual(sheet_match.second_records(self.PEOPLE, boards, same({('Kean', 'Kean'): 3})), {'M:A': ['x', 'l'], 'M:B': ['x', 'l']})


class BadHandle(unittest.TestCase):
    def test_invalid_handle_is_listed_and_blank_is_ignored(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sheet.csv'
            path.write_text('player_name,school,division,gender,instagram_handle\nAl Bo,T,1,M,not a handle!\nCy Di,T,1,M,\nEd Fo,T,1,M,@ef\n', encoding='utf-8')
            rows = sheet_match.load_rows(path)
        r = assign(rows, [seen('M', 'T', 'Ed Fo', 'M:1')], {('T', 'T'): 3})
        self.assertEqual(r.by_key, {'M:1': 'ef'})
        self.assertEqual([(u['player_name'], u['why']) for u in r.unplaced], [('Al Bo', 'handle is not a valid Instagram name')])


class Merge(unittest.TestCase):
    def test_authority(self):
        db = {'M:1': ['old', 'l'], 'M:2': ['human', 'c'], 'M:3': ['rev', 'l'], 'M:4': ['old', 'l'], 'M:7': ['same', 'c'], 'M:8': ['same', 'r']}
        out, bad = sheet_match.merge(db, {'M:2'}, {'M:3': ['rev', 'x']},
                                     {'M:1': 'new', 'M:2': 'sheet', 'M:3': 'sheet', 'M:5': 'fresh', 'M:7': 'same', 'M:8': 'same'}, {'M:4': ['x', 'c'], 'M:6': ['sec', 'c']})
        self.assertEqual(out, {'M:1': ['new', 's'], 'M:2': ['human', 'c'], 'M:3': ['sheet', 's'], 'M:4': ['old', 'l'],
                               'M:5': ['fresh', 's'], 'M:6': ['sec', 'c'], 'M:7': ['same', 'c'], 'M:8': ['same', 's']})
        self.assertEqual(sorted(bad), [('M:1', 'new', 'old'), ('M:2', 'sheet', 'human'), ('M:3', 'sheet', 'rev')])

    def test_review_file_applies_last_on_the_merged_result(self):
        merge = sheet_match.merge
        self.assertEqual(merge({}, set(), {'M:1': ['h', 'x']}, {'M:1': 'h'}, {})[0], {'M:1': ['h', 'x']})  # blocks a sheet-only key
        self.assertEqual(merge({}, set(), {'M:1': ['new', 'c']}, {'M:1': 'old'}, {})[0], {'M:1': ['new', 'c']})  # c always sets
        self.assertEqual(merge({}, set(), {'M:1': ['old', 'x']}, {'M:1': 'newer'}, {})[0], {'M:1': ['newer', 's']})  # old block, new handle

    def test_database_x_is_not_turned_back_on(self):
        out, bad = sheet_match.merge({'M:1': ['same', 'x']}, set(), {}, {'M:1': 'same'}, {})
        self.assertEqual((out, bad), ({'M:1': ['same', 'x']}, []))


class SecondRecords(unittest.TestCase):
    def test_second_record_gets_the_same_code_without_the_overlap_rule(self):
        boards = [seen('M', 'Maryville', 'Ray Horry', 'M:1'), seen('M', 'Maryville', 'Ray Horry', 'M:2', 'g4'), seen('M', 'Other', 'Ray Horry', 'M:3', 'g2')]
        table = {('Maryville University', 'Maryville'): 3, ('Maryville University', 'Other'): -1}
        people = [('M', 'Maryville University', 'Horry, Ray', 'rh', 'c')]
        self.assertEqual(sheet_match.second_records(people, boards, same(table)), {'M:1': ['rh', 'c'], 'M:2': ['rh', 'c']})

    def test_two_different_handles_skip_the_key(self):
        boards = [seen('M', 'Maryville', 'Ray Horry', 'M:1')]
        people = [('M', 'Maryville University', 'Ray Horry', 'a', 'c'), ('M', 'Maryville University', 'Ray Horry', 'b', 'l')]
        self.assertEqual(sheet_match.second_records(people, boards, same({('Maryville University', 'Maryville'): 3})), {})


if __name__ == '__main__':
    unittest.main()
