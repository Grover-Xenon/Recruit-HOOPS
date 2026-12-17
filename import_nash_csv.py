"""Import Nash's hand-gathered Instagram handle CSV (2026-12-10) into the board, accuracy first.

    .venv/Scripts/python.exe import_nash_csv.py CSV [--dupe-check CSV2] [--apply]

Dry run by default: prints counts and writes the report without touching the database.
Rules (from the coordinator's brief):
  * rows with no handle (confidence not_found) are skipped;
  * rows are matched to EXISTING players by exact school (registry alias) + name key + league
    + division; no player is ever created; unmatched or ambiguous rows go to the report;
  * grading uses finder.tier_result (the same rule as Board._grade_untiered). The CSV
    evidence is one host (instagram.com post captions), so the best possible grade is
    'likely'; medium confidence, evidence without a post URL or without the handle tagged,
    a handle repeated inside the CSV, or a handle already usable for another player all
    stay 'needs review';
  * an existing usable or human-confirmed handle that differs is never overwritten: it is
    reported as a conflict;
  * saves go through Board.save_handle with source 'Nash-supplied CSV' (automated import,
    not a human confirmation). Nothing is fetched: the Instagram URLs are evidence strings.
"""
import argparse
import csv
import json
import re
import sqlite3
import time
from collections import Counter, defaultdict
from functools import lru_cache
from contextlib import closing
from pathlib import Path

from recruit_hoops.finder import tier_result
from recruit_hoops.handles import clean_handle, normalize, roster_key
from recruit_hoops.registry import build_registry, resolve_school
from recruit_hoops.storage import read_json
from recruit_hoops.worklist import USABLE

ROOT = Path(__file__).resolve().parent
SOURCE = 'Nash-supplied CSV'
SOURCE_ALL = 'Nash CSV 2026-12-11 (Muse confirming)'   # Nash 12-11: insert all; Muse confirming
POST = re.compile(r'https?://(?:www\.)?instagram\.com/(?:p|reel|tv)/[A-Za-z0-9_-]+/?', re.I)
PROFILE = re.compile(r'https?://(?:www\.)?instagram\.com/[A-Za-z0-9_.]+/?', re.I)
TEAM = re.compile(r"official|athletics|basketball|\b[mw]bb\b|@\w*(?:bb|hoops|athletics)\b|team account", re.I)


def load_rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def registry():
    path = ROOT / 'config/schools_all.json'
    return read_json(path) if path.exists() else build_registry(ROOT)


def evidence_grade(row, handle):
    """Score for the single CSV evidence item: 80 (>= 70, so 'likely') only for a high-confidence
    row whose evidence quotes an Instagram post URL, names the handle in the text (not just in a
    profile URL) and points at a team or athletics source. Bio claims, own posts, exact-name
    account searches and photo credits stay at 50 ('needs review')."""
    text = row.get('match_evidence') or ''
    post = POST.search(text)
    bare = PROFILE.sub(' ', POST.sub(' ', text))
    named = re.search(r'(?<![A-Za-z0-9_.])@?' + re.escape(handle) + r'(?![A-Za-z0-9_])', bare, re.I) is not None
    team = TEAM.search(bare) is not None
    weak = re.search(r'photo (?:credit|courtesy)|courtesy of|account[- ]search', bare, re.I) is not None
    if (row.get('confidence') or '').strip().lower() == 'high' and post and named and team and not weak:
        return 80, post.group(0), 'team or athletics post names the handle'
    why = []
    if (row.get('confidence') or '').strip().lower() != 'high': why.append(f"confidence {row.get('confidence') or 'blank'}")
    if not post: why.append('no post URL in evidence')
    if not named: why.append('handle not named in evidence text')
    if not team: why.append('no team or athletics source named')
    if weak: why.append('photo credit or account search only')
    return 50, post.group(0) if post else '', '; '.join(why)


def school_names(reg, raw):
    """The CSV school, resolved through the registry. The CSV truncates some names at a comma
    ('Fairleigh Dickinson University,'), and box-score player rows carry short team names
    ('Malone', 'Southern N.H.'), so both sides are resolved and prefix forms are compared."""
    raw = (raw or '').strip().rstrip(',').strip()
    school = resolve_school(reg, raw)
    names = {normalize(raw)}
    if school:
        names |= {normalize(a) for a in {school['name'], *school.get('aliases', [])}}
    return school, names, normalize(raw)


