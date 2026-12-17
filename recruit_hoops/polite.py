"""Robots-aware public reads, bounded waits, cache and persistent domain cooldowns."""
from pathlib import Path
from .file_lock import file_lock
import hashlib
import ipaddress
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit, urljoin, urlencode
from urllib.robotparser import RobotFileParser

import requests

from .http import FetchError, allowed_url
from .storage import read_json, write_json

RATE_ROOT = Path(__file__).resolve().parent.parent
UA = 'RecruitHoopsReports'
_guard = threading.Lock()
_locks, _last, _delays = {}, {}, {}


def safe_url(url):
    p = urlsplit(url)
    host = (p.hostname or '').lower()
    if not allowed_url(url) or p.username or p.password or p.port not in (None, 80, 443):
        return False
    if host in {'localhost', 'metadata.google.internal'} or '.' not in host:
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return not host.endswith(('.local', '.internal'))


class PoliteHTTP:
    def __init__(self, folder, ttl=86400, timeout=10, deadline=None, lane=''):
        self.folder, self.ttl, self.timeout, self.deadline = folder, ttl, timeout, deadline
        # lane: a separately paced client for the same host (robots crawl delay still applies
        # per lane). Default '' keeps one shared pace per host for every other script.
        self.lane = lane
        # Discovery, harvesting and audits must not independently retry a site
        # that has already blocked another phase of this same project.
        self.policy_folder = folder.parent / 'public_site_policy' if folder.parent.name == 'data' else folder
        self.session = requests.Session()
        self.session.headers['User-Agent'] = UA + '/1.0 (public collegiate rosters)'
        self.policies = {}

    def _key(self, netloc):
        return netloc.lower() + ('#' + self.lane if self.lane else '')

    def _block_path(self, host):
        return self.policy_folder / ('cooldown-' + hashlib.sha256(host.lower().encode()).hexdigest() + '.json')

    def _raw(self, url, delay=1):
        host = self._key(urlsplit(url).netloc)
        with _guard:
            lock = _locks.setdefault(host, threading.Lock())
        with lock:
            delay = max(delay, _delays.get(host, 1))
            _delays[host] = delay
            wait = max(0, _last.get(host, 0) + delay - time.monotonic())
            if wait > 60 or (self.deadline and time.time() + wait >= self.deadline):
                raise FetchError('Deferred: published delay or run budget')
            if wait:
                time.sleep(wait)
            hostname = urlsplit(url).hostname.lower()
            root = RATE_ROOT
            rates = read_json(root / 'config/host_rates.json')
            minimum = rates.get(hostname, rates.get('default', 1.0))
            rate_path = root / 'data/rate' / (hostname + '.json')
            with file_lock(rate_path.with_suffix('.lock')):
                previous = read_json(rate_path).get('last', 0) if rate_path.exists() else 0
                wait = max(0, previous + max(delay, minimum) - time.time())
                if wait > 60 or (self.deadline and time.time() + wait >= self.deadline):
                    raise FetchError('Deferred: published delay or run budget')
                if wait:
                    time.sleep(wait)
                write_json(rate_path, {'last': time.time()})
            _last[host] = time.monotonic()
            try:
                timeout = min(self.timeout, max(.1, (self.deadline - time.time()) / 2)) if self.deadline else self.timeout
                r = self.session.get(url, timeout=timeout, allow_redirects=False)
            except requests.RequestException:
                raise FetchError('Public source network error: ' + host) from None
            if len(r.content) > 5_000_000:
                raise FetchError('Public source too large: ' + host)
            r.encoding = 'utf-8'
            return r

    def _policy(self, url):
        p = urlsplit(url)
        origin = p.scheme + '://' + p.netloc
        if origin not in self.policies:
            response = self._raw(origin + '/robots.txt')
            if response.status_code in (301,302,307,308):
                target = urljoin(origin + '/robots.txt', response.headers.get('Location',''))
                if safe_url(target) and urlsplit(target).hostname == p.hostname:
                    response = self._raw(target)
            # Do not infer permission from unavailable robots or follow redirects blindly.
            if response.status_code not in (200, 404):
                if response.status_code in (401, 403, 429):
                    write_json(self._block_path(p.netloc), {'until':time.time() + 86400})
                raise FetchError('Robots unavailable: ' + p.netloc)
            policy = RobotFileParser()
            policy.parse(response.text.splitlines() if response.status_code == 200 else [])
            rate = policy.request_rate(UA)
            delay = max(1, policy.crawl_delay(UA) or 0,
                        rate.seconds / rate.requests if rate and rate.requests else 0)
            self.policies[origin] = policy, delay
            with _guard:
                _delays[self._key(p.netloc)] = max(delay, _delays.get(self._key(p.netloc), 1))
        return self.policies[origin]

    def get(self, url, params=None):
        if params:
            url += ('&' if '?' in url else '?') + urlencode(params)
        original = url
        key = hashlib.sha256(url.encode()).hexdigest()
        path = self.folder / (key + '.json')
        paths = {path}
        if self.folder.parent.name == 'data':
            paths.update(self.folder.parent / name / path.name for name in ('public_pages','discovery_pages','audit_pages'))
        cached = [read_json(p) for p in paths if p.exists()]
        if cached:
            saved = max(cached, key=lambda p:p.get('checked_at',0))
            if saved['checked_at'] + self.ttl > time.time():
                if saved.get('missing'):
                    raise FetchError('Cached HTTP 404: ' + url)
                if safe_url(saved['url']):
                    return SimpleNamespace(text=saved['text'], url=saved['url'], status_code=200)
        for _ in range(5):
            if not safe_url(url):
                raise FetchError('Blocked public target')
            if self.deadline and time.time() >= self.deadline:
                raise FetchError('Run budget exhausted')
            host = urlsplit(url).netloc.lower()
            block = self._block_path(host)
            previous = [block, self.folder / block.name]
            if self.folder.parent.name == 'data':
                previous.extend(self.folder.parent / name / block.name for name in ('public_pages','discovery_pages','audit_pages'))
            if any(p.exists() and read_json(p).get('until', 0) > time.time() for p in previous):
                raise FetchError('Site cooldown: ' + host)
            policy, delay = self._policy(url)
            if not policy.can_fetch(UA, url):
                raise FetchError('Robots disallows: ' + url)
            response = self._raw(url, delay)
            if response.status_code in (401, 403, 429) or any(x in response.text[:5000].lower() for x in ('cf-chl-', 'verify you are human', 'captcha challenge')):
                write_json(block, {'until': time.time() + 86400})
                raise FetchError('Site block; stopped: ' + host)
            if response.is_redirect or response.is_permanent_redirect:
                url = urljoin(url, response.headers.get('Location', ''))
                # Every redirect is checked again before any request.
                continue
            if response.status_code != 200:
                if response.status_code == 404:
                    write_json(path, {'checked_at':time.time(),'url':url,'missing':True})
                raise FetchError('HTTP ' + str(response.status_code) + ': ' + url)
            write_json(path, {'checked_at': time.time(), 'url': response.url, 'text': response.text, 'source': original})
            return response
        raise FetchError('Too many redirects')

    def close(self):
        self.session.close()
