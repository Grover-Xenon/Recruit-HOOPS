"""Nash tiers: high=ready, medium=check-first, unproven=(unproven) candidate
(never ready, never check, never counted as found), blank=none."""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'cloud'))
import coverage
import import_master
import match
import run_cloud
import sheet_match
from recruit_hoops.models import Game, Player
from recruit_hoops.timeutil import ET

FIELDS = ['player_name', 'school', 'division', 'gender', 'minutes_or_games',
          'instagram_handle', 'instagram_url', 'possible_handle', 'confidence',
          'match_evidence', 'status', 'source_batch', 'source']


def row(name, school, handle, confidence, possible='', gender='M', division='1',
        status='found', evidence='name-only, no school tie'):
    return {'player_name': name, 'school': school, 'division': division, 'gender': gender,
            'minutes_or_games': '100min/10gp', 'instagram_handle': handle,
            'instagram_url': f'https://www.instagram.com/{handle}/' if handle else '',
            'possible_handle': possible, 'confidence': confidence,
            'match_evidence': evidence, 'status': status,
            'source_batch': 'test', 'source': 'test'}


def write_csv(path, rows, fields=FIELDS):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        out = csv.DictWriter(f, fields, extrasaction='ignore')
        out.writeheader()
        out.writerows(rows)


class LoadTiers(unittest.TestCase):
    def test_unproven_from_possible_handle_and_filter_on_confidence(self):
        rows = [row('Al One', 'Alpha', 'al_one', 'high', status='needs_handle'),
                row('Bo Two', 'Alpha', '', 'unproven', possible='bo_two',
                    status='found'),  # status lies; confidence rules
                row('Cy Three', 'Alpha', 'cy_three', 'Unproven'),
                row('Di Four', 'Alpha', '', '', possible='di_four',
                    status='unproven_candidate'),  # stale queue guess: ignored
                row('Ed Five', 'Alpha', 'ed_five', '', status='found'),
                row('Fi Six', 'Alpha', '', 'medium', possible='fi_six')]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'master.csv'
            write_csv(path, rows)
            found, stats = import_master.load_master(path)
            loaded = sheet_match.load_rows(path)
        self.assertEqual([(r['player_name'], r['handle'], r['code']) for r in found],
                         [('Al One', 'al_one', 'l'), ('Bo Two', 'bo_two', 'u'),
                          ('Cy Three', 'cy_three', 'u'), ('Fi Six', '', 'r')])
        self.assertEqual(stats['confidence_unproven'], 2)
        self.assertEqual([(r['handle'], r['code']) for r in loaded],
                         [('al_one', 'l'), ('bo_two', 'u'), ('cy_three', 'u')])

    def test_assign_weakest_wins_and_sheet_merge_never_upgrades_unproven(self):
        rows = [{'player_name': 'Al One', 'school': 'Alpha', 'gender': 'M',
                 'handle': 'al_one', 'code': 'l'},
                {'player_name': 'Al One', 'school': 'Alpha', 'gender': 'M',
                 'handle': 'al_one', 'code': 'u'}]
        result = sheet_match.assign(rows, [('M', 'Alpha', 'Al One', 'M:1', 'g1')],
                                    lambda x, b: 3, {})
        self.assertEqual(result.by_key_entries, {'M:1': ('al_one', 'u')})
        out, _ = sheet_match.merge({}, set(), {}, result.by_key_entries, {})
        self.assertEqual(out, {'M:1': ['al_one', 'u']})  # not 's', not ready
        out, _ = sheet_match.merge({'M:1': ['trusted', 'l']}, set(), {},
                                   {'M:1': ('candidate', 'u')}, {})
        self.assertEqual(out, {'M:1': ['trusted', 'l']})  # candidate displaces nothing


