"""Optional read-only Business Discovery. No OAuth, login, messages or private API."""
import os
import re
import time
import threading

import requests

from .handles import clean_handle, name_matches, normalize
from .storage import read_json, write_json


class InstagramSource:
    def __init__(self, folder, budget=20, ttl=86400, session=None):
        self.folder, self.budget, self.ttl = folder, budget, ttl
        self.session = session or requests.Session()
        self.used, self.stopped = 0, False
        self._lock = threading.Lock()

    @property
    def connected(self):
        return bool(os.environ.get('RHM_DISCOVERY_ACCESS_TOKEN') and os.environ.get('RHM_DISCOVERY_IG_ID'))

    def profile(self, handle):
        with self._lock:
            return self._profile(handle)

    def _profile(self, handle):
        handle = clean_handle(handle)
        if not handle:
            return {'status': 'invalid_handle'}
        if not self.connected:
            return {'status': 'Instagram API not connected'}
        cooldown = self.folder / 'cooldown.json'
        if cooldown.exists() and read_json(cooldown).get('until',0) > time.time():
            return {'status': 'API budget/cooldown'}
        path = self.folder / (handle + '.json')
        if path.exists():
            saved = read_json(path)
            if saved.get('checked_at', 0) + self.ttl > time.time():
                return saved
        if self.stopped or self.used >= self.budget:
            return {'status': 'API budget/cooldown'}
        account = os.environ.get('RHM_DISCOVERY_IG_ID', '')
        if not account.isdigit():
            return {'status': 'Invalid discovery account ID'}
        self.used += 1
        fields = 'business_discovery.username(' + handle + '){username,name,biography,followers_count,media_count,media.limit(12){caption,permalink}}'
        try:
            r = self.session.get('https://graph.facebook.com/v27.0/' + account,
                params={'fields': fields}, headers={'Authorization': 'Bearer ' + os.environ['RHM_DISCOVERY_ACCESS_TOKEN']},
                timeout=12, allow_redirects=False)
            payload = r.json()
            if r.status_code != 200 or 'error' in payload:
                code = payload.get('error', {}).get('code')
                if r.status_code == 429 or code in (4, 17, 32, 190, 613):
                    self.stopped = True
                    write_json(cooldown, {'until': time.time() + 900})
                # Never persist raw errors, URLs, headers, tokens or redirects.
                return {'status': 'not available', 'error_code': code}
            raw = payload.get('business_discovery', {})
            if not raw:
                return {'status': 'not available'}
            data = {k: raw[k] for k in ('username', 'name', 'biography', 'followers_count', 'media_count') if k in raw}
            data['media'] = [{'caption': p.get('caption', ''), 'permalink': p.get('permalink', '')}
                             for p in raw.get('media', {}).get('data', [])[:12]]
            result = {'status': 'available', 'profile': data, 'checked_at': time.time()}
            write_json(path, result)
            return result
        except (requests.RequestException, ValueError, TypeError):
            return {'status': 'API unavailable'}


def assess(profile, player):
    if profile.get('status') != 'available':
        return 'unavailable', []  # Personal/age-gated/unavailable is NOT a mismatch.
    p = profile['profile']
    text = p.get('name', '') + ' ' + p.get('biography', '')
    if re.search(r'\b(?:fan page|fanpage|parody|official team account)\b', text, re.I):
        return 'wrong', ['Explicit fan/team/parody account']
    matches = []
    if name_matches(player['name'], text):
        matches.append('name')
    for field in ('school', 'hometown', 'high_school', 'class_year'):
        if player.get(field) and normalize(str(player[field])) in normalize(text):
            matches.append(field)
    if player.get('number') and re.search(r'#' + re.escape(str(player['number'])) + r'\b', text):
        matches.append('number')
    if 'name' in matches:
        return ('match' if len(matches) >= 2 else 'name_match'), matches
    # A full, conflicting personal name is evidence of a different person;
    # an abbreviation, emoji or blank display name is merely inconclusive.
    other = p.get('name', '').strip()
    if re.fullmatch(r'[A-Za-z]+ [A-Za-z]+', other) and not any(
            normalize(part) in normalize(other) for part in player['name'].split()):
        return 'wrong', ['Different full personal display name']
    return 'inconclusive', matches


def caption_candidates(profile, players):
    result = []
    if profile.get('status') != 'available':
        return result
    for post in profile['profile'].get('media', []):
        caption = post.get('caption', '')
        mentions = {clean_handle(h) for h in re.findall(r'@([a-zA-Z0-9_.]{1,30})', caption)} - {''}
        people = [p for p in players if name_matches(p['name'], caption)]
        # A group post cannot assign several handles to several names reliably.
        if len(mentions) == 1 and len(people) == 1:
            result.append({'player': people[0], 'handle': mentions.pop(), 'source': post.get('permalink', '')})
    return result