STOP = {'of', 'the', 'and', 'at'}


@lru_cache(maxsize=None)
def _tokens(text):
    text = re.sub(r"[.'\u2019]", '', (text or '').lower()).replace('&', ' and ')
    return tuple(t for t in re.split(r'[^a-z0-9]+', text) if t and t not in STOP)


def _subseq(short, long):
    if not short or short[0] != long[0]:
        return False
    it = iter(long)
    return all(ch in it for ch in short)


def abbreviates(short, full):
    """True when every word of the board's short school name ('Wash. & Jeff.', 'Ky. Wesleyan',
    'VTSU Castleton', 'Southern N.H.') abbreviates a different word of the CSV school, in order:
    a same-first-letter subsequence of one word, or the initials of consecutive words."""
    st, ft = _tokens(short), _tokens(full)
    if not st or not ft:
        return False
    # 'Chico St.' / 'Fresno St.' put the state last; the sheet spells it
    # 'California State University, Chico'. A trailing St/State may match a
    # 'state' or 'saint' anywhere in the sheet name, the rest in order.
    if len(st) >= 2 and st[-1] in ('st', 'state') and any(w in ('state', 'saint') for w in ft):
        return abbreviates(' '.join(st[:-1]), full)
    i = 0
    for tok in st:
        while i < len(ft):
            if _subseq(tok, ft[i]):
                i += 1
                break
            k = len(tok)
            if len(tok) >= 2 and ''.join(w[0] for w in ft[i:i + k]) == tok:
                i += k
                break
            i += 1
        else:
            return False
    return True


