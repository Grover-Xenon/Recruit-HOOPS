"""NCAA school registry: exact canonical resolution first, fuzzy choices only."""
from difflib import SequenceMatcher
from urllib.parse import urlsplit

from .handles import normalize
from .storage import read_json, write_json


def build_registry(root):
    index = read_json(root / 'config/school_index.json')
    verified = read_json(root / 'data/verified_rosters.json')
    approved = verified['schools'] if verified.get('academic_year') == index['academic_year'] else {}
    aliases = read_json(root / 'config/espn_school_aliases.json')
    official = {s['name'].casefold(): oid for oid, s in index['institutions'].items()}
    schools = {oid: {**s, 'id': oid, 'aliases': list(s.get('aliases', [])),
               'domains': approved.get(oid, {}).get('domains', [(urlsplit(s['athletics_url']).hostname or '').removeprefix('www.')]),
               'rosters': approved.get(oid, {}).get('rosters', {}),
               'roster_status': approved.get(oid, {}).get('status', 'not-verified')}
               for oid, s in index['institutions'].items()}
    for alias, name in aliases.items():
        oid = official.get(name.casefold())
        if oid:
            schools[oid]['aliases'].append(alias)
    for teams in index['d1_teams'].values():
        for team in teams.values():
            oid = official.get(aliases.get(team['school'], team['school']).casefold()) or team.get('ncaa_org')
            # Reject the old lexical match when multiple official names collapse.
            if oid in schools and schools[oid]['division'] == 1:
                schools[oid]['aliases'].extend([team['school'], team['name'], *team['aliases']])
    # Directory does not include mascots for every D3 school. Explicit reviewed alias.
    for s in schools.values():
        if s['name'] == 'Susquehanna University':
            s['aliases'].append('SU River Hawks')
        s['aliases'] = sorted(set(s['aliases']))
    result = {'academic_year': index['academic_year'], 'schools': schools}
    write_json(root / 'config/schools_all.json', result)
    return result


def school_choices(registry, query):
    key = normalize(query)
    exact = [s for s in registry['schools'].values() if key in {normalize(s['name']), *(normalize(a) for a in s['aliases'])}]
    if exact:
        return exact
    ranked = []
    for s in registry['schools'].values():
        score = max(SequenceMatcher(None, key, normalize(n)).ratio() for n in [s['name'], *s['aliases']])
        if score >= .7:
            ranked.append((score, s))
    return [dict(s, suggested=True) for _, s in sorted(ranked, key=lambda x: (-x[0], x[1]['name']))[:8]]


def resolve_school(registry, query):
    # Resolution is exact-only. Fuzzy work belongs in interactive choices, not each
    # queue row during bulk imports (and never silently assigns a school).
    key = normalize(query)
    cache = registry.get('_exact_index')
    if cache is None:
        cache = {}
        for school in registry['schools'].values():
            for alias in {school['name'], *school['aliases']}:
                cache.setdefault(normalize(alias), {})[school.get('id', school['name'])] = school
        registry['_exact_index'] = cache
    matches = list(cache.get(key, {}).values())
    return matches[0] if len(matches) == 1 else None