class MatchTier(unittest.TestCase):
    def test_find_returns_unproven_on_every_path(self):
        index = {'handles': {'M:1': ['cand_one', 'u'], 'M:2': ['cand_one', 'u']},
                 'names': {'M|alpha|botwo': ['cand_two', 'u'],
                           'M|beta|cythree': ['cand_three', 'l']}}
        by_key = SimpleNamespace(key='M:1', league='M', school='Alpha', name='Al One')
        self.assertEqual(match.find(index, by_key), ('cand_one', 'u'))  # other number: stays u
        by_name = SimpleNamespace(key='M:9', league='M', school='Alpha', name='Bo Two')
        self.assertEqual(match.find(index, by_name), ('cand_two', 'u'))
        # New school spelling, unique name: high demotes to check, unproven stays u.
        fallback = SimpleNamespace(key='M:9', league='M', school='Beta University', name='Cy Three')
        self.assertEqual(match.find(index, fallback), ('cand_three', 'r'))
        fallback = SimpleNamespace(key='M:9', league='M', school='Alpha University', name='Bo Two')
        self.assertEqual(match.find(index, fallback), ('cand_two', 'u'))
        self.assertEqual(match.tier_name('u'), 'unproven')
        again = match.prepare(json.loads(json.dumps(match.compact(index))))
        self.assertEqual(again.handles['M:1'], ('cand_one', 'u'))  # compact round-trip


class MergeTier(unittest.TestCase):
    def test_unproven_merge_policy_and_sweep(self):
        existing = {'handles': {'M:1': ['ready_one', 'l'],   # diff candidate: kept
                                'M:2': ['wrong_one', 'x'],   # diff candidate: lands u
                                'M:3': ['same_cand', 'l'],   # same, unproven-only: swept to u
                                'M:4': ['confirmed', 'c'],   # same: human-confirmed exempt
                                'M:5': ['check_one', 'r']},  # diff candidate: kept
                    'names': {'M|alpha|alone': ['sheet_one', 's']},
                    'ask': []}
        key_entries = {'M:1': ('cand1', 'u'), 'M:2': ('cand2', 'u'),
                       'M:3': ('same_cand', 'u'), 'M:4': ('confirmed', 'u'),
                       'M:5': ('cand5', 'u'), 'M:6': ('cand6', 'u')}
        name_entries = {'M|alpha|alone': ('cand_name', 'u')}
        rows = [{'handle': h, 'confidence': 'unproven'}
                for h in ('cand1', 'cand2', 'same_cand', 'confirmed', 'cand5', 'cand6', 'cand_name')]
        out, report = import_master.merge(existing, key_entries, name_entries, rows)
        index = match.prepare(out)
        self.assertEqual(index.handles['M:1'], ('ready_one', 'l'))
        self.assertEqual(index.handles['M:2'], ('cand2', 'u'))
        self.assertEqual(index.handles['M:3'], ('same_cand', 'u'))  # never stays ready
        self.assertEqual(index.handles['M:4'], ('confirmed', 'c'))
        self.assertEqual(index.handles['M:5'], ('check_one', 'r'))  # never becomes check
        self.assertEqual(index.handles['M:6'], ('cand6', 'u'))
        self.assertEqual(index.names['M|alpha|alone'], ('sheet_one', 's'))
        self.assertTrue({'cand2', 'same_cand', 'cand6'} <= index.ask)  # prove before DM
        self.assertEqual(report['counts']['handles_swept_l_to_u_unproven'], 1)

    def test_high_and_medium_replace_unproven(self):
        existing = {'handles': {'M:1': ['cand1', 'u'], 'M:2': ['cand2', 'u']}, 'names': {}}
        out, _ = import_master.merge(
            existing, {'M:1': ('proven1', 'l'), 'M:2': ('proven2', 'r')}, {},
            [{'handle': 'proven1', 'confidence': 'high'},
             {'handle': 'proven2', 'confidence': 'medium'}])
        index = match.prepare(out)
        self.assertEqual(index.handles, {'M:1': ('proven1', 'l'), 'M:2': ('proven2', 'r')})


