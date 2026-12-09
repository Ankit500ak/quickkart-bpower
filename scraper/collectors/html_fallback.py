"""BeautifulSoup HTML fallback extractor.

The primary parsers target each platform's structured payloads
(PRELOADED_STATE, RSC stream, JSON-LD via regex). This is the
documented fallback for when a page carries its product data in the
HTML itself — the brief's named approach ("HTML parsing using
BeautifulSoup"):

1. **Microdata** — elements with `itemtype=".../Product"` and
   `itemprop` name / price / availability / image children
   (schema.org markup many catalog pages still ship).
2. **JSON-LD via the DOM** — `<script type="application/ld+json">`
   blocks located with BeautifulSoup (rather than regex) and walked
   for @type=Product objects.

It deliberately does NOT guess at visual CSS-class layouts: class
names are build artefacts that change per deploy, while microdata and
JSON-LD are published contracts. If neither is present the extractor
returns [] and the caller records a failed fetch — an empty result is
honest, a hallucinated one is not.
"""

import json
import re

from .base import RawListing, listing_from_dict

_PRODUCT_ITEMTYPE = re.compile(r"schema\.org/Product$")


def _text(node) -> str | None:
    if node is None:
        return None
    content = node.get("content")
    if isinstance(content, str) and content.strip():
        return content.strip()
    text = node.get_text(strip=True)
    return text or None


def _microdata_listings(soup, platform: str, base_url: str) -> list[RawListing]:
    listings: list[RawListing] = []
    for node in soup.find_all(attrs={"itemtype": _PRODUCT_ITEMTYPE}):
        name = _text(node.find(attrs={"itemprop": "name"}))
        price_node = node.find(attrs={"itemprop": "price"})
        price_text = _text(price_node)
        if price_text is not None:
            price_text = price_text.replace("₹", "").replace(",", "").strip()
        image_node = node.find(attrs={"itemprop": "image"})
        image = None
        if image_node is not None:
            image = image_node.get("content") or image_node.get("src")
        availability = _text(node.find(attrs={"itemprop": "availability"}))
        url_node = node.find(attrs={"itemprop": "url"})
        url = None
        if url_node is not None:
            url = url_node.get("href") or url_node.get("content")
        listing = listing_from_dict(
            platform,
            {
                "name": name,
                "price": price_text,
                "image": image,
                "url": url,
                "availability": availability,
            },
            base_url,
        )
        if listing is not None:
            listings.append(listing)
    return listings


def _ld_products(node) -> list[dict]:
    """@type=Product objects inside a parsed JSON-LD block, including
    @graph wrappers (same walk the Zepto regex parser does)."""
    out: list[dict] = []
    if isinstance(node, dict):
        if node.get("@type") == "Product":
            out.append(node)
        for value in node.values():
            out += _ld_products(value)
    elif isinstance(node, list):
        for value in node:
            out += _ld_products(value)
    return out


def _json_ld_listings(soup, platform: str, base_url: str) -> list[RawListing]:
    listings: list[RawListing] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for product in _ld_products(data):
            offers = product.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            listing = listing_from_dict(
                platform,
                {
                    "name": product.get("name"),
                    "price": offers.get("price"),
                    "availability": offers.get("availability"),
                    "image": product.get("image"),
                    "url": offers.get("url") or product.get("url"),
                },
                base_url,
            )
            if listing is not None:
                listings.append(listing)
    return listings


def extract_listings_from_html(
    html: str, platform: str, base_url: str = ""
) -> list[RawListing]:
    """All listings recoverable from a page's HTML via BeautifulSoup:
    microdata first, JSON-LD second, de-duplicated by (name, price)."""
    try:
        from bs4 import BeautifulSoup
    except ImportError as exc:
        raise RuntimeError(
            "beautifulsoup4 is not installed; install services/api requirements"
        ) from exc
    soup = BeautifulSoup(html, "html.parser")
    found: list[RawListing] = []
    seen: set[tuple[str, float]] = set()
    for listing in _microdata_listings(soup, platform, base_url) + _json_ld_listings(
        soup, platform, base_url
    ):
        key = (listing.name, listing.price)
        if key not in seen:
            seen.add(key)
            found.append(listing)
    return found
