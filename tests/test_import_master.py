"""Master CSV import: high lands ready, medium check-first, nothing dropped, idempotent."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
import coverage
import import_master
import match
import sheet_match

FIELDS = ['player_name', 'school', 'division', 'gender', 'minutes_or_games',
          'instagram_handle', 'instagram_url', 'confidence', 'match_evidence',
          'status', 'source_batch', 'source']


def master_row(name, school, handle, confidence, gender='M', division='1', status='found'):
    return {'player_name': name, 'school': school, 'division': division, 'gender': gender,
            'minutes_or_games': '100min/10gp', 'instagram_handle': handle,
            'instagram_url': f'https://www.instagram.com/{handle}/' if handle else '',
            'confidence': confidence, 'match_evidence': 'evidence', 'status': status,
            'source_batch': 'test', 'source': 'test'}


def write_csv(path, rows, fields=FIELDS):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        out = csv.DictWriter(f, fields)
        out.writeheader()
        out.writerows(rows)


class LoadMaster(unittest.TestCase):
    def test_filter_on_confidence_never_status(self):
        rows = [master_row('Al One', 'Alpha University', 'al_one', 'high', status='needs_handle'),
                master_row('Bo Two', 'Alpha University', 'bo_two', '', status='found'),
                master_row('Cy Three', 'Alpha University', 'cy_three', 'Medium', status='whatever'),
                master_row('Di Four', 'Alpha University', 'di_four.', 'high'),
                master_row('Ed Five', 'Alpha University', '', '')]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'master.csv'
            write_csv(path, rows)
            found, stats = import_master.load_master(path)
        self.assertEqual([(r['player_name'], r['code']) for r in found],
                         [('Al One', 'l'), ('Cy Three', 'r'), ('Di Four', 'l')])
        self.assertEqual(found[2]['handle'], '')  # invalid handle kept for the report, never guessed
        self.assertEqual((stats['total'], stats['invalid_handle']), (5, 1))
        # A blank '-correction' row naming the blanked handle is a correction;
        # ordinary blank rows are not.
        corr = master_row('Bo Two', 'Alpha University', '', '', status='needs_handle')
        corr['source_batch'] = 'recheck-x-correction'
        corr['match_evidence'] = '[recheck-x correction] @bo_two blanked: belongs to another Bo Two'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'master.csv'
            write_csv(path, rows + [corr])
            corrections = import_master.load_corrections(path)
        self.assertEqual([(r['player_name'], r['handle'], r['code']) for r in corrections],
                         [('Bo Two', 'bo_two', 'x')])

    def test_sheet_match_load_rows_accepts_master_format(self):
        rows = [master_row('Al One', 'Alpha University', 'al_one', 'high'),
                master_row('Bo Two', 'Alpha University', 'bo_two', '', status='found'),
                master_row('Cy Three', 'Alpha University', 'cy_three', 'medium')]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'master.csv'
            write_csv(path, rows)
            loaded = sheet_match.load_rows(path)
        self.assertEqual([r['handle'] for r in loaded], ['al_one', 'cy_three'])


class SpellingEntries(unittest.TestCase):
    def row(self, name, school, handle, code):
        return {'player_name': name, 'school': school, 'gender': 'M', 'handle': handle, 'code': code,
                'confidence': 'high' if code == 'l' else 'medium'}

    def test_ambiguous_name_id_lands_neither_and_weakest_code_wins(self):
        rows = [self.row('Al One', 'Alpha', 'al_one', 'l'),
                self.row('Al One', 'Alpha', 'al_other', 'l'),
                self.row('Bo Two', 'Beta', 'bo_two', 'l'),
                self.row('Bo Two', 'Beta', 'bo_two', 'r')]
        entries, ambiguous = import_master.spelling_entries(rows)
        self.assertEqual(entries, {'M|beta|botwo': ('bo_two', 'r')})
        self.assertEqual([a['name_id'] for a in ambiguous], ['M|alpha|alone'])


class AssignCodes(unittest.TestCase):
    def test_high_and_medium_rows_reaching_one_player_land_as_check(self):
        rows = [{'player_name': 'Al One', 'school': 'Alpha University', 'gender': 'M',
                 'handle': 'al_one', 'code': 'l'},
                {'player_name': 'Al One', 'school': 'Alpha University', 'gender': 'M',
                 'handle': 'al_one', 'code': 'r'}]
        seen = [('M', 'Alpha', 'Al One', 'M:1', 'g1')]
        result = sheet_match.assign(rows, seen, lambda x, b: 3, {})
        self.assertEqual(result.by_key, {'M:1': 'al_one'})  # old shape unchanged
        self.assertEqual(result.by_key_entries, {'M:1': ('al_one', 'r')})
        self.assertEqual(result.by_name_entries, {'M|alpha|alone': ('al_one', 'r')})


class Merge(unittest.TestCase):
    def test_policy(self):
        existing = {'handles': {'M:1': ['bot_likely', 'l'],   # diff handle, master high: kept
                                'M:2': ['wrong_one', 'x'],    # diff handle, master high: replaced
                                'M:3': ['review_one', 'r'],   # diff handle, master high: replaced
                                'M:4': ['same_med', 's'],     # same handle, medium: downgraded to check
                                'M:5': ['same_bot', 'l'],     # same handle, medium: bot likely kept
                                'M:6': ['confirmed', 'c'],    # same handle, high: confirmed kept
                                'M:8': ['med_only', 's'],     # not reached, medium handle: swept to check
                                'M:9': ['high_only', 'r'],    # not reached, high handle: swept to ready
                                'M:10': ['high_only', 'r']},  # correction: wrong for this player, blanked
                    'names': {'M|alpha|alone': ['sheet_wrong', 's'],
                              'M|beta|botwo': ['bo_two', 's'],
                              'M|gamma|cythree': ['high_only', 's'],
                              'M|delta|delfour': ['high_only', 'r']},
                    'ask': ['old_high', 'still_ask']}
        key_entries = {'M:1': ('master_one', 'l'), 'M:2': ('master_two', 'l'),
                       'M:3': ('master_three', 'l'), 'M:4': ('same_med', 'r'),
                       'M:5': ('same_bot', 'r'), 'M:6': ('confirmed', 'l'),
                       'M:7': ('new_med', 'r')}
        name_entries = {'M|alpha|alone': ('al_one', 'l'), 'M|beta|botwo': ('bo_two', 'r')}
        rows = [{'handle': 'old_high', 'confidence': 'high'},
                {'handle': 'new_med', 'confidence': 'medium'},
                {'handle': 'med_only', 'confidence': 'medium'},
                {'handle': 'high_only', 'confidence': 'high'}]
        corrections = ({'M:10': ('high_only', 'x')}, {'M|delta|delfour': ('high_only', 'x')})
        out, report = import_master.merge(existing, key_entries, name_entries, rows,
                                          corrections=corrections)
        index = match.prepare(out)
        self.assertEqual(index.handles, {'M:1': ('bot_likely', 'l'), 'M:2': ('master_two', 'l'),
                                         'M:3': ('master_three', 'l'), 'M:4': ('same_med', 'r'),
                                         'M:5': ('same_bot', 'l'), 'M:6': ('confirmed', 'c'),
                                         'M:7': ('new_med', 'r'), 'M:8': ('med_only', 'r'),
                                         'M:9': ('high_only', 'l'),
                                         'M:10': ('high_only', 'x')})  # never swept to ready
        self.assertEqual(index.names, {'M|alpha|alone': ('al_one', 'l'),
                                       'M|beta|botwo': ('bo_two', 'r'),
                                       'M|gamma|cythree': ('high_only', 'l'),
                                       'M|delta|delfour': ('high_only', 'x')})
        self.assertEqual(sorted(c['key'] for c in report['corrections']),
                         ['M:10', 'M|delta|delfour'])
        self.assertEqual(index.ask, {'new_med', 'med_only', 'still_ask'})  # old_high confirmed high, off the list
        self.assertEqual([c['key'] for c in report['conflicts']], ['M:1'])
        self.assertEqual(sorted(r['key'] for r in report['replaced']),
                         ['M:2', 'M:3', 'M|alpha|alone'])
        self.assertEqual(report['counts']['handles_kept_ready_despite_medium'], 1)


class EndToEnd(unittest.TestCase):
    def test_import_and_idempotent_reimport(self):
        filler = [master_row(f"Filler{chr(97 + i // 26)}{chr(97 + i % 26)} "
                             f"Last{chr(97 + i // 26)}{chr(97 + i % 26)}",
                             'Alpha University', f'filler{i}', 'high')
                  for i in range(120)]
        rows = filler + [
            master_row('Bee Jay', 'Alpha University', 'bee_jay', 'high'),
            master_row('Med Player', 'Alpha University', 'med_player', 'medium', status='review_before_dm'),
            master_row('No Board', 'Nowhere College', 'no_board', 'high'),
            master_row('Bad Handle', 'Alpha University', 'bad_handle.', 'high'),
            master_row('Blank One', 'Alpha University', '', '', status='needs_handle')]
        seen_rows = [{'gender': 'M', 'espn_id': str(1000 + i), 'player_name': r['player_name'],
                      'espn_team_id': '9', 'team_short': 'Alpha', 'team_display': 'Alpha',
                      'games': '10', 'minutes_total': '100', 'avg_minutes': '10', 'points_total': '50'}
                     for i, r in enumerate(filler)]
        seen_rows += [
            {'gender': 'M', 'espn_id': '2001', 'player_name': 'Bee Jay', 'espn_team_id': '9',
             'team_short': 'Alpha', 'team_display': 'Alpha', 'games': '10',
             'minutes_total': '100', 'avg_minutes': '10', 'points_total': '50'},
            {'gender': 'M', 'espn_id': '2002', 'player_name': 'Med Player', 'espn_team_id': '9',
             'team_short': 'Alpha', 'team_display': 'Alpha', 'games': '10',
             'minutes_total': '100', 'avg_minutes': '10', 'points_total': '50'}]
        existing = {'handles': {'M:2001': ['someone_else', 'x'], 'M:9999': ['kept_by_id', 'l']},
                    'names': {'M|alpha|beejay': ['someone_else', 's']}, 'ask': []}
        with tempfile.TemporaryDirectory() as tmp:
            master, espn = Path(tmp) / 'master.csv', Path(tmp) / 'espn.csv'
            write_csv(master, rows)
            write_csv(espn, seen_rows, list(seen_rows[0]))
            out, report = import_master.import_master(master, existing, espn_seen=espn)
            again, _ = import_master.import_master(master, out, espn_seen=espn)
        self.assertEqual(json.dumps(out, sort_keys=True), json.dumps(again, sort_keys=True))
        index = match.prepare(out)
        self.assertEqual(index.handles['M:9999'], ('kept_by_id', 'l'))  # never dropped
        self.assertEqual(index.handles['M:2001'], ('bee_jay', 'l'))     # wrong-mark replaced by high
        self.assertEqual(index.handles['M:2002'], ('med_player', 'r'))  # medium = check first
        self.assertIn('med_player', index.ask)
        self.assertEqual(sorted(u['player_name'] for u in report['unplaced']), ['Bad Handle', 'No Board'])
        self.assertEqual([r['player_name'] for r in report['invalid']], ['Bad Handle'])
        player = SimpleNamespace(key='M:2002', league='M', school='Alpha', name='Med Player')
        self.assertEqual(match.find(index, player), ('med_player', 'r'))
        player = SimpleNamespace(key='M:7777', league='M', school='Nowhere College', name='No Board')
        self.assertEqual(match.find(index, player), ('no_board', 'l'))  # master spelling fallback

    def test_coverage_reports_on_the_master(self):
        rows = [master_row('Al One', 'Alpha University', 'al_one', 'high'),
                master_row('Bo Two', 'Beta University', 'bo_two', 'medium', gender='W', division='2'),
                master_row('Cy Three', 'Beta University', '', '', gender='W', division='2')]
        with tempfile.TemporaryDirectory() as tmp:
            master, index = Path(tmp) / 'master.csv', Path(tmp) / 'handles.json'
            write_csv(master, rows)
            index.write_text(json.dumps({'handles': {}, 'names': {'M|alpha|alone': 'al_one'}}))
            report = coverage.coverage(master, index, list_paths=())
        self.assertEqual(report['sheet']['totals']['high'], 1)
        self.assertEqual(report['sheet']['by_division_gender']['D2 W']['medium_check_first'], 1)
        self.assertEqual(report['sheet']['by_division_gender']['D2 W']['blank'], 1)


if __name__ == '__main__':
    unittest.main()
