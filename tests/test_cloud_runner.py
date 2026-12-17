"""The cloud runner must never replace a good page with a partial or empty one."""
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
import run_cloud
from recruit_hoops.models import Game, Player
from recruit_hoops.timeutil import ET


def game(players=True, **event):
    g = Game('ncaa-1', 'M', 'A at B', '', 'FINAL', 'final', True, True, event=dict(
        {'division': 2, 'ncaa': {'away': {'names': {'short': 'A'}, 'score': 9}, 'home': {'names': {'short': 'B'}, 'score': 8}}}, **event))
    if players:
        g.players = [Player(str(i), f'P{i} X', 'A', 'A', '1', 'M', g.id, 'B', 10, pts=10 - i) for i in range(5)]
    return g


def many(n, league, division, players):
    out = [game(players=players, division=division) for _ in range(n)]
    for i, g in enumerate(out):
        g.league, g.id = league, f'ncaa-{league}{division}-{i}'
    return out


DEC, MAR = date(2026, 12, 16), date(2026, 3, 11)
INDEX = {'handles': {'M:0': ['zero', 'l'], 'M:1': ['one', 's'], 'M:2': ['two', 'x']}, 'contacted': ['one']}


class CloudRunner(unittest.TestCase):
    def data(self, games):
        return run_cloud.day_data(date(2026, 12, 15), games, [], INDEX, datetime(2026, 12, 16, tzinfo=ET), 'pc')

    def test_day_rolls_at_noon(self):
        self.assertEqual(run_cloud.game_day(datetime(2026, 12, 16, 3, 10, tzinfo=ET)), date(2026, 12, 15))
        self.assertEqual(run_cloud.game_day(datetime(2026, 12, 16, 12, 10, tzinfo=ET)), date(2026, 12, 16))

    def test_states(self):
        rows = self.data([game()])['games'][0]['p']
        self.assertEqual([(r[3], r[11], r[12]) for r in rows], [(10, 'zero', 'ready'), (9, 'one', 'done'), (8, '', 'none'), (7, '', 'none'), (6, '', 'none')])

    def test_top_five_plus_big_numbers(self):
        g = game()
        line = lambda i, **stats: Player(str(i), f'P{i} X', 'A', 'A', '1', 'M', g.id, 'B', stats.pop('minutes', 10), **stats)
        g.players += [line(5, pts=2, reb=10), line(6, ast=7, stl=4), line(7, pts=5, reb=9, ast=6, stl=3, blk=3), line(8, pts=1, blk=4)]
        g.players[0].reb = 15  # a top scorer is listed once, as a scorer
        day = self.data([g])
        self.assertEqual([(r[0], r[14]) for r in day['games'][0]['p']],
                         [('P0 X', ''), ('P1 X', ''), ('P2 X', ''), ('P3 X', ''), ('P4 X', ''), ('P5 X', '10 rebounds'), ('P8 X', '4 blocks'), ('P6 X', '7 assists and 4 steals')])
        self.assertEqual(day['totals']['scorers'], 8)
        self.assertEqual(day['rule'], {'top': 5, 'big': '10 rebounds, 7 assists, 4 steals or 4 blocks'})
        g.issue = 'do not sum'
        self.assertEqual(self.data([g])['games'], [])
        self.assertEqual(run_cloud.picks([]), [])
        # a box that rounds a short shift to 0 minutes still counts; a top scorer has to have scored
        short = [line(1, pts=9), line(2, pts=4, minutes=0), line(3, pts=0), line(4, pts=0, reb=11)]
        self.assertEqual([(p.name, why) for p, why in run_cloud.picks(short)], [('P1 X', ''), ('P2 X', ''), ('P4 X', '11 rebounds')])

    def test_kept_night_marks_players_messaged_since(self):
        row = lambda handle, state, *more: ['N', 'A', 'B', 9, 1, 1, 1, 1, '1-2', '0-0', '0-0', handle, state, 0, *more]
        day = {'totals': {'finals': 1, 'scorers': 4, 'ready': 2, 'sheet': 1, 'check': 0, 'none': 1, 'done': 0},
               'games': [{'p': [row('Zero', 'ready'), row('one', 'sheet', ''), row('two', 'ready', ''), row('', 'none', '')]}]}
        out = run_cloud.mark_messaged(day, {'zero', 'one', '', 'M:9'})
        self.assertEqual([r[12] for r in out['games'][0]['p']], ['done', 'done', 'ready', 'none'])
        self.assertEqual(out['totals'], {'finals': 1, 'scorers': 4, 'ready': 1, 'sheet': 0, 'check': 0, 'none': 1, 'done': 2})

    def test_one_sided_game_is_labelled_and_full_hold_is_listed(self):
        held = {'2': {'school': 'B', 'reason': 'do not sum'}}
        one = self.data([game(held_teams=held, held_reason='do not sum')])
        self.assertEqual(one['games'][0]['miss'], ['B'])
        self.assertEqual(one['held'], [])
        both = game(players=False, held_teams=held)
        both.issue = 'do not sum'
        self.assertEqual(len(self.data([both])['held']), 1)

    def test_unplayed_game_shows_no_score(self):
        g = game(players=False)
        g.final, g.state, g.status = False, 'post', 'Suspended - 1st'
        for side in ('away', 'home'):
            g.event['ncaa'][side]['score'] = '0'
        row = self.data([g])['waiting'][0]
        self.assertEqual((row['t'], row['why']), ([['A', None], ['B', None]], 'Suspended'))

    def run_main(self, games, problems, argv=('--day', '2026-12-15'), previous=None, then=None, now=None):
        """then: what a second collect() does (a result or an exception); previous: text of the live page."""
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in (('handles.json', json.dumps(INDEX)), ('static.json', '{"logo":""}'),
                               ('page.html', 'const ALL=/*DATA*/null{{DAY_TITLE}}')):
                (Path(tmp) / name).write_text(text, encoding='utf-8')
            out, live = Path(tmp) / 'index.html', Path(tmp) / 'live.html'
            if previous is not None:
                live.write_text(previous, encoding='utf-8')
                argv = [*argv, '--previous', str(live)]
            queue = iter([(games, problems)] + ([then] if then else []))

            def fake(*args):
                item = next(queue)
                if callable(item):
                    return item(out)  # lets a test look at the page while the second collect runs
                if isinstance(item, Exception):
                    raise item
                return item
            collect = mock.Mock(side_effect=fake)
            with mock.patch.object(run_cloud, 'HERE', Path(tmp)), mock.patch.object(run_cloud, 'collect', collect), mock.patch('builtins.print'), \
                    mock.patch.object(run_cloud, 'now_eastern', return_value=now or datetime(2026, 12, 16, 3, 10, tzinfo=ET)):
                code = run_cloud.main([*argv, '--out', str(out)])
            self.collect = collect
            return code, out.read_text(encoding='utf-8') if out.exists() else None

    def live_page(self, games, day=date(2026, 12, 15), at=datetime(2026, 12, 16, 5, tzinfo=ET), index=None):
        data = run_cloud.day_data(day, games, [], INDEX, at, 'pc')
        data['index'] = index or hashlib.sha256((json.dumps(INDEX) + repr(run_cloud.rule())).encode()).hexdigest()[:12]
        return run_cloud.page([data], {'logo': ''}, 'const ALL=/*DATA*/null{{DAY_TITLE}}')

    def days_of(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'p.html').write_text(text, encoding='utf-8')
            return list(run_cloud.days_in(Path(tmp) / 'p.html'))

    def test_source_failure_or_no_finals_never_writes(self):
        self.assertEqual(self.run_main([game()], ['M D1 scoreboard: 403']), (3, None))
        self.assertEqual(self.run_main([], []), (3, None))

    def test_good_run_writes_escaped_page(self):
        g = game()
        g.players[0].name = '</script><b>'
        code, text = self.run_main([g], [])
        self.assertEqual(code, 0)
        self.assertNotIn('</script>', text)

    def test_box_outage_is_a_problem(self):
        self.assertEqual(run_cloud.source_problems(many(10, 'M', 1, players=True), DEC), [])
        self.assertTrue(run_cloud.source_problems(many(10, 'M', 1, players=False), DEC))
        # a few held games in a small group are normal
        self.assertEqual(run_cloud.source_problems(many(5, 'M', 2, players=False), DEC), [])

    def test_missing_division_is_a_problem(self):
        lower = many(20, 'W', 2, players=True)
        self.assertTrue(run_cloud.source_problems(lower, DEC))  # no D1 at all
        self.assertEqual(run_cloud.source_problems(lower + many(1, 'W', 1, players=True), DEC), [])
        self.assertTrue(run_cloud.source_problems(many(20, 'M', 1, players=True), DEC))  # no D2 or D3

    def test_lower_divisions_may_be_missing_in_march(self):
        d1 = many(38, 'M', 1, players=True)
        self.assertEqual(run_cloud.source_problems(d1, MAR), [])
        self.assertTrue(run_cloud.source_problems(d1, DEC))
        self.assertTrue(run_cloud.source_problems(many(20, 'W', 2, players=True), MAR))  # D1 missing is always a problem

    def test_finals_without_scorers_never_write(self):
        self.assertEqual(self.run_main([game(players=False)], []), (3, None))

    def test_time_limit_keeps_or_publishes(self):
        for page, code in ((None, 3), (Path('index.html'), 0)):
            with mock.patch.object(run_cloud.os, '_exit') as leave, mock.patch('builtins.print'):
                timer = run_cloud.stop_when_late({'page': page}, limit=0.01)
                timer.join(2)
            leave.assert_called_once_with(code)

    def test_timer_is_cancelled_on_every_return_path(self):
        with mock.patch.object(run_cloud, 'stop_when_late') as start:
            self.run_main([game()], [])
            self.run_main([], [])
            with self.assertRaises(SystemExit):
                self.run_main([], [], argv=('--day', 'bad'))
        self.assertEqual(start.return_value.cancel.call_count, 3)

    def test_days_in_round_trips_a_page(self):
        text = self.live_page([game()])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'p.html'
            path.write_text(text, encoding='utf-8')
            self.assertEqual(list(run_cloud.days_in(path)), ['2026-12-15'])
            path.write_text(text[:60], encoding='utf-8')  # damaged
            self.assertEqual(run_cloud.days_in(path), {})
            self.assertEqual(run_cloud.days_in(Path(tmp)), {})  # a folder
            self.assertEqual(run_cloud.days_in(Path('')), {})  # --previous ''
        self.assertEqual(run_cloud.days_in(Path('missing.html')), {})

    def test_days_in_skips_entries_without_totals(self):
        text = 'const ALL={"days":[{"day":"2026-12-15"},{"day":"2026-12-14","totals":{"finals":1,"scorers":3}}]}'
        self.assertEqual(self.days_of(text), ['2026-12-14'])

    def test_shrinking_page_is_refused_only_when_large(self):
        def shrinks(old, new):
            live = self.live_page(many(old, 'M', 1, players=True) + many(old, 'M', 2, players=True))
            return self.run_main(many(new, 'M', 1, players=True) + many(old, 'M', 2, players=True), [], previous=live)[0]
        self.assertEqual(shrinks(40, 30), 3)
        self.assertEqual(shrinks(40, 38), 0)
        self.assertEqual(shrinks(40, 40), 0)
        live = self.live_page(many(4, 'M', 1, players=True))
        self.assertEqual(self.run_main(many(3, 'M', 1, players=True), [], previous=live)[0], 0)

    def test_last_night_is_reused_and_its_failure_is_harmless(self):
        now = datetime(2026, 12, 16, 14, 10, tzinfo=ET)
        code, text = self.run_main([game()], [], argv=(), previous=self.live_page([game()]), now=now)
        self.assertEqual(code, 0)
        self.assertEqual(self.collect.call_count, 1)
        self.assertEqual(self.days_of(text), ['2026-12-16', '2026-12-15'])
        code, text = self.run_main([game()], [], argv=(), then=ValueError('boom'), now=now)
        self.assertEqual(code, 0)
        self.assertEqual(self.days_of(text), ['2026-12-16'])

    def test_stale_last_night_is_collected_again(self):
        now, early = datetime(2026, 12, 16, 14, 10, tzinfo=ET), datetime(2026, 12, 16, 1, tzinfo=ET)
        live = self.live_page([game()], at=early)
        better = [game(), game()]
        code, text = self.run_main([game()], [], argv=(), previous=live, then=(better, []), now=now)
        self.assertEqual((code, self.collect.call_count), (0, 2))
        self.assertEqual(self.days_of(text), ['2026-12-16', '2026-12-15'])
        self.assertIn('"finals":2', text)
        # failing, raising or smaller collections keep the old entry
        for then in ((better, ['M D1 scoreboard: 403']), ValueError('boom'), ([], [])):
            code, text = self.run_main([game()], [], argv=(), previous=live, then=then, now=now)
            self.assertEqual((code, self.days_of(text)), (0, ['2026-12-16', '2026-12-15']))
            self.assertIn('"finals":1', text)
        # nothing to fall back on and a bad collection: today only
        code, text = self.run_main([game()], [], argv=(), then=(better, ['x']), now=now)
        self.assertEqual(self.days_of(text), ['2026-12-16'])

    def test_old_handles_are_not_reused_for_new_files(self):
        now = datetime(2026, 12, 16, 14, 10, tzinfo=ET)
        live = self.live_page([game()], index='someoldindex')  # fresh by time, built from another handles.json
        self.run_main([game()], [], argv=(), previous=live, then=([game(), game()], []), now=now)
        self.assertEqual(self.collect.call_count, 2)

    def test_last_night_is_on_the_page_before_it_is_collected_again(self):
        now, early = datetime(2026, 12, 16, 14, 10, tzinfo=ET), datetime(2026, 12, 16, 1, tzinfo=ET)
        seen = []
        stop = lambda out: seen.append(self.days_of(out.read_text(encoding='utf-8'))) or (_ for _ in ()).throw(SystemExit(3))
        with self.assertRaises(SystemExit):
            self.run_main([game()], [], argv=(), previous=self.live_page([game()], at=early), then=stop, now=now)
        self.assertEqual(seen, [['2026-12-16', '2026-12-15']])

    def test_lower_division_crash_is_a_problem(self):
        with mock.patch.object(run_cloud, 'PublicHTTP'), mock.patch.object(run_cloud, 'ESPN') as espn, \
                mock.patch.object(run_cloud, 'lower_divisions', side_effect=ValueError('bad row')):
            espn.return_value.scoreboard.return_value = []
            games, problems = run_cloud.collect(date(2026, 12, 15), 'unused')
        self.assertEqual(problems, ['NCAA: bad row'])

    def test_page_names_divisions_with_no_games(self):
        html = (Path(run_cloud.__file__).parent / 'page.html').read_text(encoding='utf-8')
        self.assertIn('No games were listed for: ', html)
        self.assertIn('D.cover||[]', html)  # older days have no cover

    def test_message_opens_with_the_number_that_listed_the_player(self):
        html = (Path(run_cloud.__file__).parent / 'page.html').read_text(encoding='utf-8')
        line = '{pts} pts / {reb} reb / {ast} ast'
        self.assertIn(f"replace('{line}',()=>p[14])", html)
        # the page swaps this exact text, so the message file must still have it
        self.assertIn(line, (Path(run_cloud.__file__).parents[1] / 'templates/balled_out.txt').read_text(encoding='utf-8'))

    def test_days_in_wants_whole_numbers(self):
        for bad in ('true', '"3"', '2.5'):
            text = 'const ALL={"days":[{"day":"2026-12-14","totals":{"finals":%s,"scorers":3}}]}' % bad
            self.assertEqual(self.days_of(text), [])

    def test_page_without_a_data_slot_is_refused(self):
        with self.assertRaises(ValueError):
            run_cloud.page([{'day': '2026-12-15'}], {'logo': ''}, 'no slot {{DAY_TITLE}}')


if __name__ == '__main__':
    unittest.main()
