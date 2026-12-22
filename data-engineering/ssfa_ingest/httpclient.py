"""Minimal HTTP client (stdlib) that maps failures onto retryable vs permanent errors."""
from __future__ import annotations

import socket
import urllib.error
import urllib.request
from dataclasses import dataclass

from .connectors.base import TransientError

DEFAULT_USER_AGENT = "ssfa-ingest/0.1 (open-source historical research archive)"
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class PermanentFetchError(Exception):
    """Not worth retrying (404, 403, wrong content)."""


@dataclass(frozen=True)
class HttpResponse:
    url: str
    status: int
    content: bytes
    content_type: str


class HttpClient:
    def __init__(self, user_agent: str = DEFAULT_USER_AGENT, timeout: float = 60.0):
        self.user_agent = user_agent
        self.timeout = timeout

    def get(self, url: str, headers: dict[str, str] | None = None) -> HttpResponse:
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return HttpResponse(resp.geturl(), resp.status, resp.read(),
                                    resp.headers.get("Content-Type", ""))
        except urllib.error.HTTPError as exc:
            if exc.code in RETRYABLE_STATUS:
                raise TransientError(f"HTTP {exc.code} for {url}") from exc
            raise PermanentFetchError(f"HTTP {exc.code} for {url}") from exc
        except (urllib.error.URLError, socket.timeout, ConnectionError) as exc:
            raise TransientError(f"network error for {url}: {exc}") from exc
