"""Polite HTTP client: robots.txt, rate limiting, retries, size and time limits."""
from __future__ import annotations

import logging
import time
from urllib.parse import quote, urlsplit
from urllib.robotparser import RobotFileParser

import requests

log = logging.getLogger("fetch")
USER_AGENT = "TebessaJobMonitor/1.0 (personal recruitment alerts; low frequency)"
MAX_BYTES = 15 * 1024 * 1024


class FetchError(Exception):
    pass


class Fetcher:
    def __init__(self, timeout: int = 25, delay: float = 2.0, retries: int = 3,
                 session: requests.Session | None = None) -> None:
        self.timeout, self.delay, self.retries = timeout, delay, retries
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._robots: dict[str, RobotFileParser | None] = {}
        self._last: dict[str, float] = {}

    def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            parser: RobotFileParser | None = RobotFileParser()
            try:
                r = self.session.get(root + "/robots.txt", timeout=self.timeout)
                if r.status_code >= 500:
                    parser = None            # cannot read the rules: do not fetch
                else:
                    parser.parse(r.text.splitlines() if r.status_code == 200 else [])
            except requests.RequestException:
                parser = None
            self._robots[root] = parser
        rules = self._robots[root]
        if rules is None:
            raise FetchError("robots.txt unreachable")
        return rules.can_fetch(USER_AGENT, quote(url, safe=":/?&=%#"))

    def get(self, url: str) -> tuple[bytes, str]:
        """Return (body, content_type) or raise FetchError."""
        if urlsplit(url).scheme not in ("http", "https"):
            raise FetchError("unsupported URL scheme")
        if not self._allowed(url):
            raise FetchError("disallowed by robots.txt")
        host = urlsplit(url).netloc
        error = "unknown error"
        for attempt in range(self.retries):
            wait = self._last.get(host, 0) + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last[host] = time.monotonic()
            try:
                with self.session.get(url, timeout=self.timeout, stream=True) as r:
                    if r.status_code in (429, 500, 502, 503, 504):
                        error = f"HTTP {r.status_code}"
                    elif r.status_code != 200:
                        raise FetchError(f"HTTP {r.status_code}")   # not retried
                    else:
                        body = b""
                        for chunk in r.iter_content(65536):
                            body += chunk
                            if len(body) > MAX_BYTES:
                                raise FetchError("response too large")
                        return body, r.headers.get("content-type", "")
            except requests.RequestException as exc:
                error = type(exc).__name__
            if attempt + 1 < self.retries:
                time.sleep(self.delay * 2 ** attempt)
        raise FetchError(error)
