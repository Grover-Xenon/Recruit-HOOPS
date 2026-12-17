"""Name-only D1-D3 finder. Identity choices first; harvested links before network."""
import json
import time
from dataclasses import asdict
from types import SimpleNamespace
from urllib.parse import urlsplit, urljoin

from .handles import Evidence, HandleFinder, bio_evidence, rank, manual_lookup, roster_key, Document, public_profile_url
from .instagram_source import InstagramSource, assess
from .players import Players
from .polite import PoliteHTTP
from .registry import build_registry, school_choices, resolve_school
from .rosters import roster_players, non_player_bio
from .http import FetchError
from .storage import read_json


def tier_result(result, official_domains=()):
    result = dict(result)
    result['tier'] = 'needs review'
    if not result.get('handle') or result.get('status') == 'ambiguous':
        return result
    best = next((c for c in result.get('candidates', []) if c['handle'] == result['handle']), {})
    evidence = best.get('evidence', [])
    hosts = {(urlsplit(e.get('source', '')).hostname or '').removeprefix('www.') for e in evidence if e.get('score', 0) >= 70} - {''}
    sources = {'official-school' if host in official_domains else '.'.join(host.split('.')[-2:]) for host in hosts}
    official_bio = any((urlsplit(e.get('source', '')).hostname or '').removeprefix('www.') in official_domains
                       and e.get('score', 0) >= 95 for e in evidence)
    if official_bio or len(sources) >= 2:
        result['tier'] = 'confirmed'
    elif any(e.get('score', 0) >= 70 and e.get('source') for e in evidence):
        result['tier'] = 'likely'
    return result