class EndToEnd(unittest.TestCase):
    def test_import_idempotent_and_unproven_not_ready(self):
        filler = [row(f"Filler{chr(97 + i // 26)}{chr(97 + i % 26)} "
                      f"Last{chr(97 + i // 26)}{chr(97 + i % 26)}",
                      'Alpha University', f'filler{i}', 'high') for i in range(120)]
        rows = filler + [
            row('Bee Jay', 'Alpha University', 'bee_jay', 'high'),
            row('Med Player', 'Alpha University', 'med_player', 'medium'),
            row('Cand Player', 'Alpha University', '', 'unproven', possible='cand_player',
                status='unproven_candidate'),
            row('No Board', 'Nowhere College', '', 'unproven', possible='no_board',
                status='unproven_candidate'),
            row('Blank One', 'Alpha University', '', '', possible='stale_guess',
                status='needs_handle')]
        seen_rows = [{'gender': 'M', 'espn_id': str(1000 + i), 'player_name': r['player_name'],
                      'espn_team_id': '9', 'team_short': 'Alpha'}
                     for i, r in enumerate(filler)]
        seen_rows += [{'gender': 'M', 'espn_id': eid, 'player_name': name,
                       'espn_team_id': '9', 'team_short': 'Alpha'}
                      for eid, name in (('2001', 'Bee Jay'), ('2002', 'Med Player'),
                                        ('2003', 'Cand Player'))]
        with tempfile.TemporaryDirectory() as tmp:
            master, espn = Path(tmp) / 'master.csv', Path(tmp) / 'espn.csv'
            write_csv(master, rows)
            write_csv(espn, seen_rows, list(seen_rows[0]))
            out, report = import_master.import_master(master, {'handles': {}, 'names': {}},
                                                      espn_seen=espn)
            again, _ = import_master.import_master(master, out, espn_seen=espn)
        self.assertEqual(json.dumps(out, sort_keys=True), json.dumps(again, sort_keys=True))
        self.assertEqual((report['counts']['found_rows'], report['counts']['unproven_rows']),
                         (122, 2))
        self.assertEqual(report['counts']['placed_unproven_rows'], 1)
        index = match.prepare(out)
        self.assertEqual(index.handles['M:2003'], ('cand_player', 'u'))
        self.assertIn('cand_player', index.ask)
        player = SimpleNamespace(key='M:2003', league='M', school='Alpha', name='Cand Player')
        self.assertEqual(match.find(index, player), ('cand_player', 'u'))
        player = SimpleNamespace(key='M:7777', league='M', school='Nowhere College', name='No Board')
        self.assertEqual(match.find(index, player), ('no_board', 'u'))  # spelling fallback, still u
        self.assertNotIn('stale_guess', {h for h, _c in index.handles.values()})


class PageAndCounts(unittest.TestCase):
    def game(self, league='M', division=1):
        g = Game('ncaa-1', league, 'A at B', '', 'FINAL', 'final', True, True,
                 event={'division': division,
                        'ncaa': {'away': {'names': {'short': 'A'}, 'score': 9},
                                 'home': {'names': {'short': 'B'}, 'score': 8}}})
        g.players = [Player(str(i), f'P{i} X', 'A', 'A', str(division), league, g.id, 'B', 10,
                            pts=10 - i) for i in range(5)]
        return g

    def test_day_data_unproven_state_totals_and_no_done(self):
        index = {'handles': {'M:0': ['ready0', 'l'], 'M:1': ['med1', 'r'],
                             'M:2': ['cand2', 'u']},
                 'contacted': ['cand2'], 'ask': ['med1', 'cand2']}
        day = run_cloud.day_data(date(2026, 12, 16), [self.game()], [], index,
                                 datetime(2026, 12, 17, tzinfo=ET), 'pc')
        rows = day['games'][0]['p']
        self.assertEqual([(r[11], r[12]) for r in rows],
                         [('ready0', 'ready'), ('med1', 'check'), ('cand2', 'unproven'),
                          ('', 'none'), ('', 'none')])
        self.assertEqual({k: day['totals'][k] for k in ('ready', 'check', 'unproven', 'none')},
                         {'ready': 1, 'check': 1, 'unproven': 1, 'none': 2})
        kept = run_cloud.mark_messaged(day, {'cand2', 'ready0'})
        self.assertEqual([r[12] for r in kept['games'][0]['p']],
                         ['done', 'check', 'unproven', 'none', 'none'])
        self.assertEqual(kept['totals']['unproven'], 1)

    def test_page_labels_unproven_and_gives_it_no_copy_button(self):
        html = (ROOT / 'cloud/page.html').read_text(encoding='utf-8')
        self.assertIn("unproven:['(unproven)'", html)
        self.assertIn("p[12]==='unproven'?' (unproven)':''", html)  # label next to handle
        self.assertIn('<option value="unproven">(unproven)', html)
        self.assertIn("const can=p=>p[12]==='ready'||p[12]==='sheet';", html)
        self.assertIn('not counted as found', html)

    def test_coverage_counts_unproven_separately_never_found(self):
        rows = [row('Al One', 'Alpha', 'al_one', 'high'),
                row('Bo Two', 'Beta', 'bo_two', 'medium', gender='W', division='2'),
                row('Cy Three', 'Beta', '', 'unproven', possible='cy_three',
                    gender='W', division='2', status='unproven_candidate'),
                row('Di Four', 'Beta', '', '', gender='W', division='2')]
        with tempfile.TemporaryDirectory() as tmp:
            master, index_path = Path(tmp) / 'master.csv', Path(tmp) / 'handles.json'
            write_csv(master, rows)
            index_path.write_text(json.dumps(
                {'handles': {'W:1': ['cy_three', 'u']},
                 'names': {'M|alpha|alone': 'al_one', 'W|beta|cythree': ['cy_three', 'u']}}))
            report = coverage.coverage(master, index_path, list_paths=())
        totals = report['sheet']['totals']
        self.assertEqual((totals['high'], totals['medium_check_first'], totals['found'],
                          totals['unproven'], totals['blank']), (1, 1, 2, 1, 1))
        d2w = report['sheet']['by_division_gender']['D2 W']
        self.assertEqual((d2w['found'], d2w['unproven']), (1, 1))
        self.assertEqual(report['index']['unproven_handle_keys'], 1)
        self.assertEqual(report['index']['unproven_name_entries'], 1)


