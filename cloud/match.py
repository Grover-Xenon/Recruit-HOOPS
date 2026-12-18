"""Name matching shared by the PC (building the handle index) and the cloud runner (using it).
Standard library only: this file is copied to a machine that has nothing else of ours.

Matching is O(1) per player after prepare(): build the prepared index once per
run (run_cloud, missing_list and new_list do), then find() is three dict
lookups. find() also accepts a raw handles.json dict and prepares it on the
spot, which is fine for one-off lookups and tests.

Tier codes (find() returns (handle, code); the code IS the tier):
  c  human-confirmed          -> ready
  l  high / likely            -> ready (trusted)
  s  from Nash's spreadsheet  -> ready (sheet)
  r  medium / needs review    -> check first, never ready
  u  unproven candidate       -> listed "(unproven)", never ready, never
                                 check, never counted as found; a person
                                 must prove it before any DM
  x  wrong for this player    -> shown as no handle
"""
import re
import unicodedata
from functools import lru_cache

SUFFIXES = frozenset(('jr', 'sr', 'ii', 'iii', 'iv', 'v'))
# Weakest first. Used so a fallback never upgrades a tier: an unproven
# candidate stays 'u' even when it surfaces by name alone.
CODE_STRENGTH = {'x': -2, 'u': -1, 'r': 0, 's': 1, 'l': 2, 'c': 3}
TIER_NAME = {'c': 'confirmed', 'l': 'high', 's': 'sheet', 'r': 'medium',
             'u': 'unproven', 'x': 'wrong', '': 'none'}


def tier_name(code):
    return TIER_NAME.get(code, 'none')
_NON_LETTER = re.compile(r'[^a-z]')
_NON_ALNUM = re.compile(r'[^a-z0-9]')
# Letters NFKD does not decompose; without these 'Søren' folds to 'sren' and
# never matches a board that spells it 'Soren'.
_TRANSLITERATE = str.maketrans({
    'ø': 'o', 'Ø': 'o', 'ł': 'l', 'Ł': 'l', 'đ': 'd', 'Đ': 'd', 'ð': 'd', 'Ð': 'd',
    'þ': 'th', 'Þ': 'th', 'ß': 'ss', 'æ': 'ae', 'Æ': 'ae', 'œ': 'oe', 'Œ': 'oe',
    'ı': 'i', 'ŋ': 'n', 'ħ': 'h', 'Ħ': 'h', 'ŧ': 't', 'Ŧ': 't',
})


def _repair_mojibake(text):
    """'AcuÃ±a' (UTF-8 read as cp1252, seen in the real lists) back to 'Acuña'."""
    if 'Ã' in text or 'Â' in text:
        for encoding in ('cp1252', 'latin-1'):
            try:
                return text.encode(encoding).decode('utf-8')
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return text


def fold(text):
    """Accents gone, lower case, no apostrophes or full stops."""
    text = _repair_mojibake(text or '').translate(_TRANSLITERATE)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return text.replace("'", '').replace('’', '').replace('.', '')


@lru_cache(maxsize=None)
def name_key(name):
    """'Hoban, Siena' and 'Siena Hoban' agree.

    A suffix word (Jr/Sr/II/III/IV/V) is dropped unless it is the first word:
    'JR Smith', 'IV Pettit' and 'V. J. Edgecombe' keep theirs (it is their
    name, not a suffix), while 'IV Pettit Jr.', 'John Smith Jr.' and
    'Anthony V. Jones' drop the later one. Dropping never leaves fewer than
    two words, so 'James Jr.' stays distinct from 'James'.
    """
    parts = [p.strip() for p in fold(name).split(',')]
    parts = [p for p in parts if p and p not in SUFFIXES]
    if len(parts) > 1:
        parts = [parts[1], parts[0], *parts[2:]]
    words = ' '.join(parts).split()
    kept = [w for i, w in enumerate(words) if i == 0 or w not in SUFFIXES]
    return _NON_LETTER.sub('', ''.join(kept if len(kept) >= 2 else words))


def suffix_token(name):
    """The Jr/Sr/II... a name carries, or '': 'John Smith Jr.' -> 'jr', 'IV Pettit' -> ''.
    Tells same-name teammates apart where name_key deliberately merges them."""
    parts = [p.strip() for p in fold(name).split(',')]
    for part in parts[1:]:
        if part in SUFFIXES:
            return part
    words = ' '.join(parts).split()
    return words[-1] if len(words) >= 2 and words[-1] in SUFFIXES else ''


def school_key(school):
    """The board's own school spelling, letters and digits only: 'Maryville (MO)' -> 'maryvillemo'."""
    return _NON_ALNUM.sub('', fold(school))


def name_id(league, school, name):
    """'M|maryvillemo|raynardhorry'."""
    return f'{league}|{school_key(school)}|{name_key(name)}'


def normalize_gender(value):
    """'M'/'W' from M, W, Men, Women, Male, Female, F; '' for anything else."""
    text = str(value or '').strip().lower()
    if text in ('m', 'men', 'male', 'mens', "men's"):
        return 'M'
    if text in ('w', 'women', 'female', 'f', 'womens', "women's"):
        return 'W'
    return ''


