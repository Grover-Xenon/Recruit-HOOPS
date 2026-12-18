"""Merge the master handle CSV into cloud/handles.json, without the PC database.

    python cloud/import_master.py ../work/master-handles.csv            dry run, changes nothing
    python cloud/import_master.py ../work/master-handles.csv --apply    merge it in

Re-run the --apply command as more search batches land in the master; it is
idempotent (a second run over the same master writes a byte-identical file).

The master is every observed player, one row each. Filter on confidence,
never on status (Nash tiers):
  high     content evidence ties account to player+school (posts showing
           player/school/jersey/highlights, team/teammate tags)
           -> code 'l', ready/trusted, counted as found
  medium   strong content similarity, no school tie
           -> code 'r', check-first flagged, ask list, counted as found
  unproven name-only candidate, recorded in possible_handle with its reason
           in match_evidence -> code 'u', listed "(unproven)", NEVER ready,
           NEVER check, NEVER counted in found/coverage (reported as its
           own count); a person must prove it before any DM
  blank    no handle -> ignored (none)
A possible_handle without confidence=unproven is a stale queue guess
(often already rejected) and is never imported.

Placement is the bot's own sheet_match.assign: a row goes to a board player
only when league and name key agree and the school is clearly the same
school. The "seen" boards come from the harvest files next to the master
(espn_byathlete.csv for ESPN ids, ncaa_box_players.csv for NCAA team keys);
without them a row can still land by name under its master school spelling,
which is also added for placed rows, so a board that spells the school the
master's way matches exactly instead of through the check-first fallback.

Nothing already in handles.json is dropped. Merge policy, per key/name:
  same handle   high upgrades sheet/review to ready; medium downgrades
                sheet to check-first but never a bot likely/confirmed entry
  other handle  high replaces a sheet, review, unproven or wrong-marked
                entry (the master supersedes the old sheet; wrong means
                that handle, not that the player has none), medium
                replaces only an unproven or wrong-marked entry (plus a
                sheet entry in names); an unproven candidate replaces
                only a wrong-marked entry and never displaces any other
                existing handle. A bot likely/confirmed entry is kept and
                the conflict is reported, never silently overwritten.
  sweep         a handle the master claims only as unproven is swept to
                'u' wherever it sits ready/sheet/check (human-confirmed
                and wrong-marked entries excepted), so it can never be
                handed out ready or check-first; likewise medium-only
                handles sweep to 'r'. Unproven handles join the ask list.
  corrections   a blank master row whose source_batch ends '-correction'
                and whose evidence reads '@handle blanked: ...' proves
                that handle wrong for that player (e.g. it belongs to a
                same-name player at another school). Its board/name
                entries are wrong-marked 'x' before any sweep, so the
                stale entry can never be handed out -- or swept up to
                ready when the handle is high for its real owner.
"""
import argparse
import csv
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import sheet_match  # noqa: E402
from import_nash_csv import registry  # noqa: E402
from match import compact, name_id, name_key, normalize_division, normalize_gender, prepare  # noqa: E402
from recruit_hoops.handles import clean_handle  # noqa: E402

CODE = {'high': 'l', 'medium': 'r', 'unproven': 'u'}  # ready / check first / unproven candidate
STRENGTH = {'x': -2, 'u': -1, 'r': 0, 's': 1, 'l': 2, 'c': 3}
NEEDED = {'player_name', 'school', 'division', 'gender', 'instagram_handle', 'confidence'}
# Unplaced for one of these reasons means the row's identity is disputed;
# do not sneak it back in under its master school spelling.
NO_SPELLING_WHY = {'another row reaches the same player with a different handle',
                   sheet_match.SAME_NAME, 'two schools fit this player'}


