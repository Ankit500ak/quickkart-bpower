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
