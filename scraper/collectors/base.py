"""Collector interface for external price sources.

Design rules (see docs/SCRAPER_APPROACH.md):
- No anti-bot circumvention: no CAPTCHA solving, no fingerprint spoofing,
  no proxy rotation. Collectors read publicly accessible pages where
  permitted, politely (rate limited, cached), and fail loudly otherwise.
- Every collector returns RawListing rows; matching and storage live in
  the pipeline, not in collectors.
"""

import hashlib
import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class RawListing:
    """One product listing as seen on a platform, before matching."""

    platform: str
    name: str
    price: float
    mrp: float | None = None
    in_stock: bool = True
    image_url: str | None = None
    raw: dict = field(default_factory=dict)


class TokenBucket:
    """Minimal token-bucket rate limiter (requests per minute)."""

    def __init__(self, rate_per_minute: int = 20):
        self.rate = rate_per_minute
        self.tokens = float(rate_per_minute)
        self.updated = time.monotonic()

    def acquire(self) -> None:
        while True:
            now = time.monotonic()
            self.tokens = min(
                float(self.rate), self.tokens + (now - self.updated) * self.rate / 60.0
            )
            self.updated = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
            time.sleep(0.25)


class FileCache:
    """URL-keyed file cache with a TTL — repeated demo runs don't hammer
    the source, and a failed live fetch can fall back to the last good
    cached response."""

    def __init__(self, cache_dir: str = ".scraper_cache", ttl_seconds: int = 1800):
        self.dir = Path(cache_dir)
        self.ttl = ttl_seconds

    def _path(self, key: str) -> Path:
        return self.dir / (hashlib.sha256(key.encode()).hexdigest() + ".json")

    def get(self, key: str) -> dict | None:
        path = self._path(key)
        if not path.exists():
            return None
        if time.time() - path.stat().st_mtime > self.ttl:
            return None
        return json.loads(path.read_text())

    def put(self, key: str, payload: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self._path(key).write_text(json.dumps(payload))


class BaseCollector(ABC):
    platform_name: str = "base"

    def __init__(self, rate_per_minute: int = 20, max_retries: int = 3):
        self.limiter = TokenBucket(rate_per_minute)
        self.cache = FileCache()
        self.max_retries = max_retries

    @abstractmethod
    def fetch(self, query: str) -> list[RawListing]:
        """Fetch raw listings for a search query from the platform."""

    def fetch_with_retry(self, query: str) -> list[RawListing]:
        """Retry wrapper with exponential backoff; raises after the last
        attempt so the pipeline can record a failed job and keep serving
        the last good snapshot."""
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            self.limiter.acquire()
            try:
                return self.fetch(query)
            except Exception as exc:  # noqa: BLE001 — collector boundary
                last_error = exc
                time.sleep(2**attempt)
        raise RuntimeError(
            f"{self.platform_name} fetch failed after {self.max_retries} attempts: {last_error}"
        )