def load_master(path):
    """Tier rows only (confidence high/medium/unproven), normalized, with
    their code. Found = high+medium; unproven is a candidate, not found.
    Its handle is read from possible_handle first, then instagram_handle.
    A handle that fails cleaning stays '' and is reported, never guessed."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        raw = list(csv.DictReader(f))
    missing = NEEDED - set(raw[0] if raw else ())
    if missing:
        raise SystemExit(f'Not a master handle list: no column {", ".join(sorted(missing))}')
    rows, stats = [], Counter(total=len(raw))
    for r in raw:
        confidence = (r.get('confidence') or '').strip().lower()
        stats[f'confidence_{confidence or "blank"}'] += 1
        if confidence not in CODE:
            continue
        raw = (r.get('possible_handle') or '') if confidence == 'unproven' else ''
        handle = clean_handle(raw.strip() or (r.get('instagram_handle') or ''))
        if not handle:
            stats['invalid_handle'] += 1
        rows.append(dict(r, player_name=(r.get('player_name') or '').strip(),
                         school=(r.get('school') or '').strip(),
                         gender=normalize_gender(r.get('gender')),
                         division=normalize_division(r.get('division')),
                         confidence=confidence, handle=handle, code=CODE[confidence]))
    return rows, stats


def load_corrections(path):
    """Blanked-wrong-handle corrections: blank rows from a '-correction'
    source whose evidence names the handle it blanked. Ordinary blank
    rows are not corrections and stay ignored."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        raw = list(csv.DictReader(f))
    out = []
    for r in raw:
        if (r.get('confidence') or '').strip():
            continue
        if not (r.get('source_batch') or '').strip().endswith('-correction'):
            continue
        m = re.search(r'@([A-Za-z0-9._]+)\s+blanked\b', r.get('match_evidence') or '')
        handle = clean_handle(m.group(1)) if m else ''
        if not handle:
            continue
        out.append(dict(player_name=(r.get('player_name') or '').strip(),
                        school=(r.get('school') or '').strip(),
                        gender=normalize_gender(r.get('gender')),
                        division=normalize_division(r.get('division')),
                        confidence='', handle=handle, code='x'))
    return out