class Finder:
    def __init__(self, root, seconds=40, meta=None):
        self.root = root
        path = root / 'config/schools_all.json'
        self.registry = read_json(path) if path.exists() else build_registry(root)
        self.players = Players(root / 'data/players.sqlite3')
        self.http = PoliteHTTP(root / 'data/public_pages', deadline=time.time() + seconds)
        self.meta = meta if meta is not None else InstagramSource(root / 'data/instagram_public')

    def close(self):
        self.http.close()

    def search(self, name, school='', league='', refresh=False, player_id=''):
        if not isinstance(name, str) or not 2 <= len(name.strip()) <= 120:
            raise ValueError('Enter a player name')
        if league not in ('', 'M', 'W'):
            raise ValueError('League must be M or W')
        with self.players.connect() as db:
            db.execute('INSERT INTO searches(name,school,league,searched) VALUES(?,?,?,?)',
                       (name,school,league,time.time()))
        selected = resolve_school(self.registry, school) if school else None
        if school and not selected:
            return {'status': 'school_choices', 'schools': school_choices(self.registry, school),
                    'note': 'Unresolved or not NCAA D1-D3; no division inferred from opponent.'}
        if player_id:
            player = self.players.get(player_id)
            if not player:
                raise ValueError('Unknown player')
            return self.lookup(player, refresh)
        matches = self.players.search(name, selected['name'] if selected else '', league)
        if not matches and selected:
            errors = []
            for gender, url in selected['rosters'].items():
                if league and gender != league:
                    continue
                try:
                    page = self.http.get(url)
                    for p in roster_players(page.text, page.url):
                        self.players.upsert({**p, 'school': selected['name'], 'division': selected['division'],
                                            'league': gender, 'roster_url': url})
                except FetchError as exc:
                    errors.append({'source': url, 'error': str(exc)})
                    continue
            matches = self.players.search(name, selected['name'], league)
            if not matches and errors:
                return {'status': 'sources_unavailable', 'matches': [], 'errors': errors,
                        'note': 'The school could not be fully checked; this is not evidence the player is absent.'}
        # Only a complete exact normalized name may auto-select. Nicknames require a choice.
        exact = [p for p in matches if roster_key(p['name']) == roster_key(name)]
        if len(exact) == 1:
            return self.lookup(exact[0], refresh)
        return {'status': 'choose_player' if matches else 'not_in_index', 'matches': matches,
                'note': 'Name-only searches cover indexed rosters; run prefill_players.py to extend coverage.',
                'instagram_status': 'connected' if self.meta.connected else 'Instagram API not connected'}

    def lookup(self, player, refresh=False):
        if non_player_bio(player.get('bio_url')):
            return {**player, 'status':'not_a_player', 'handle':'', 'tier':'needs review',
                    'note':'Historical staff profile retained but excluded from player lookup.'}
        school = resolve_school(self.registry, player['school']) or {}
        domains = school.get('domains', [])
        overrides = {manual_lookup(self.root / 'data/handles_manual.csv', player['name'], alias)
                     for alias in {player['school'], *school.get('aliases', [])}} - {''}
        manual = next(iter(overrides)) if len(overrides) == 1 else ''
        if len(overrides) > 1:
            return {**player, 'status':'conflicting_human_overrides', 'handle':'', 'tier':'needs review',
                    'alternates':sorted(overrides)}
        if manual and not refresh:
            return {**player, 'status': 'human_override', 'handle': manual, 'tier': 'needs review',
                    'note': 'Human override retained; not independent verification.'}
        if not refresh and player['last_checked'] + 7 * 86400 > time.time():
            cached = {**player, **json.loads(player['result']), 'cached': True}
            if cached.get('tier') == 'wrong':
                cached.update(rejected_handle=cached.get('handle', ''), handle='', status='rejected_wrong_handle')
            return cached
        if refresh:
            # Recheck identity instead of reusing the seven-day player result;
            # evidence fetched in the last hour is still current. Reusing it
            # avoids fetching a whole roster once for each sampled athlete.
            self.http.ttl = min(self.http.ttl, 3600)
        evidence, errors = [], []
        roster = player.get('roster_url') or school.get('rosters', {}).get(player['league'])
        hf = HandleFinder(self.http, self.root / 'data/handles_v2.json')
        hit = hf.harvested().get(roster, {}).get(roster_key(player['name']))
        if hit and not refresh:
            evidence.append(Evidence(hit['handle'], roster, 'Official roster named athlete link', 90, player['name']))
        # Refresh always fetches current public evidence, bypassing the historical handle cache.
        if roster and (refresh or not evidence or not player.get('bio_url')):
            try:
                page = self.http.get(roster)
                from .rosters import extract_handles
                current = extract_handles(page.text).get(roster_key(player['name']))
                if current:
                    evidence.append(Evidence(current[1], page.url, 'Official roster named athlete link', 90, current[0]))
                matches = [p for p in roster_players(page.text, page.url) if roster_key(p['name']) == roster_key(player['name'])]
                if len(matches) == 1:
                    player = {**player, **matches[0]}
                    self.players.upsert(player)
            except FetchError as exc:
                errors.append(str(exc))
        if player.get('bio_url'):
            try:
                page = self.http.get(player['bio_url'])
                host = (urlsplit(page.url).hostname or '').removeprefix('www.')
                evidence.extend(bio_evidence(page.text, page.url, player['name'], host in domains, player['school']))
                # Follow only profile links published by the school; never guess a slug or use /search.
                for a in Document(page.text).root.walk():
                    target = urljoin(page.url, a.attrs.get('href', ''))
                    if a.tag == 'a' and urlsplit(target).hostname in {'opendorse.com', 'www.opendorse.com'} and '/search' not in target:
                        profile = self.http.get(target)
                        evidence.extend(bio_evidence(profile.text, profile.url, player['name'], school=player['school']))
                        break
            except FetchError as exc:
                errors.append(str(exc))
        result = tier_result(rank(evidence), domains)
        if not evidence:
            errors.append('Public search engines previously blocked scripted queries; no block evasion or automatic paid fallback.')
            if errors:
                result['status'] = 'sources_unavailable' if len(errors) > 1 else 'not_found_in_available_sources'
        result['instagram_status'] = 'connected' if self.meta.connected else 'Instagram API not connected'
        if result['handle'] and self.meta.connected:
            assessment, matches = assess(self.meta.profile(result['handle']), player)
            result['instagram_assessment'] = assessment
            if assessment == 'wrong':
                result['tier'], result['handle'] = 'wrong', ''
            elif assessment in {'match', 'name_match'}:
                evidence.append(Evidence(result['handle'], 'https://www.instagram.com/' + result['handle'] + '/',
                                         'Official Business Discovery: ' + ', '.join(matches), 80, player['name']))
                result = {**result, **tier_result(rank(evidence), domains)}
        result.update(checked_at=time.time(), errors=errors, alternates=[c['handle'] for c in result['candidates'][1:]])
        if manual:
            result['human_override'] = manual
            result['override_conflict'] = result.get('handle') != manual or result['tier'] != 'confirmed'
        self.players.save_result(player['id'], result)
        return {**self.players.get(player['id']), **result}