def find_player(db, reg, row):
    """Identity match against existing players: exact name key + league + school. A school
    matches when both sides resolve to the same registry school, an alias matches exactly, or one
    name is a prefix of the other (5+ characters) (then the division must also agree). Division must
    otherwise agree unless all candidates share one school (programs moved divisions; noted).
    Returns (player_id, detail) or (None, reason)."""
    school, names, raw = school_names(reg, row.get('school') or '')
    division_text = str(row.get('division') or '').strip().lower()
    division_text = division_text.removeprefix('division').strip().removeprefix('d').strip()
    if division_text.endswith('.0'):
        division_text = division_text[:-2]
    if division_text not in ('1', '2', '3'):
        return None, 'bad division'
    division = int(division_text)
    league = {'m': 'M', 'men': 'M', 'male': 'M', 'w': 'W', 'women': 'W',
              'female': 'W', 'f': 'W'}.get((row.get('gender') or '').strip().lower(), '')
    cache = reg.setdefault('_import_resolve', {})

    def school_ok(s, div):
        n = normalize(s or '')
        if n in names:
            return True
        if school:
            other = cache.setdefault(s, resolve_school(reg, s))
            if other and other.get('name') == school.get('name'):
                return True
            if other:  # both resolve, to different schools ('Ohio' vs 'Ohio State')
                return False
        if div not in (None, division):
            return False
        # normalize() drops spaces, so 'Malone' -> 'malone' prefixes 'maloneuniversity'.
        if any(a.startswith(b) for a, b in ((n, raw), (raw, n)) if len(b) >= 5):
            return True
        return abbreviates(s, row.get('school') or '')

    rows = [r for r in db.execute('SELECT id,school,division FROM players WHERE name_key=? AND league=?',
                                  (roster_key(row.get('player_name') or ''), league)) if school_ok(r['school'], r['division'])]
    if not rows:
        return None, 'no exact player match' + ('' if school else ' (school not in registry)')
    same_div = [r for r in rows if r['division'] in (None, division)]
    note = 'matched'
    if not same_div and len({r['school'] for r in rows}) == 1:
        same_div, note = rows, f"matched (division differs: CSV D{division}, board D{rows[0]['division']})"
    rows = same_div
    if not rows:
        return None, 'no exact player match (division)'
    if len(rows) > 1:
        played = [r for r in rows if db.execute('SELECT 1 FROM stat_lines WHERE player_id=? LIMIT 1', (r['id'],)).fetchone()]
        if len(played) != 1:
            return None, f'ambiguous: {len(rows)} players match'
        rows = played
    return rows[0]['id'], note


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv')
    ap.add_argument('--dupe-check', help='second CSV expected to be contained in the first')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--insert-all', action='store_true',
                    help="Nash 12-11: every matched row becomes 'likely'; differing handles are replaced and logged")
    ap.add_argument('--baseline', help='pre-import backup DB; old handles for the conflicts log come from it')
    a = ap.parse_args(argv)
    rows = load_rows(a.csv)
    summary = Counter()
    if a.dupe_check:
        key = lambda r: (roster_key(r['player_name']), normalize(r['school']), r['division'], clean_handle(r.get('instagram_handle', '')))
        main_keys = {key(r) for r in rows}
        extra = [r for r in load_rows(a.dupe_check) if key(r) not in main_keys]
        summary['dupe_check_rows_not_in_main'] = len(extra)

    reg = registry()
    handle_count = Counter(clean_handle(r.get('instagram_handle', '')).lower() for r in rows if r.get('instagram_handle'))
    stamp = time.time()
    report, plans, replaced = [], [], []
    base = None
    if a.baseline:
        base = sqlite3.connect(f'file:{Path(a.baseline).resolve().as_posix()}?mode=ro', uri=True)
        base.row_factory = sqlite3.Row
    with closing(sqlite3.connect(f'file:{ROOT / "data/hopper.sqlite3"}?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        usable_owner = defaultdict(set)
        for r in db.execute(f'SELECT player_id,lower(handle) h FROM handles WHERE handle<>"" AND tier IN {USABLE}'):
            usable_owner[r['h']].add(r['player_id'])
        claimed = Counter()
        for row in rows:
            handle = clean_handle(row.get('instagram_handle', ''))
            out = dict(player_name=row['player_name'], school=row['school'], division=row['division'], gender=row['gender'],
                       handle=handle, confidence=row.get('confidence', ''), player_id='', old_handle='', old_tier='',
                       new_tier='', outcome='', detail='')
            report.append(out)
            if not handle or (row.get('confidence') or '').strip().lower() == 'not_found':
                out['outcome'] = 'skipped_no_handle'; continue
            pid, why = find_player(db, reg, row)
            if not pid:
                out['outcome'], out['detail'] = 'unmatched', why; continue
            out['player_id'] = pid
            matched_note = '' if why == 'matched' else why.removeprefix('matched ') + ' '
            old = (base or db).execute('SELECT handle,tier,human_confirmed,source FROM handles WHERE player_id=?', (pid,)).fetchone()
            if old and a.insert_all:
                out['old_handle'], out['old_tier'] = old['handle'], old['tier']
                if old['handle'] and old['handle'].lower() != handle.lower():
                    replaced.append(dict(player_id=pid, player=row['player_name'], school=row['school'],
                                         old_handle=old['handle'], old_tier=old['tier'], old_source=old['source'],
                                         old_human_confirmed=old['human_confirmed'], new_handle=handle,
                                         flag='HUMAN_CONFIRMED_REPLACED' if old['human_confirmed'] else ''))
            elif old:
                out['old_handle'], out['old_tier'] = old['handle'], old['tier']
                same = old['handle'].lower() == handle.lower()
                if old['handle'] and not same and (old['tier'] in USABLE or old['human_confirmed']):
                    out['outcome'], out['detail'] = 'conflict', f"existing {old['tier']} @{old['handle']} kept"; continue
                if same and (old['tier'] in USABLE or old['human_confirmed']):
                    out['outcome'], out['detail'] = 'already_usable', 'same handle already usable'; continue
            score, post, why = evidence_grade(row, handle)
            text = (row.get('match_evidence') or '')[:600]
            result = dict(handle=handle, checked_at=stamp, status='Nash-supplied CSV',
                          note=f'Nash-supplied CSV ({row.get("confidence")}): {why}',
                          candidates=[dict(handle=handle, evidence=[dict(source=post, score=score, reason=text, kind='nash_csv')])])
            school = resolve_school(reg, row['school'].strip().rstrip(',').strip()) or {}
            tier = tier_result(result, school.get('domains', []))['tier']
            holds = []
            if (row.get('confidence') or '').strip().lower() != 'high': holds.append('medium confidence')
            if handle_count[handle.lower()] > 1: holds.append('handle repeated in CSV')
            if usable_owner[handle.lower()] - {pid}: holds.append('handle already usable for another player')
            claimed[handle.lower()] += 1
            if claimed[handle.lower()] > 1: holds.append('two rows matched for this handle')
            if a.insert_all:
                tier = 'likely'
                result['status'] = SOURCE_ALL
                result['note'] = f'{SOURCE_ALL} ({row.get("confidence")}): {why}' + (' | flags: ' + '; '.join(holds) if holds else '')
            elif holds:
                tier = 'needs review'
                result['note'] += ' | held for review: ' + '; '.join(holds)
            result['tier'] = tier
            out['new_tier'] = tier
            out['outcome'] = 'import_usable' if tier in USABLE else 'import_review'
            out['detail'] = matched_note + result['note']
            plans.append((pid, result, out))

    saved = Counter()
    if a.apply and plans:
        from recruit_hoops.board import Board
        board = Board(ROOT)
        from recruit_hoops.dbretry import retry
        for pid, result, out in plans:
            status = board.save_handle(pid, result, SOURCE_ALL if a.insert_all else SOURCE)
            if status and a.insert_all:
                # Nash 12-11 overrides earlier downgrades and human decisions; logged in the conflicts file.
                retry(board.players.save_result, pid, dict(result, source=SOURCE_ALL, human_confirmed=0))
                out['detail'] += f' | overrode {status}'
            elif status:   # 'kept downgrade': an earlier audit or human decision stands
                out['outcome'], out['detail'] = 'kept_existing', f'save_handle: {status}'
            saved[out['outcome']] += 1
        if a.insert_all:
            with closing(sqlite3.connect(f'file:{ROOT / "data/hopper.sqlite3"}?mode=ro', uri=True)) as live:
                for pid, result, out in plans:
                    h, t = live.execute('SELECT handle,tier FROM handles WHERE player_id=?', (pid,)).fetchone()
                    out['new_tier'] = t
                    if h.lower() != result['handle'].lower():
                        out['outcome'] = 'not_saved'
                    elif t in USABLE:
                        out['outcome'] = 'inserted'
                    else:   # save_handle duplicate guard: handle already usable for another player
                        out['outcome'] = 'dup_owner_conflict'

    summary.update(r['outcome'] for r in report)
    summary['rows'] = len(rows)
    summary['by_tier'] = dict(Counter(r['new_tier'] for r in report if r['new_tier']))
    summary['unmatched_reasons'] = dict(Counter(r['detail'].split(':')[0] for r in report if r['outcome'] == 'unmatched'))
    summary['applied'] = bool(a.apply)
    day = time.strftime('%Y%m%d')
    suffix = '' if a.apply else '_dryrun'
    path = ROOT / f'reports/nash_csv_import_{day}{suffix}.csv'
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(report[0]))
        w.writeheader(); w.writerows(report)
    (ROOT / f'reports/nash_csv_import_{day}{suffix}_summary.json').write_text(json.dumps(summary, indent=1), encoding='utf-8')
    if a.insert_all:
        cpath = ROOT / f'reports/nash_csv_conflicts_{day}{suffix}.csv'
        with cpath.open('w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['player_id', 'player', 'school', 'old_handle', 'old_tier', 'old_source',
                                              'old_human_confirmed', 'new_handle', 'flag', 'rollback_db'])
            w.writeheader()
            w.writerows(dict(r, rollback_db=a.baseline or '') for r in replaced)
        summary['replaced_handles'] = len(replaced)
        summary['replaced_human_confirmed'] = sum(1 for r in replaced if r['flag'])
        summary['rollback_db'] = a.baseline
        (ROOT / f'reports/nash_csv_import_{day}{suffix}_summary.json').write_text(json.dumps(summary, indent=1), encoding='utf-8')
        print(cpath)
    print(json.dumps(summary, indent=1))
    print(path)


if __name__ == '__main__':
    main()
