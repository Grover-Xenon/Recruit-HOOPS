"""Coverage report and missing-handle queue export. No network, no database:
reads only the files in this package, so it runs anywhere Python does.

    python cloud/coverage.py                      how much of the sheet is placed, what is missing
    python cloud/coverage.py --sheet ../work/master-handles.csv
                                                  the same for the master list
    python cloud/coverage.py --json               the same, machine-readable
    python cloud/coverage.py --queue lists/1-fill-first-last-night.csv --out reports/queue.csv
                                                  the missing queue, deduped, most-listed first

The live missing queue from the PC database is cloud/missing_list.py; this
exports from a list file already in hand. Filter on confidence, never status.
Tiers: high=ready, medium=check-first (both counted found), unproven=name-only
candidate in possible_handle (listed "(unproven)", reported separately, NEVER
counted in found/coverage), blank=none.
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from match import name_key, normalize_division, normalize_gender, prepare  # noqa: E402


def read_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def coverage(sheet_path=ROOT / 'data/nash_handles.csv', index_path=HERE / 'handles.json',
             list_paths=(ROOT / 'lists/1-fill-first-last-night.csv',
                         ROOT / 'lists/2-fill-next-whole-season.csv')):
    rows = read_csv(sheet_path)
    index = prepare(json.loads(Path(index_path).read_text(encoding='utf-8')))
    placed = {(league, name) for league, name in index.by_name_only}
    by_group, totals = {}, Counter()
    for row in rows:
        group = by_group.setdefault(
            (normalize_division(row.get('division')), normalize_gender(row.get('gender'))), Counter())
        confidence = (row.get('confidence') or '').strip().lower()
        handle = (row.get('instagram_handle') or '').strip()
        candidate = (row.get('possible_handle') or '').strip() or handle
        group['rows'] += 1
        if confidence == 'unproven' and candidate:
            group['unproven'] += 1  # candidate only: NOT found, NOT blank
        elif not handle:
            group['blank'] += 1
        elif confidence == 'medium':
            group['medium_check_first'] += 1
        elif confidence == 'high':
            group['high'] += 1
        else:
            group['other_confidence'] += 1
        if (normalize_gender(row.get('gender')), name_key(row.get('player_name') or '')) in placed:
            if confidence in ('high', 'medium') and handle:
                group['placed_in_names_index'] += 1
            elif confidence == 'unproven' and candidate:
                group['unproven_placed_in_names_index'] += 1
    for counts in by_group.values():
        counts['found'] = counts['high'] + counts['medium_check_first']  # unproven excluded
        totals.update(counts)
    queues = {}
    for path in list_paths:
        if not Path(path).exists():
            continue
        queue = read_csv(path)
        queues[Path(path).name] = {
            'rows': len(queue),
            'schools': len({r.get('school') for r in queue}),
            'listed_3_or_more_times': sum(int(r.get('times_listed') or 0) >= 3 for r in queue),
            'with_unchecked_guess': sum(bool((r.get('possible_handle') or '').strip()) for r in queue),
            'by_division_gender': dict(sorted(Counter(
                f"D{normalize_division(r.get('division'))} {normalize_gender(r.get('gender'))}"
                for r in queue).items())),
        }
    return {
        'sheet': {'rows': len(rows), 'totals': dict(totals),
                  'by_division_gender': {f'D{d} {g}': dict(c) for (d, g), c in sorted(by_group.items())}},
        'index': {'handle_keys': len(index.handles), 'name_entries': len(index.names),
                  'codes': dict(Counter(code for _h, code in index.handles.values())),
                  'name_codes': dict(Counter(code for _h, code in index.names.values())),
                  'unproven_handle_keys': sum(c == 'u' for _h, c in index.handles.values()),
                  'unproven_name_entries': sum(c == 'u' for _h, c in index.names.values()),
                  'bytes': Path(index_path).stat().st_size},
        'queues': queues,
    }


def export_queue(in_path, out_path):
    """Dedupe a missing list by player and sort most-listed first. Returns rows written."""
    rows = read_csv(in_path)
    if not rows:
        raise SystemExit(f'No rows in {in_path}')
    best = {}
    for row in rows:
        who = (name_key(row.get('player_name') or ''), (row.get('school') or '').strip(),
               normalize_division(row.get('division')), normalize_gender(row.get('gender')))
        times = int(row.get('times_listed') or 0)
        if who not in best or times > int(best[who].get('times_listed') or 0):
            best[who] = row
    queue = sorted(best.values(),
                   key=lambda r: (-int(r.get('times_listed') or 0),
                                  -float(r.get('ppg') or 0), r.get('player_name') or ''))
    out_path = Path(out_path)
    if out_path.resolve() == Path(in_path).resolve():
        raise SystemExit('Refusing to overwrite the input list')
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(queue)
    return len(queue)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--json', action='store_true', help='machine-readable report')
    parser.add_argument('--sheet', type=Path, default=ROOT / 'data/nash_handles.csv',
                        help='handle list to report on (default: the v3 sheet)')
    parser.add_argument('--index', type=Path, default=HERE / 'handles.json')
    parser.add_argument('--queue', type=Path, help='missing list CSV to dedupe and sort')
    parser.add_argument('--out', type=Path, help='where --queue writes')
    args = parser.parse_args(argv)
    if args.queue:
        if not args.out:
            parser.error('--queue needs --out')
        print(f'{export_queue(args.queue, args.out)} players -> {args.out}')
        return 0
    report = coverage(args.sheet, args.index)
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
        return 0
    sheet = report['sheet']
    print(f"Sheet: {sheet['rows']} rows")
    for group, counts in sheet['by_division_gender'].items():
        print(f"  {group}: {counts.get('rows', 0)} rows, {counts.get('high', 0)} high, "
              f"{counts.get('medium_check_first', 0)} medium (check first), "
              f"found {counts.get('found', 0)}, {counts.get('unproven', 0)} unproven (not found), "
              f"{counts.get('blank', 0)} blank, "
              f"{counts.get('placed_in_names_index', 0)} placed in the names index")
    index = report['index']
    print(f"Index: {index['handle_keys']} handle keys {index['codes']}, "
          f"{index['name_entries']} name entries, {index['bytes']} bytes")
    for name, queue in report['queues'].items():
        print(f"Queue {name}: {queue['rows']} players at {queue['schools']} schools, "
              f"{queue['listed_3_or_more_times']} listed 3+ times, "
              f"{queue['with_unchecked_guess']} with an unchecked guess {queue['by_division_gender']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
