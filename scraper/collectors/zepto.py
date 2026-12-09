"""Zepto collector.

Real payload shapes (documented in docs/DATA_SOURCES.md):
- Product pages embed a schema.org JSON-LD block (@type Product with
  name / image / offers.price / offers.availability) — `parse_json_ld`.
- Search/category pages are Next.js: product data streams inside the
  RSC payload (`self.__next_f.push([1, "..."])` chunks) in the page
  HTML — `parse_rsc_stream` unescapes the chunks and walks the
  recovered objects for product-shaped dicts.

Live status from this build environment: www.zepto.com answers with an
AWS WAF challenge (HTTP 202, `x-amzn-waf-action: challenge`) and a real
headless Chromium receives only the challenge shell — no RSC data. The
API host (api.zepto.co.in) is reachable but its search paths are
session/signature-bound. No challenge solving is implemented,
deliberately: when no payload is present, `fetch` raises and the
pipeline records a failed job and keeps serving the snapshot.

In DEMO_MODE the pipeline feeds this collector captured-shape payloads
from scraper/fixtures/ through `parse_payload` instead of `fetch`.
"""

import json
import re

from .base import (
    BaseCollector,
    RawListing,
    find_product_listings,
    listing_from_dict,
)
from .html_fallback import extract_listings_from_html

SEARCH_URL = "https://www.zepto.com/search?query={query}"
BASE_URL = "https://www.zepto.com"
# Zepto's JSON search API host. Reachable, but its search paths are
# session/signature-bound (tokens are minted by solving the WAF
# challenge in a real session), so anonymous calls are refused — the
# collector attempts it first (it is the cleanest contract where a
# session legitimately exists) and falls back to the page payloads.
API_SEARCH_URL = "https://api.zepto.co.in/api/v1/search"

_LD_JSON_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
    re.S | re.I,
)
_RSC_PUSH_RE = re.compile(r"self\.__next_f\.push\(\[1,(.*?)\]\)", re.S)


def _json_ld_products(node) -> list[dict]:
    """Collect @type=Product objects from a parsed JSON-LD block,
    including @graph wrappers."""
    out: list[dict] = []
    if isinstance(node, dict):
        if node.get("@type") == "Product":
            out.append(node)
        for value in node.values():
            out += _json_ld_products(value)
    elif isinstance(node, list):
        for value in node:
            out += _json_ld_products(value)
    return out


def _balanced_objects(text: str, max_object_chars: int = 65536) -> list[dict]:
    """Scan text for balanced {...} substrings that parse as JSON
    objects. RSC streams are not one JSON document, so objects are
    recovered individually; unparseable candidates are skipped."""
    objects: list[dict] = []
    i = 0
    while i < len(text):
        start = text.find("{", i)
        if start < 0:
            break
        depth = 0
        in_string = False
        escaped = False
        end = None
        for j in range(start, min(len(text), start + max_object_chars)):
            ch = text[j]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        if end is None:
            i = start + 1
            continue
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            objects.append(parsed)
            i = end + 1
        else:
            i = start + 1
    return objects