def normalize_division(value):
    """'1'/'2'/'3' from 1, 'D1', 'Division 1', 1.0; '' for anything else."""
    text = str(value or '').strip().lower().removeprefix('division').strip().removeprefix('d').strip()
    if text.endswith('.0'):
        text = text[:-2]
    return text if text in ('1', '2', '3') else ''


def _entry(value, default_code):
    """One index entry as (handle, code), or None when it is malformed.

    Compact form is a bare handle string (the default code: 'l' in handles,
    's' in names); the long form is [handle, code]. Anything else is ignored
    rather than guessed at: a bare string used to be read as its first two
    characters, and a one-item list crashed the unpack in day_data.
    """
    if isinstance(value, str):
        return (value, default_code) if value else None
    if isinstance(value, (list, tuple)) and value and isinstance(value[0], str) and value[0]:
        code = value[1] if len(value) > 1 and isinstance(value[1], str) and value[1] else default_code
        return value[0], code
    return None


class Prepared(dict):
    """handles.json with its lookup indexes built: by player key, by
    league|school|name, by handle, and by league+name for the fallback."""


def prepare(index):
    """Build the O(1) indexes for a raw handles.json dict. Idempotent."""
    if isinstance(index, Prepared):
        return index
    index = index or {}
    out = Prepared()
    out.handles = {k: e for k, v in (index.get('handles') or {}).items() if (e := _entry(v, 'l'))}
    out.names = {k: e for k, v in (index.get('names') or {}).items() if (e := _entry(v, 's'))}
    out.by_handle = {}
    for key, (handle, _code) in out.handles.items():
        out.by_handle.setdefault(handle.lower(), set()).add(key)
    out.by_name_only = {}
    for key, entry in out.names.items():
        parts = key.split('|')
        if len(parts) == 3:
            out.by_name_only.setdefault((parts[0], parts[2]), set()).add((parts[1], entry))
    # contacted holds player keys (case matters) and handles (it does not).
    out.raw_contacted = [c for c in index.get('contacted') or [] if isinstance(c, str)]
    out.contacted = set(out.raw_contacted) | {c.lower() for c in out.raw_contacted}
    out.ask = {c.lower() for c in index.get('ask') or [] if isinstance(c, str)}
    out.update(handles=out.handles, names=out.names,
               contacted=list(out.raw_contacted), ask=sorted(out.ask))
    return out


def compact(index):
    """The smallest handles.json that prepare() reads back identically:
    bare handle strings where the code is the default, no empty lists."""
    prepared = prepare(index)
    out = {
        'handles': {k: h if c == 'l' else [h, c] for k, (h, c) in prepared.handles.items()},
        'names': {k: h if c == 's' else [h, c] for k, (h, c) in prepared.names.items()},
    }
    if prepared.raw_contacted:
        out['contacted'] = sorted(set(prepared.raw_contacted))
    if prepared.ask:
        out['ask'] = sorted(prepared.ask)
    return out


def _school_overlap(school, spellings):
    """True when a board school spelling and a known spelling share a real
    word: 'Maryville' against 'maryvillemo', 'Dartmouth' against
    'umassdartmouth'. Short tokens ('st', 'mo') prove nothing."""
    board = school_key(school)
    tokens = [t for t in _NON_ALNUM.split(fold(school)) if len(t) >= 4]
    return any(token in spelling or spelling in board
               for spelling in spellings for token in tokens)


def find(index, player):
    """(handle, code) for this player, else ('', '').

    By player key first, then by league, school spelling and name. When the
    school spelling is one the index has never seen, a name that is unique
    for the league in the index and whose known school spelling shares a
    word with this school still surfaces, but only as 'r' (check first):
    a new spelling must not hide a player, and must not hand out a handle
    as ready on a name alone. An unproven candidate ('u') stays 'u' on
    every path: surfacing by name alone must not upgrade it to check.
    """
    index = prepare(index)
    key = str(getattr(player, 'key', '') or '')
    hit = index.handles.get(key)
    if hit:
        return hit
    hit = index.names.get(name_id(player.league, player.school, player.name))
    if not hit:
        candidates = index.by_name_only.get((player.league, name_key(player.name)), set())
        handles = {entry[0].lower() for _spelling, entry in candidates}
        if len(handles) == 1 and _school_overlap(player.school, {s for s, _e in candidates}):
            handle = next(iter(candidates))[1][0]
            weakest = min((entry[1] for _spelling, entry in candidates),
                          key=lambda c: CODE_STRENGTH.get(c, 0))
            return handle, 'u' if weakest == 'u' else 'x' if weakest == 'x' else 'r'
        return ('', '')
    # Two ESPN numbers are two people until someone checks, so a handle already
    # on another number needs a look.
    number = key.split(':', 1)[1] if ':' in key else ''
    def other_number(other):
        return (other != key and other.startswith(player.league + ':')
                and ':' in other and other.split(':', 1)[1].isdigit())
    if hit[1] in ('u', 'x'):
        return hit  # already weaker than check-first; never upgrade to 'r'
    if number.isdigit() and any(other_number(o) for o in index.by_handle.get(hit[0].lower(), ())):
        return hit[0], 'r'
    return hit
