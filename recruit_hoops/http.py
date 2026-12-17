"""Polite public GET requests only. Instagram is blocked, including redirects."""
import logging
import time
from urllib.parse import urljoin, urlsplit

import requests

LOG = logging.getLogger(__name__)


class FetchError(RuntimeError):
    pass


def allowed_url(url):
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    blocked = ("instagram.com", "ig.me")
    return (parsed.scheme in ("http", "https") and bool(host)
            and not any(host == domain or host.endswith("." + domain) for domain in blocked))


class PublicHTTP:
    def __init__(self, delay=0.4, retries=3, timeout=25, deadline=None):
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self.deadline = deadline
        self.last_request = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "RecruitHoopsReports/1.0 (public data; no social automation)"})

    def check_deadline(self):
        if self.deadline is not None and time.time() >= self.deadline:
            raise TimeoutError("4:00 AM Eastern hard stop reached")

    def pause(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.check_deadline()
            time.sleep(min(1, max(0, end - time.monotonic())))

    def get(self, url, params=None):
        for attempt in range(self.retries + 1):
            self.check_deadline()
            try:
                current = url
                for hop in range(6):
                    if not allowed_url(current):
                        raise FetchError(f"Blocked non-public/Instagram target: {current}")
                    self.pause(max(0, self.delay - (time.monotonic() - self.last_request)))
                    self.check_deadline()
                    timeout = self.timeout
                    if self.deadline:
                        # Requests applies this timeout separately to connect/read.
                        timeout = min(timeout, max(0.1, (self.deadline - time.time()) / 2))
                    self.last_request = time.monotonic()
                    response = self.session.get(current, params=params if hop == 0 else None,
                                                timeout=timeout, allow_redirects=False)
                    self.check_deadline()
                    if response.is_redirect or response.is_permanent_redirect:
                        current = urljoin(response.url, response.headers["Location"])
                        continue
                    if response.status_code == 429 or response.status_code >= 500:
                        raise requests.HTTPError(f"HTTP {response.status_code} for {response.url}", response=response)
                    if response.status_code >= 400:
                        raise FetchError(f"HTTP {response.status_code} for {response.url}")
                    return response
                raise FetchError(f"Too many redirects: {url}")
            except (requests.RequestException, FetchError) as exc:
                # Blocked URLs and ordinary 4xx are not repaired by retries.
                if isinstance(exc, FetchError) or attempt == self.retries:
                    raise FetchError(str(exc)) from exc
                wait = min(30, 2 ** attempt)
                response = getattr(exc, "response", None)
                if response is not None:
                    try:
                        wait = min(60, max(wait, float(response.headers.get("Retry-After", 0))))
                    except ValueError:
                        pass
                LOG.warning("Request failed; retry %s/%s in %.1fs: %s", attempt + 1, self.retries, wait, exc)
                self.pause(wait)
        raise FetchError(url)

    def json(self, url, params=None):
        response = self.get(url, params)
        try:
            value = response.json()
        except ValueError as exc:
            raise FetchError(f"Invalid JSON: {response.url}") from exc
        if not isinstance(value, dict):
            raise FetchError(f"Expected JSON object: {response.url}")
        return value

    def close(self):
        self.session.close()
