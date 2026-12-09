"""Blinkit collector.

Real payload shape (documented in docs/DATA_SOURCES.md): Blinkit's web
app server-renders its catalog state into the search/product page HTML
as `window.grofers.PRELOADED_STATE = {...}`; product objects inside that
tree carry name / price / mrp / image fields. `parse_preloaded_state`
extracts the state object and walks it for product-shaped dicts.

Live status from this build environment: blinkit.com answers with a
Cloudflare 403 geo-fence (India-only service; this VM's egress is in the
US) in both plain HTTP and a real headless Chromium — see
docs/DATA_SOURCES.md for the captured evidence. No CAPTCHA solving,
fingerprint spoofing or proxy rotation is implemented, deliberately:
when the state object is absent (bot wall / error page), `fetch` raises
and the pipeline records a failed job and keeps serving the snapshot.

In DEMO_MODE the pipeline feeds this collector captured-shape payloads
from scraper/fixtures/ through `parse_payload` instead of `fetch`.
"""

import json

from .base import BaseCollector, RawListing, find_product_listings

SEARCH_URL = "https://www.blinkit.com/s/?q={query}"
BASE_URL = "https://www.blinkit.com"
_STATE_MARKER = "window.grofers.PRELOADED_STATE"


def _extract_state(html: str) -> dict | None:
    """Pull the PRELOADED_STATE object literal out of the page HTML by
    brace-matching from the first '{' after the assignment (the object
    contains nested objects and strings, so a regex cut would corrupt
    it)."""
    marker_at = html.find(_STATE_MARKER)
    if marker_at < 0:
        return None
    start = html.find("{", marker_at)
    if start < 0:
        return None
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(html)):
        ch = html[i]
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
                try:
                    return json.loads(html[start : i + 1])
                except json.JSONDecodeError:
                    return None
    return None


class BlinkitCollector(BaseCollector):
    platform_name = "Blinkit"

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

    def parse_preloaded_state(self, html: str) -> list[RawListing]:
        """Parse a real Blinkit page's HTML via its PRELOADED_STATE."""
        state = _extract_state(html)
        if state is None:
            return []
        return find_product_listings(state, self.platform_name, BASE_URL)

    def fetch(self, query: str) -> list[RawListing]:
        cached = self.cache.get(f"blinkit:{query}")
        if cached is not None:
            return self.parse_payload(cached)
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "playwright is not installed; run the pipeline in DEMO_MODE "
                "or install scraper requirements"
            ) from exc

        # Live path: load the public search page and read the
        # server-rendered state out of the HTML. Kept intentionally
        # plain — if Blinkit serves its geo-fence/bot wall, the state is
        # absent, this raises, and the pipeline records a failed job
        # while the snapshot keeps serving (by design).
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(SEARCH_URL.format(query=query), timeout=30000)
            page.wait_for_timeout(2500)
            html = page.content()
            browser.close()
        listings = self.parse_preloaded_state(html)
        if not listings:
            raise RuntimeError(
                "Blinkit page carried no PRELOADED_STATE product data "
                "(geo-fence / bot wall); snapshot data remains in effect"
            )
        self.cache.put(
            f"blinkit:{query}",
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
        return listings