class BuildMaster(unittest.TestCase):
    def test_build_master_unproven_possible_handle_not_found(self):
        source = next((p for p in (ROOT.parent / 'work/build_master.py',
                                   ROOT / 'tools/build_master.py') if p.exists()), None)
        if source is None:
            self.skipTest('build_master.py not in this package layout')
        base = ['player_name', 'school', 'division', 'gender', 'minutes_or_games']
        people = [dict(zip(base, (n, 'Alpha', '1', 'M', '10'))) for n in
                  ('Al One', 'Bo Two', 'Cy Three', 'Di Four')]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            work, bot = tmp / 'work', tmp / 'recruithoops-bot'
            (bot / 'data').mkdir(parents=True)
            (bot / 'lists').mkdir(parents=True)
            work.mkdir()
            shutil.copy(source, work / 'build_master.py')
            write_csv(work / 'universe.csv', people, base)
            write_csv(work / 'universe-queue.csv', people, base)
            write_csv(bot / 'data/nash_handles.csv', [], FIELDS)
            write_csv(work / 'list1-merged.csv', [row('Al One', 'Alpha', 'al_one', 'high')], FIELDS)
            write_csv(bot / 'lists/2-fill-next-whole-season.csv',
                      [row('Al One', 'Alpha', 'al_one', 'high')], FIELDS)
            write_csv(work / 'd1-batch1-filled.csv', [
                row('Bo Two', 'Alpha', '', 'unproven', possible='bo_two',
                    status='unproven_candidate'),
                row('Cy Three', 'Alpha', '', '', possible='stale_guess'),  # never promoted
                row('Di Four', 'Alpha', '', 'unproven', possible='di_cand',
                    status='unproven_candidate')], FIELDS)
            write_csv(work / 'd1-batch2-filled.csv', [
                row('Di Four', 'Alpha', 'di_proven', 'high')], FIELDS)  # upgrade replaces candidate
            run = subprocess.run([sys.executable, str(work / 'build_master.py')],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            with open(work / 'master-handles.csv', encoding='utf-8-sig', newline='') as f:
                master = {r['player_name']: r for r in csv.DictReader(f)}
        self.assertEqual((master['Bo Two']['confidence'], master['Bo Two']['possible_handle'],
                          master['Bo Two']['instagram_handle'], master['Bo Two']['status']),
                         ('unproven', 'bo_two', '', 'unproven_candidate'))
        self.assertEqual((master['Cy Three']['confidence'], master['Cy Three']['possible_handle']),
                         ('', ''))
        self.assertEqual((master['Di Four']['confidence'], master['Di Four']['instagram_handle'],
                          master['Di Four']['possible_handle']),
                         ('high', 'di_proven', ''))
        self.assertIn('found(high+medium) 2', run.stdout)
        self.assertIn('unproven(not found) 1', run.stdout)


if __name__ == '__main__':
    unittest.main()