def load_seen(espn_path=None, ncaa_path=None):
    """Board players as sheet_match.assign wants them:
    (league, board school spelling, name, player key, game id)."""
    seen = set()
    if espn_path and Path(espn_path).exists():
        with open(espn_path, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                if r.get('espn_id') and r.get('player_name'):
                    seen.add((r['gender'], r['team_short'], r['player_name'],
                              f"{r['gender']}:{r['espn_id'].split('.')[0]}",
                              f"espn-team:{r['espn_team_id']}"))
    if ncaa_path and Path(ncaa_path).exists():
        with open(ncaa_path, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                if r.get('team_id') and r.get('player_name'):
                    seen.add((r['gender'], r['school_short'], r['player_name'],
                              f"{r['gender']}:ncaa:{r['team_id']}:{r['player_name'].lower()}",
                              r['game_id']))
    return seen


def spelling_entries(rows, exclude=()):
    """name_id -> (handle, code) under each row's own master school spelling.
    A name id claimed by two different handles is ambiguous: neither lands."""
    skip = Counter(exclude)
    grouped = defaultdict(list)
    for r in rows:
        if not r['handle'] or not r['gender'] or not r['school']:
            continue
        who = (r['gender'], name_key(r['player_name']), r['school'], r['handle'], r['confidence'])
        if skip[who]:
            skip[who] -= 1
            continue
        grouped[name_id(r['gender'], r['school'], r['player_name'])].append(r)
    entries, ambiguous = {}, []
    for nid, group in grouped.items():
        handles = {r['handle'] for r in group}
        if len(handles) > 1:
            ambiguous.append({'name_id': nid, 'handles': sorted(handles),
                              'players': [f"{r['player_name']}, {r['school']}" for r in group]})
            continue
        code = min((r['code'] for r in group), key=lambda c: STRENGTH[c])  # weakest wins: u < r < l
        entries[nid] = (group[0]['handle'], code)
    return entries, ambiguous


def _merge_into(table, entries, kind, report):
    """Merge (handle, code) entries into a handles/names table in place."""
    for key in sorted(entries):
        handle, code = entries[key]
        old = table.get(key)
        if old is None:
            table[key] = (handle, code)
            report['counts'][f'{kind}_added'] += 1
            continue
        old_handle, old_code = old
        if old_handle.lower() == handle.lower():
            if kind == 'names' and old_code not in ('c', 'x'):
                # Names entries are sheet/master-derived, so the master's
                # current confidence is the code: a later downgrade to
                # medium must land as check-first, not stay ready.
                if old_code != code:
                    table[key] = (handle, code)
                    report['counts'][f'{kind}_code_{old_code}_to_{code}'] += 1
                continue
            if old_code == 'c' or (code in ('r', 'u') and old_code == 'l'):
                # A person/bot already trusts this handle more than the
                # master row does; keep that here, but say so. (The sweep
                # in merge() still demotes a medium-/unproven-only handle,
                # so it is never handed out ready on the master's say-so.)
                report['counts'][f'{kind}_kept_ready_despite_{"medium" if code == "r" else "unproven"}'] += 1
                continue
            if old_code == 'x':
                report['conflicts'].append({'where': kind, 'key': key, 'master': handle,
                                            'master_code': code, 'existing': old_handle,
                                            'existing_code': old_code, 'kept': 'existing'})
                continue
            if old_code != code:
                table[key] = (handle, code)
                report['counts'][f'{kind}_code_{old_code}_to_{code}'] += 1
            continue
        replace = (code == 'l' and old_code in ('s', 'r', 'u', 'x')) or \
                  (code == 'r' and old_code in ('u', 'x')) or \
                  (code == 'u' and old_code == 'x') or \
                  (kind == 'names' and code == 'r' and old_code == 's')
        if replace:
            table[key] = (handle, code)
            report['replaced'].append({'where': kind, 'key': key, 'master': handle,
                                       'master_code': code, 'existing': old_handle,
                                       'existing_code': old_code})
        else:
            report['conflicts'].append({'where': kind, 'key': key, 'master': handle,
                                        'master_code': code, 'existing': old_handle,
                                        'existing_code': old_code, 'kept': 'existing'})


def _sweep(handles, names, high, medium, unproven, report, demote_only=False):
    # Sweep by handle: an old entry under a key/spelling this import did not
    # reach must not contradict the master confidence for that handle. An
    # unproven-only handle never stays ready/sheet/check; a medium-only
    # handle never stays ready/sheet; a high-only handle does not stay
    # sheet/check (but a per-player 'u' entry is never swept up to ready).
    # Human-confirmed and wrong-marked entries and handles the master does
    # not claim are left exactly as they were. demote_only is the pre-merge
    # pass: only the demotions that can unblock a replacement (unproven-only
    # to 'u', medium-only ready to 'r'), so a master medium/high row for a
    # player whose old entry was swept lands in this run instead of only
    # replacing the swept entry on a second run (idempotence). Sheet entries
    # are not pre-swept to 'r'/'l': a medium row still replaces them in names.
    for kind, table in (('handles', handles), ('names', names)):
        for key, (handle, code) in list(table.items()):
            low = handle.lower()
            if code in ('s', 'l', 'r') and low in unproven - medium - high:
                table[key] = (handle, 'u')
                report['counts'][f'{kind}_swept_{code}_to_u_unproven'] += 1
            elif code in ('s', 'l') and low in medium - high and \
                    not (demote_only and code == 's'):
                table[key] = (handle, 'r')
                report['counts'][f'{kind}_swept_{code}_to_r_medium'] += 1
            elif not demote_only and code in ('s', 'r') and \
                    low in high - medium - unproven:
                table[key] = (handle, 'l')
                report['counts'][f'{kind}_swept_{code}_to_l_high'] += 1


def merge(existing, key_entries, name_entries, rows, retired=(), corrections=()):
    """The new compact index plus a report. Existing keys are never dropped.
    corrections is (key_entries, name_entries) of (wrong_handle, 'x') for
    players the master blanked: those entries are wrong-marked first, so
    no sweep can hand the wrong handle out (or upgrade it when the handle
    is high for its real owner). A human-confirmed entry is left alone."""
    index = prepare(existing)
    handles, names = dict(index.handles), dict(index.names)
    report = {'counts': defaultdict(int, handles_before=len(handles), names_before=len(names),
                                     ask_before=len(index.ask)),
              'conflicts': [], 'replaced': [], 'corrections': []}
    corr_keys, corr_names = corrections if corrections else ({}, {})
    for kind, table, entries in (('handles', handles, corr_keys),
                                 ('names', names, corr_names)):
        for key in sorted(entries):
            handle, _code = entries[key]
            old = table.get(key)
            if old is not None and old[0].lower() != handle.lower():
                continue  # entry already carries a different handle; not ours to blank
            if old is not None and old[1] == 'c':
                continue  # human-confirmed; a correction does not override a person
            if old != (handle, 'x'):
                report['corrections'].append({'where': kind, 'key': key, 'handle': handle,
                                              'was': list(old) if old else None})
                report['counts'][f'{kind}_correction_blanked'] += 1
            table[key] = (handle, 'x')
    high = {r['handle'] for r in rows if r['confidence'] == 'high' and r['handle']}
    medium = {r['handle'] for r in rows if r['confidence'] == 'medium' and r['handle']}
    unproven = {r['handle'] for r in rows if r['confidence'] == 'unproven' and r['handle']}
    _sweep(handles, names, high, medium, unproven, report, demote_only=True)
    _merge_into(handles, key_entries, 'handles', report)
    _merge_into(names, name_entries, 'names', report)
    _sweep(handles, names, high, medium, unproven, report)
    # Ask = check/prove before messaging: every medium and unproven handle,
    # plus an old ask handle the master has not since confirmed high. A
    # handle that is high for one player and medium/unproven for another
    # stays on the list.
    ask = medium | unproven | (index.ask - high)
    report['ask_added'] = sorted(ask - index.ask)
    report['ask_removed'] = sorted(index.ask - ask)
    report['retired_overlap'] = sorted({r['handle'] for r in rows if r['handle']} & set(retired))
    report['counts'].update(handles_after=len(handles), names_after=len(names), ask_after=len(ask),
                            handle_codes=dict(Counter(c for _h, c in handles.values())),
                            name_codes=dict(Counter(c for _h, c in names.values())))
    out = compact({'handles': dict(sorted(handles.items())),
                   'names': dict(sorted(names.items())),
                   'contacted': index.raw_contacted, 'ask': sorted(ask)})
    assert len(out['handles']) >= len(index.handles), 'merge dropped a handle key'
    return out, report


def import_master(master_path, existing, espn_seen=None, ncaa_seen=None,
                  aliases=None, retired=()):
    rows, stats = load_master(master_path)
    found_rows = sum(r['confidence'] in ('high', 'medium') for r in rows)
    if found_rows < 100:
        raise SystemExit(f'Only {found_rows} found (high+medium) rows in {master_path}; '
                         'it looks cut short (master still being rebuilt?), refusing.')
    seen = load_seen(espn_seen, ncaa_seen)
    placed = sheet_match.assign(rows, list(seen), sheet_match.school_rule(registry()),
                                aliases or {})
    exclude = [(u['gender'], name_key(u['player_name']), u['school'], u['handle'], u['confidence'])
               for u in placed.unplaced if u['why'] in NO_SPELLING_WHY]
    spelling, ambiguous = spelling_entries(rows, exclude)
    name_entries = dict(placed.by_name_entries)
    spelling_conflicts = []
    for nid, entry in spelling.items():
        old = name_entries.get(nid)
        if old is None:
            name_entries[nid] = entry
        elif old[0].lower() != entry[0].lower():
            spelling_conflicts.append({'name_id': nid, 'board': old[0], 'spelling': entry[0]})
        elif STRENGTH[entry[1]] < STRENGTH[old[1]]:
            name_entries[nid] = entry  # weakest code wins (u < r < l)
    # Blanked-wrong-handle corrections place like tier rows (same board
    # identity rules), plus the master-spelling name entry, so the stale
    # entry is wrong-marked wherever the bot could reach it.
    correction_rows = load_corrections(master_path)
    corr_placed = sheet_match.assign(correction_rows, list(seen),
                                     sheet_match.school_rule(registry()), aliases or {})
    corr_names = dict(corr_placed.by_name_entries)
    for r in correction_rows:
        if r['gender'] and r['school']:
            corr_names.setdefault(name_id(r['gender'], r['school'], r['player_name']),
                                  (r['handle'], 'x'))
    out, report = merge(existing, placed.by_key_entries, name_entries, rows, retired,
                        corrections=(corr_placed.by_key_entries, corr_names))
    report['correction_rows'] = [{'player_name': r['player_name'], 'school': r['school'],
                                  'gender': r['gender'], 'handle': r['handle']}
                                 for r in correction_rows]
    report['counts'].update(stats)
    report['counts']['correction_rows'] = len(correction_rows)
    report['counts'].update(seen_board_players=len(seen),
                            found_rows=found_rows,
                            unproven_rows=len(rows) - found_rows,
                            placed_rows=len(rows) - len(placed.unplaced),
                            placed_found_rows=found_rows - sum(
                                u['confidence'] in ('high', 'medium') for u in placed.unplaced),
                            placed_unproven_rows=(len(rows) - found_rows) - sum(
                                u['confidence'] == 'unproven' for u in placed.unplaced),
                            unplaced_rows=len(placed.unplaced),
                            by_key_entries=len(placed.by_key_entries),
                            by_name_board_entries=len(placed.by_name_entries),
                            spelling_entries=len(spelling),
                            name_entries_total=len(name_entries))
    report['unplaced'] = [{k: u.get(k) for k in
                           ('player_name', 'school', 'division', 'gender', 'confidence', 'handle', 'why')}
                          for u in placed.unplaced]
    report['invalid'] = [{'player_name': r['player_name'], 'school': r['school'],
                          'division': r['division'], 'gender': r['gender'],
                          'instagram_handle': r.get('instagram_handle'), 'confidence': r['confidence']}
                         for r in rows if not r['handle']]
    report['ambiguous_spelling'] = ambiguous
    report['spelling_conflicts'] = spelling_conflicts
    report['counts'] = dict(report['counts'])
    return out, report


def main(argv=None):
    work = ROOT.parent / 'work'
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('master', type=Path)
    parser.add_argument('--index', type=Path, default=HERE / 'handles.json')
    parser.add_argument('--espn-seen', type=Path, default=work / 'espn_byathlete.csv')
    parser.add_argument('--ncaa-seen', type=Path, default=work / 'ncaa_box_players.csv')
    parser.add_argument('--apply', action='store_true', help='write the merged index (default: dry run)')
    parser.add_argument('--report-json', type=Path, help='also write the full report here')
    args = parser.parse_args(argv)

    existing = json.loads(args.index.read_text(encoding='utf-8'))
    aliases = json.loads((HERE / 'school_aliases.json').read_text(encoding='utf-8'))
    retired = sheet_match.load_retired()
    out, report = import_master(args.master, existing, args.espn_seen, args.ncaa_seen,
                                aliases, retired)
    counts = report['counts']
    print(f"master {counts['total']} rows: {counts.get('confidence_high', 0)} high, "
          f"{counts.get('confidence_medium', 0)} medium (found {counts['found_rows']}), "
          f"{counts.get('confidence_unproven', 0)} unproven (not found), "
          f"{counts.get('confidence_blank', 0)} blank, {counts.get('invalid_handle', 0)} invalid handle")
    print(f"placed {counts['placed_rows']} rows on boards ({counts['seen_board_players']} seen), "
          f"{counts['unplaced_rows']} unplaced; {counts['by_key_entries']} by-key and "
          f"{counts['name_entries_total']} by-name entries "
          f"({counts['by_name_board_entries']} board spellings + {counts['spelling_entries']} master spellings)")
    print(f"handles {counts['handles_before']} -> {counts['handles_after']} {counts['handle_codes']}; "
          f"names {counts['names_before']} -> {counts['names_after']} {counts['name_codes']}; "
          f"ask {counts['ask_before']} -> {counts['ask_after']}")
    for label, items in (('corrections blanked', report['corrections']),
                         ('replaced', report['replaced']), ('conflicts kept existing', report['conflicts']),
                         ('unplaced', report['unplaced']), ('invalid', report['invalid'])):
        print(f'{label}: {len(items)}')
        for item in items[:20]:
            print(' ', item)
        if len(items) > 20:
            print(f'  ... and {len(items) - 20} more')
    if report['retired_overlap']:
        print('master handles on the retired list (kept, master is newer):', report['retired_overlap'])
    if args.report_json:
        args.report_json.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding='utf-8')
        print('report:', args.report_json)
    if not args.apply:
        print('dry run: nothing written; add --apply to merge into', args.index)
        return 0
    text = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    fd, tmp = tempfile.mkstemp(dir=args.index.parent, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, args.index)
    print(f'wrote {args.index} ({len(text.encode("utf-8"))} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
