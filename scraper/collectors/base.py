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
    # A URL a human can open to verify this listing on the platform.
    source_url: str | None = None
    # The platform's delivery promise for this listing, when the payload
    # carries one (delivery time is part of the "price" — see brief).
    delivery_eta_minutes: int | None = None
    raw: dict = field(default_factory=dict)


_NAME_KEYS = ("name", "title", "product_name", "productName")
_PRICE_KEYS = ("price", "selling_price", "sellingPrice", "discounted_price")
_MRP_KEYS = ("mrp", "mrp_price", "mrpPrice", "original_price", "strike_price")
_URL_KEYS = ("product_url", "url", "link", "pdp_url")
_ETA_KEYS = ("delivery_eta_minutes", "eta_minutes", "delivery_time_minutes", "eta")


def _as_money(value) -> float | None:
    """Payloads carry money as numbers or as '₹1,299' style strings."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace("₹", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _first(d: dict, keys) -> object | None:
    for key in keys:
        if key in d and d[key] not in (None, ""):
            return d[key]
    return None


def listing_from_dict(platform: str, d: dict, base_url: str = "") -> RawListing | None:
    """Build a RawListing from one product-shaped dict found inside a
    platform payload, tolerating the key aliases real payloads use.
    Returns None when the dict does not carry a usable name + price."""
    name = _first(d, _NAME_KEYS)
    price = _as_money(_first(d, _PRICE_KEYS))
    if not isinstance(name, str) or not name.strip() or price is None:
        return None

    image = _first(d, ("image_url", "imageUrl", "image"))
    if isinstance(image, list):
        image = image[0] if image else None
    if isinstance(image, dict):
        image = image.get("url") or image.get("src")
    if not isinstance(image, str):
        image = None

    url = _first(d, _URL_KEYS)
    if isinstance(url, str) and url.startswith("/") and base_url:
        url = base_url.rstrip("/") + url
    if not isinstance(url, str):
        url = None

    in_stock = True
    if isinstance(d.get("in_stock"), bool):
        in_stock = d["in_stock"]
    elif d.get("is_sold_out") is True or d.get("sold_out") is True:
        in_stock = False
    elif isinstance(d.get("availability"), str):
        in_stock = "instock" in d["availability"].lower().replace(" ", "")

    eta = _first(d, _ETA_KEYS)
    eta_minutes = (
        int(eta) if isinstance(eta, (int, float)) and not isinstance(eta, bool)
        else None
    )

    return RawListing(
        platform=platform,
        name=name.strip(),
        price=price,
        mrp=_as_money(_first(d, _MRP_KEYS)),
        in_stock=in_stock,
        image_url=image,
        source_url=url,
        delivery_eta_minutes=eta_minutes,
        raw=d,
    )


def find_product_listings(node, platform: str, base_url: str = "") -> list[RawListing]:
    """Recursively walk a parsed payload tree and collect every
    product-shaped dict in it. Platform payloads nest product objects at
    unpredictable depths (state trees, RSC rows), so the walker — not a
    hardcoded path — is the robust contract. Duplicates (same name +
    price seen twice in one payload) are returned once."""
    found: list[RawListing] = []
    seen: set[tuple[str, float]] = set()

    def walk(value) -> None:
        if isinstance(value, dict):
            listing = listing_from_dict(platform, value, base_url)
            if listing is not None:
                key = (listing.name, listing.price)
                if key not in seen:
                    seen.add(key)
                    found.append(listing)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(node)
    return found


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


class HttpFetchError(RuntimeError):
    """A requests-based fetch failed (non-200, network error, or bad
    JSON). Collectors treat it as 'this path is blocked/unavailable'
    and fall back or record a failed job — never as data."""


class HttpFetcher:
    """Plain-HTTP fetcher built on `requests` — the brief's named
    library for API/JSON endpoints and simple page GETs.

    Shares the collector's token bucket (politeness is per-platform,
    not per-transport) and retries transient failures with the same
    exponential backoff as the browser path. No headers are spoofed
    beyond an honest user-agent identifying the project; a platform
    that answers 403/challenge gets an HttpFetchError, not a workaround.
    """

    USER_AGENT = "QuickKartCompare/1.0 (student price-comparison project)"

    def __init__(
        self,
        limiter: TokenBucket | None = None,
        timeout: int = 20,
        max_retries: int = 3,
        session=None,
    ):
        self.limiter = limiter or TokenBucket()
        self.timeout = timeout
        self.max_retries = max_retries
        self._session = session  # injectable for tests

    def _get(self, url: str, params: dict | None = None):
        try:
            import requests
        except ImportError as exc:
            raise HttpFetchError(
                "requests is not installed; install services/api requirements"
            ) from exc
        session = self._session
        if session is None:
            session = requests.Session()
            session.headers.update({"User-Agent": self.USER_AGENT})
            self._session = session
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            self.limiter.acquire()
            try:
                resp = session.get(url, params=params, timeout=self.timeout)
            except Exception as exc:  # noqa: BLE001 — transport boundary
                last_error = exc
                time.sleep(2**attempt)
                continue
            if resp.status_code == 200:
                return resp
            if resp.status_code in (403, 202):
                # Geo-fence / WAF challenge: retrying the identical
                # request changes nothing, and solving it is out of
                # scope by design — fail fast and loud.
                raise HttpFetchError(
                    f"GET {url} -> HTTP {resp.status_code} "
                    "(platform bot wall / geo-fence; no circumvention attempted)"
                )
            last_error = HttpFetchError(
                f"GET {url} -> HTTP {resp.status_code}"
            )
            time.sleep(2**attempt)
        raise HttpFetchError(
            f"GET {url} failed after {self.max_retries} attempts: {last_error}"
        )

    def get_text(self, url: str, params: dict | None = None) -> str:
        return self._get(url, params=params).text

    def get_json(self, url: str, params: dict | None = None) -> dict:
        resp = self._get(url, params=params)
        try:
            data = resp.json()
        except ValueError as exc:
            raise HttpFetchError(f"GET {url} did not return JSON") from exc
        if not isinstance(data, dict):
            raise HttpFetchError(f"GET {url} returned a non-object JSON payload")
        return data


_NEXT_KEYS = ("next", "next_page_token", "next_cursor", "nextPageToken", "next_page")


def page_listings_and_cursor(
    payload: dict, platform: str, base_url: str = ""
) -> tuple[list[RawListing], str | None]:
    """One page of a paginated JSON search response: the product
    listings in it (found by the same payload walker the single-page
    parsers use) plus the cursor/URL for the next page, if the payload
    advertises one."""
    listings = find_product_listings(payload, platform, base_url)
    cursor = None
    for key in _NEXT_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value:
            cursor = value
            break
        if isinstance(value, dict):  # e.g. {"url": "..."} style links
            url = value.get("url") or value.get("href")
            if isinstance(url, str) and url:
                cursor = url
                break
    return listings, cursor


class BaseCollector(ABC):
    platform_name: str = "base"

    def __init__(self, rate_per_minute: int = 20, max_retries: int = 3):
        self.limiter = TokenBucket(rate_per_minute)
        self.cache = FileCache()
        self.max_retries = max_retries
        # requests-based transport, sharing this collector's rate limit.
        self.fetcher = HttpFetcher(limiter=self.limiter, max_retries=max_retries)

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

    def fetch_paginated(self, page_fetcher, max_pages: int = 10) -> list[RawListing]:
        """Walk a paginated search API to exhaustion (or max_pages).

        `page_fetcher(cursor)` returns one page payload (dict) for the
        given cursor (None for the first page). Pages are parsed with
        `page_listings_and_cursor`; listings are de-duplicated across
        pages by (name, price) — platforms repeat boundary items.
        Rate limiting happens inside the fetcher, one token per page.
        """
        collected: list[RawListing] = []
        seen: set[tuple[str, float]] = set()
        cursor: str | None = None
        for _ in range(max_pages):
            payload = page_fetcher(cursor)
            listings, cursor = page_listings_and_cursor(
                payload, self.platform_name
            )
            for listing in listings:
                key = (listing.name, listing.price)
                if key not in seen:
                    seen.add(key)
                    collected.append(listing)
            if cursor is None:
                break
        return collected
