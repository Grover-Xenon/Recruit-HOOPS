"""Who makes the report. Nothing else limits the list: no season average, no minimum points.

Every final gives its top scorers, plus anyone with a big number in another column.
To widen or narrow the report, change the numbers here and rebuild (cloud/build_bundle.py).
"""
TOP_SCORERS = 5
BIG_NUMBERS = (('reb', 10, 'rebounds'), ('ast', 7, 'assists'), ('stl', 4, 'steals'), ('blk', 4, 'blocks'))


def big_numbers(player):
    """'12 rebounds and 4 blocks', or '' for a quiet line."""
    return ' and '.join(f'{getattr(player, stat)} {word}' for stat, least, word in BIG_NUMBERS if getattr(player, stat) >= least)


def picks(players):
    """[(player, why)] for one game, highest scorers first. why is '' for a top scorer, else the big number."""
    order = sorted(players, key=lambda p: (-p.pts, -p.efficiency, -p.minutes, p.name, str(p.id)))
    top = [p for p in order[:TOP_SCORERS] if p.pts > 0]
    return [(p, '') for p in top] + [(p, why) for p in order[len(top):] if (why := big_numbers(p))]


def rule():
    """The same rule in words, for the page."""
    words = [f'{least} {word}' for _, least, word in BIG_NUMBERS]
    return {'top': TOP_SCORERS, 'big': ', '.join(words[:-1]) + ' or ' + words[-1]}