class ZeptoCollector(BaseCollector):
    platform_name = "Zepto"

    def parse_payload(self, payload: dict) -> list[RawListing]:
        """Parse a captured search-response payload into RawListings
        (the DEMO_MODE fixture shape)."""
        listings = []
        for item in payload.get("products", []):
            listings.append(
                RawListing(
                    platform=self.platform_name,
                    name=item["name"],
                    price=float(item["price"]),
                    mrp=float(item["mrp"]) if item.get("mrp") else None,
                    in_stock=bool(item.get("in_stock", True)),
                    image_url=item.get("image_url"),
                    source_url=item.get("source_url"),
                    delivery_eta_minutes=item.get("delivery_eta_minutes"),
                    raw=item,
                )
            )
        return listings

    def parse_json_ld(self, html: str) -> list[RawListing]:
        """Parse schema.org JSON-LD Product blocks from a Zepto page."""
        listings: list[RawListing] = []
        for block in _LD_JSON_RE.findall(html):
            try:
                data = json.loads(block)
            except json.JSONDecodeError:
                continue
            for product in _json_ld_products(data):
                offers = product.get("offers") or {}
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                merged = {
                    "name": product.get("name"),
                    "price": offers.get("price"),
                    "availability": offers.get("availability"),
                    "image": product.get("image"),
                    "url": offers.get("url") or product.get("url"),
                }
                listing = listing_from_dict(self.platform_name, merged, BASE_URL)
                if listing is not None:
                    listings.append(listing)
        return listings

    def parse_rsc_stream(self, html: str) -> list[RawListing]:
        """Recover listings from a Next.js RSC stream embedded in the
        page HTML: unescape the __next_f push chunks, recover the JSON
        objects inside, and walk them for product-shaped dicts."""
        chunks: list[str] = []
        for raw in _RSC_PUSH_RE.findall(html):
            try:
                chunks.append(json.loads(raw))
            except (json.JSONDecodeError, TypeError):
                continue
        if not chunks:
            return []
        text = "".join(c for c in chunks if isinstance(c, str))
        listings: list[RawListing] = []
        seen: set[tuple[str, float]] = set()
        for obj in _balanced_objects(text):
            for listing in find_product_listings(obj, self.platform_name, BASE_URL):
                key = (listing.name, listing.price)
                if key not in seen:
                    seen.add(key)
                    listings.append(listing)
        return listings

    def parse_page(self, html: str) -> list[RawListing]:
        """Structured payloads first (RSC stream, then JSON-LD), then
        the BeautifulSoup HTML fallback (microdata / DOM JSON-LD) for
        pages that carry products in markup instead of payloads."""
        return (
            self.parse_rsc_stream(html)
            or self.parse_json_ld(html)
            or extract_listings_from_html(html, self.platform_name, BASE_URL)
        )

    def fetch_search_api(self, query: str) -> list[RawListing]:
        """The requests-based JSON API path, with pagination: follow
        the payload's next-page cursor until it runs out. Raises
        HttpFetchError when the API refuses the call (the expected
        outcome for anonymous, session-less requests)."""

        def page(cursor: str | None) -> dict:
            params = {"query": query}
            if cursor:
                params["page_token"] = cursor
            return self.fetcher.get_json(API_SEARCH_URL, params=params)

        return self.fetch_paginated(page)

    def fetch(self, query: str) -> list[RawListing]:
        cached = self.cache.get(f"zepto:{query}")
        if cached is not None:
            return self.parse_payload(cached)
        # Path 1: the JSON search API via requests (paginated).
        try:
            listings = self.fetch_search_api(query)
            if listings:
                self._cache_listings(query, listings)
                return listings
        except Exception:  # noqa: BLE001 — API refusal is expected; fall through
            pass
        # Path 2: the public search page in a real browser.
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "playwright is not installed; run the pipeline in DEMO_MODE "
                "or install scraper requirements"
            ) from exc

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(SEARCH_URL.format(query=query), timeout=30000)
            page.wait_for_timeout(2500)
            html = page.content()
            browser.close()
        listings = self.parse_page(html)
        if not listings:
            raise RuntimeError(
                "Zepto page carried no parseable product payload (AWS WAF "
                "challenge shell); snapshot data remains in effect"
            )
        self._cache_listings(query, listings)
        return listings

    def _cache_listings(self, query: str, listings: list[RawListing]) -> None:
        self.cache.put(
            f"zepto:{query}",
            {
                "products": [
                    {
                        "name": l.name,
                        "price": l.price,
                        "mrp": l.mrp,
                        "in_stock": l.in_stock,
                        "image_url": l.image_url,
                        "source_url": l.source_url,
                        "delivery_eta_minutes": l.delivery_eta_minutes,
                    }
                    for l in listings
                ]
            },
        )
