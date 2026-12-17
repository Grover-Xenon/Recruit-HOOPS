"""Evidence-first public handle discovery. Never requests Instagram or guesses handles."""
import base64
import csv
import json
import os
import tempfile
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
import requests
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, parse_qs, unquote
from pathlib import Path

from .http import FetchError, allowed_url
from .storage import read_json, write_json

RESERVED = {'p', 'reel', 'reels', 'stories', 'explore', 'accounts', 'direct', 'about', 'legal', 'tv', 'popular', 'share'}


def manual_lookup(path, name, school):
    if not path.exists():
        return ''
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if normalize(row.get('player', '')) == normalize(name) and normalize(row.get('team', '')) == normalize(school):
                return clean_handle(row.get('handle', ''))
    return ''


def save_manual(path, name, school, handle):
    """Called by a human confirmation, with an exclusive cross-process file lock."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix('.lock')
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    temporary = None
    try:
        rows = []
        if path.exists():
            with path.open(encoding='utf-8-sig', newline='') as stream:
                rows = list(csv.DictReader(stream))
        key = (normalize(name), normalize(school))
        rows = [r for r in rows if (normalize(r.get('player', '')), normalize(r.get('team', ''))) != key]
        rows.append({'player': name, 'team': school, 'handle': clean_handle(handle)})
        fd, temporary = tempfile.mkstemp(dir=path.parent, suffix='.csv')
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['player', 'team', 'handle'], extrasaction='ignore')
            writer.writeheader(); writer.writerows(rows)
        os.replace(temporary, path)
    finally:
        os.close(descriptor)
        lock.unlink()
        if temporary and Path(temporary).exists():
            Path(temporary).unlink()


_TRANSLITERATE = str.maketrans({
    'ø': 'o', 'Ø': 'o', 'ł': 'l', 'Ł': 'l', 'đ': 'd', 'Đ': 'd', 'ð': 'd', 'Ð': 'd',
    'þ': 'th', 'Þ': 'th', 'ß': 'ss', 'æ': 'ae', 'Æ': 'ae', 'œ': 'oe', 'Œ': 'oe',
    'ı': 'i', 'ŋ': 'n', 'ħ': 'h', 'Ħ': 'h', 'ŧ': 't', 'Ŧ': 't',
})
_NON_ALNUM = re.compile(r'[^a-z0-9]')
_HANDLE = re.compile(r'[a-z0-9_](?:[a-z0-9_.]{0,28}[a-z0-9_])?')


def _fold(value):
    """Same folding as cloud/match.py: mojibake repaired, accents gone."""
    text = value or ''
    if 'Ã' in text or 'Â' in text:  # UTF-8 read as cp1252, seen in the real lists
        for encoding in ('cp1252', 'latin-1'):
            try:
                text = text.encode(encoding).decode('utf-8')
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    text = text.translate(_TRANSLITERATE)
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()


def normalize(value):
    return _NON_ALNUM.sub('', _fold(value))


def name_matches(name, text):
    tokens = lambda value: [normalize(p) for p in re.findall(r"[^\W_]+(?:['’][^\W_]+)*", value)]
    words = tokens(name)
    parts = [p for i, p in enumerate(words) if i == 0 or p not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}]
    if len(parts) < 2:
        parts = words
    available = tokens(text)
    return len(parts) >= 2 and any(available[i:i + len(parts)] == parts for i in range(len(available)))


def clean_handle(value):
    value = (value or '').strip()
    if value.lower().startswith(('instagram.com/', 'www.instagram.com/', 'm.instagram.com/')):
        value = 'https://' + value  # a filled-in list may paste the bare domain
    if '://' in value or value.startswith('//'):
        url = urlsplit('https:' + value if value.startswith('//') else value)
        if (url.hostname or '').lower() not in {'instagram.com', 'www.instagram.com', 'm.instagram.com'}:
            return ''
        parts = [unquote(p) for p in url.path.split('/') if p]
        if len(parts) != 1:
            return ''
        value = parts[0]
    value = value.removeprefix('@').lower()
    if (not _HANDLE.fullmatch(value)
            or '..' in value or value in RESERVED):
        return ''
    return value


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    parent: object = None
    children: list = field(default_factory=list)
    chunks: list = field(default_factory=list)

    def text(self):
        if self.tag in {'script', 'style', 'svg'}:
            return ''
        return ' '.join(' '.join(self.chunks + [c.text() for c in self.children]).split())

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node('root')
        self.current = self.root
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.current)
        self.current.children.append(node)
        if tag not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        node = self.current
        while node.parent:
            if node.tag == tag:
                self.current = node.parent
                return
            node = node.parent

    def handle_data(self, data):
        self.current.chunks.append(data)


@dataclass
class Evidence:
    handle: str
    source: str
    reason: str
    score: int
    excerpt: str = ''


def global_social_scope(node):
    while node:
        classes = node.attrs.get('class', '').lower()
        if (node.tag in {'nav','footer','header'}
                or node.attrs.get('role') in {'navigation','menubar','banner','contentinfo'}
                or any(x in classes for x in ('site-header','site-footer','mod-site-social',
                                             'header-top','navbar','sportmenu','social-menu'))):
            return True
        node = node.parent
    return False


def global_handles(html):
    """Explicit site/navigation accounts, useful as negative identity evidence."""
    return {clean_handle(n.attrs['href']) for n in Document(html).root.walk()
            if n.tag == 'a' and 'instagram.com' in n.attrs.get('href','') and global_social_scope(n)} - {''}


def bio_evidence(html, url, name, official=False, school=''):
    """Only athlete-specific social blocks; ignore global team/navigation links."""
    doc = Document(html).root
    headings = [n.text() for n in doc.walk() if n.tag in {'h1', 'title'}]
    identity = any(name_matches(name, heading) for heading in headings)
    evidence = []
    # Athlete JSON-LD is identity-scoped; never take arbitrary social links from
    # page hydration data (which also contains team/footer accounts).
    for script in doc.walk():
        if script.tag != 'script' or script.attrs.get('type') != 'application/ld+json':
            continue
        try:
            value = json.loads(''.join(script.chunks))
        except (ValueError, TypeError):
            continue
        objects = value if isinstance(value, list) else [value]
        for obj in list(objects):
            if isinstance(obj, dict):
                objects.extend(obj.get('@graph', []))
        for obj in objects:
            if not isinstance(obj, dict) or obj.get('@type') != 'Person' or not name_matches(name, obj.get('name', '')):
                continue
            links = obj.get('sameAs', [])
            for link in links if isinstance(links, list) else [links]:
                handle = clean_handle(link) if isinstance(link, str) and 'instagram.com' in link else ''
                if handle:
                    evidence.append(Evidence(handle, url, 'Matching Person structured Instagram link', 95 if official else 75, obj['name']))
    for node in doc.walk():
        if node.tag != 'a':
            continue
        handle = clean_handle(node.attrs.get('href', '')) if 'instagram.com' in node.attrs.get('href', '') else ''
        if not handle:
            continue
        ancestor, specific, excluded = node, False, global_social_scope(node)
        while ancestor:
            classes = ancestor.attrs.get('class', '').lower()
            if ancestor.tag in {'nav', 'footer', 'header'} or 'social-menu' in classes:
                excluded = True
            if any(x in classes for x in ('roster-bio-social', 'sidearm-roster-player-social', 'player-social', 'athlete-social', 'c-rosterbio__player__socialicons')):
                specific = True
            if not ancestor.parent:
                break
            ancestor = ancestor.parent
        if excluded:
            continue
        if identity and specific:
            evidence.append(Evidence(handle, url, 'Athlete social link on matching bio', 95 if official else 75, name))
        elif name_matches(name, node.text() + ' ' + node.attrs.get('aria-label', '')):
            evidence.append(Evidence(handle, url, 'Named athlete Instagram link', 85 if official else 70, node.text()[:180]))
    # Public NIL/recruiting pages often label the handle without an anchor.
    # Require a matching full-name heading and school context, and a single
    # distinct Instagram label. Never infer Instagram from an X/TikTok handle.
    host = (urlsplit(url).hostname or '').removeprefix('www.')
    if identity and host in {'opendorse.com', 'on3.com', 'nil.store', 'influencer.com'} and school and normalize(school) in normalize(doc.text()):
        labelled = {clean_handle(h) for h in re.findall(r'\bInstagram\s*[:|]?\s*@([a-zA-Z0-9_.]+)', doc.text(), re.I)} - {''}
        if len(labelled) == 1:
            evidence.append(Evidence(labelled.pop(), url, 'Named public athlete profile labels Instagram; school matches', 75, name))
    return evidence


def result_evidence(result, name, school):
    text = result.get('title', '') + ' ' + result.get('snippet', '')
    if not name_matches(name, text):
        return []
    handles = set()
    direct = clean_handle(result['url'])
    if direct and name_matches(name, result.get('title', '')):
        handles.add(direct)
    # Parenthesized name attribution is useful; general @mentions are not identity proof.
    attributed = re.search(re.escape(name) + r'\s*\(@([a-zA-Z0-9_.]+)\)', text, re.I)
    if attributed:
        handles.add(clean_handle(attributed[1]))
    # Recruiting/directory snippets sometimes expose an explicitly labelled handle.
    labelled = re.findall(r'\bInstagram\s*[:|]?\s*@([a-zA-Z0-9_.]+)', text, re.I)
    if (len(labelled) == 1 and name_matches(name, result.get('title', ''))
            and normalize(school) in normalize(text)):
        handles.add(clean_handle(labelled[0]))
    contextual = normalize(school) in normalize(text) or 'basketball' in text.lower()
    return [Evidence(h, result['url'], 'Named public search result; review identity', 70 if contextual else 50, text[:240]) for h in handles if h]


def rank(evidence):
    grouped = {}
    for e in evidence:
        item = asdict(e)
        if item not in grouped.setdefault(e.handle, []):
            grouped[e.handle].append(item)
    candidates = sorted([{'handle': h, 'score': max(e['score'] for e in items), 'evidence': items}
                         for h, items in grouped.items()], key=lambda c: (-c['score'], c['handle']))
    if not candidates:
        return {'handle': '', 'confidence': 'none', 'candidates': [], 'status': 'not_found', 'review_status': 'needs review'}
    best = candidates[0]
    conflict = len(candidates) > 1 and candidates[1]['score'] >= best['score'] - 15
    confidence = 'high' if best['score'] >= 85 else 'medium' if best['score'] >= 65 else 'low'
    return {'handle': '' if conflict or best['score'] < 65 else best['handle'], 'confidence': 'low' if conflict else confidence,
            'candidates': candidates, 'status': 'ambiguous' if conflict else 'found',
            'review_status': 'needs review', 'evidence_url': best['evidence'][0]['source']}


def unwrap(url):
    parsed = urlsplit(url)
    args = parse_qs(parsed.query)
    if parsed.hostname and parsed.hostname.endswith('bing.com') and args.get('u', [''])[0].startswith('a1'):
        try:
            value = args['u'][0][2:]
            return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4)).decode()
        except (ValueError, UnicodeError):
            return ''
    return args.get('uddg', args.get('q', [url]))[0] if parsed.path in {'/l/', '/url'} else url


def public_profile_url(url):
    """Roster, public NIL and recruiting athlete pages; Instagram stays blocked."""
    parsed = urlsplit(url)
    host = (parsed.hostname or '').removeprefix('www.')
    return allowed_url(url) and (any(x in parsed.path for x in ('/roster/', '/athletes/', '/players/', '/rivals/', '/athlete/'))
        or (host in {'opendorse.com', 'on3.com', 'nil.store', 'influencer.com'} and parsed.path not in {'', '/'}))


class PublicSearch:
    """Bounded fallback searches. Challenges/irrelevant responses are errors, not empty hits."""
    def __init__(self, http):
        self.http = http

    def search(self, query, name):
        errors = []
        # Optional operator-configured stable API. Never enabled automatically.
        # The agent never reads or prints the credential; only the runtime uses it.
        if os.environ.get('RHM_SEARCH_PROVIDER') == 'brave':
            token = os.environ.get('RHM_SEARCH_API_TOKEN', '')
            if not token:
                return [], ['Configured search API is not connected']
            try:
                self.http.pause(1)
                response = requests.get('https://api.search.brave.com/res/v1/web/search',
                    params={'q': query, 'count': 10}, headers={'X-Subscription-Token': token}, timeout=15)
                if response.status_code != 200:
                    return [], [f'Search API unavailable: HTTP {response.status_code}']
                items = response.json().get('web', {}).get('results', [])
                return [{'url': r['url'], 'title': r.get('title', ''), 'snippet': Document(r.get('description', '')).root.text()}
                        for r in items if name_matches(name, r.get('title', '') + ' ' + r.get('description', ''))], []
            except (requests.RequestException, ValueError, KeyError):
                return [], ['Search API request failed; no fallback spending or retry']
        cooldowns = getattr(self.http, 'search_cooldowns', {})
        self.http.search_cooldowns = cooldowns
        providers = [('https://html.duckduckgo.com/html/', 'result'), ('https://www.bing.com/search', 'b_algo')]
        for endpoint, marker in providers:
            if cooldowns.get(endpoint, 0) > time.time():
                errors.append(endpoint + ': cooling down after access failure')
                continue
            try:
                response = self.http.get(endpoint, {'q': query})
                if response.status_code != 200:
                    cooldowns[endpoint] = time.time() + 900
                    raise FetchError('Search challenged or unavailable')
                doc = Document(response.text).root
                results = []
                for n in doc.walk():
                    if marker not in n.attrs.get('class', '').split():
                        continue
                    anchors = [a for a in n.walk() if a.tag == 'a' and a.attrs.get('href') and
                               (any(c.tag in {'h2', 'h3'} for c in n.walk()))]
                    if not anchors:
                        continue
                    # Bing's first anchor can be a breadcrumb; prefer a heading's link.
                    heading = next((c for c in n.walk() if c.tag in {'h2', 'h3'}), n)
                    anchor = next((a for a in heading.walk() if a.tag == 'a'), anchors[0])
                    url = unwrap(urljoin(endpoint, anchor.attrs['href']))
                    item = {'url': url, 'title': heading.text(), 'snippet': n.text()[:1800]}
                    if name_matches(name, item['title'] + ' ' + item['snippet']):
                        results.append(item)
                if results:
                    return results[:8], errors
                errors.append(endpoint + ': no relevant results (not a verified absence)')
            except FetchError as exc:
                errors.append(str(exc))
        return [], errors


def roster_key(value):
    """Space-separated twin of cloud/match.py name_key: 'Hoban, Siena' agrees
    with 'Siena Hoban', a first-word suffix is a name ('IV Pettit', 'JR
    Bartelus' keep theirs), a later suffix drops ('IV Pettit Jr.'), and
    dropping never leaves fewer than two words ('James Jr.')."""
    text = _fold(value).replace("'", '').replace('’', '').replace('.', '')
    parts = [p.strip() for p in text.split(',')]
    parts = [p for p in parts if p and p not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}]
    if len(parts) > 1:
        parts = [parts[1], parts[0], *parts[2:]]
    words = re.sub(r'[^a-z0-9 ]', ' ', ' '.join(parts).replace('-', ' ')).split()
    kept = [w for i, w in enumerate(words) if i == 0 or w not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}]
    return ' '.join(kept if len(kept) >= 2 else words)


class HandleFinder:
    def __init__(self, http, cache_path, schools=None):
        self.http, self.cache_path = http, cache_path
        self.cache = read_json(cache_path) if cache_path.exists() else {}
        self.schools = schools or {}
        self.pages = {}
        self.roster_links = {}

    def harvested(self):
        """{roster url: {normalized player name: {name, handle}}} from the roster harvest."""
        path = self.cache_path.parent / 'roster_handles.json'
        stamp = path.stat().st_mtime if path.exists() else 0
        if getattr(self, '_harvest_stamp', None) != stamp:
            index = {}
            if stamp:
                for school in read_json(path).values():
                    for league, url in school.get('sources', {}).items():
                        if league not in school.get('stale_leagues', []) and school.get('checked_at', 0) + 30 * 86400 > time.time():
                            index[url] = {k:v for k,v in school['players'].get(league, {}).items()
                                          if v.get('tier') not in {'wrong', 'needs review'}}
            self._harvest, self._harvest_stamp = index, stamp
        return self._harvest

    def page(self, url):
        if url not in self.pages:
            response = self.http.get(url)
            self.pages[url] = (response.text, response.url)
        return self.pages[url]

    def lookup(self, player, refresh=False, bio_url=None, school_only=False, max_queries=3):
        manual = manual_lookup(self.cache_path.parent / 'handles_manual.csv', player.name, player.school)
        if manual:
            result = rank([Evidence(manual, '', 'Human-confirmed override', 100, player.name)])
            result['status'] = 'manual'
            return result
        # Reuse fresh prefilled player evidence in the existing hopper pipeline too.
        database = self.cache_path.parent / 'hopper.sqlite3'
        registry_path = self.cache_path.parent.parent / 'config/schools_all.json'
        if database.exists() and registry_path.exists() and not refresh:
            from .players import Players
            from .registry import resolve_school
            canonical = resolve_school(read_json(registry_path), player.school)
            if canonical:
                matches = Players(database).search(player.name, canonical['name'], player.league)
                exact = [p for p in matches if roster_key(p['name']) == roster_key(player.name)]
                if len(exact) == 1 and exact[0]['last_checked'] + 7 * 86400 > time.time():
                    saved = json.loads(exact[0]['result'])
                    if saved.get('handle') and saved.get('tier') in {'confirmed','likely'}:
                        return {**saved,'from_players_database':True}
        key = player.key + ':' + normalize(player.school)
        cached = self.cache.get(key)
        cached_ok = bool(cached and not refresh and cached.get('expires_at', 0) > time.time() and (not school_only or cached.get('confidence') == 'high'))
        if cached_ok and cached.get('handle'):
            return cached
        evidence, errors = [], []
        school = self.schools.get(player.school, {})
        if not school:
            # Season-verified registry uses normalized aliases. This path is also
            # used by collect_hopper (not only the separate enrichment worker).
            matches = [v for k, v in self.schools.items() if normalize(k.removeprefix('@index:')) == normalize(player.school)]
            if matches and all(v == matches[0] for v in matches):
                school = matches[0]
        domains = school.get('domains', [])
        urls = [bio_url] if bio_url else []
        roster = school.get('rosters', {}).get(player.league)
        # Whole-roster harvest (harvest_roster_handles.py): the school's own roster
        # page names the athlete on the Instagram link. No network needed here.
        harvested = self.harvested().get(roster, {}).get(roster_key(player.name)) if roster else None
        if harvested and not refresh:
            result = rank([Evidence(harvested['handle'], roster, 'Official roster page athlete Instagram link', 90, harvested['name'])])
            result.update({'checked_at': time.time(), 'school': player.school, 'errors': [],
                           'expires_at': time.time() + 30 * 86400})
            result['tier'] = harvested.get('tier', 'likely')
            if result['tier'] != 'confirmed':
                result['confidence'] = 'medium'
            self.cache[key] = result
            write_json(self.cache_path, self.cache)
            return result
        if cached_ok:
            return cached
        if roster and not bio_url:
            try:
                if roster not in self.roster_links:
                    html, final = self.page(roster)
                    from .rosters import roster_players
                    links = [(p['bio_url'],p['name']) for p in roster_players(html,final)
                             if (urlsplit(p['bio_url']).hostname or '').removeprefix('www.') in domains]
                    for n in Document(html).root.walk():
                        href = n.attrs.get('href') or ''
                        if n.tag != 'a' or '/roster/' not in href:
                            continue
                        target = urljoin(final, href)
                        if (urlsplit(target).hostname or '').removeprefix('www.') in domains:
                            links.append((target, n.text() + ' ' + unquote(href)))
                    self.roster_links[roster] = links
                urls.extend(target for target, label in self.roster_links[roster] if name_matches(player.name, label))
            except FetchError as exc:
                errors.append(str(exc))
        def inspect(url):
            if not allowed_url(url) or not public_profile_url(url):
                return
            try:
                html, final = self.page(url)
                host = (urlsplit(final).hostname or '').removeprefix('www.')
                evidence.extend(bio_evidence(html, final, player.name, host in domains, player.school))
            except FetchError as exc:
                errors.append(str(exc))
        for url in list(dict.fromkeys(urls))[:3]:
            inspect(url)
        if not evidence and not school_only:
            search = PublicSearch(self.http)
            queries = [f'"{player.name}" "{player.school}" basketball instagram',
                       f'"{player.name}" "{player.school}" (site:opendorse.com OR site:on3.com OR site:influencer.com) Instagram',
                       f'"{player.name}" basketball "Instagram" -site:instagram.com',
                       f'"{player.name}" "{player.school}" roster bio social']
            visited = set(urls)
            for query in queries[:max_queries]:
                results, issues = search.search(query, player.name)
                errors.extend(issues)
                for item in results:
                    evidence.extend(result_evidence(item, player.name, player.school))
                    if item['url'] not in visited and len(visited) < 6 and public_profile_url(item['url']) and allowed_url(item['url']):
                        visited.add(item['url'])
                        inspect(item['url'])
                if any(e.score >= 85 for e in evidence):
                    break
        result = rank(evidence)
        if not evidence and errors:
            result['status'] = 'search_unavailable'
        result.update({'checked_at': time.time(), 'school': player.school, 'errors': list(dict.fromkeys(errors))})
        # A short provider outage should not starve the next fresh batch.
        result['expires_at'] = time.time() + (30 * 86400 if result['confidence'] == 'high' else 86400 if evidence else 6 * 3600)
        if school_only and not evidence:
            result['expires_at'] = 0  # next pass can use web results
            return result
        self.cache[key] = result
        write_json(self.cache_path, self.cache)
        return result
