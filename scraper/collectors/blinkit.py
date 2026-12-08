"""Blinkit collector (Playwright skeleton).

Status: complete interface + fixture parser; the live path opens
Blinkit's public search page in headless Chromium and extracts rendered
listings. Against production Blinkit this will typically hit their bot
wall (Cloudflare / location gating) — that behaviour is expected and is
documented in docs/SCRAPER_APPROACH.md rather than worked around. No
CAPTCHA solving or fingerprint spoofing is implemented, deliberately.

In DEMO_MODE the pipeline feeds this collector captured payloads from
scraper/fixtures/ through `parse_payload` instead of `fetch`.
"""

import json

from .base import BaseCollector, RawListing

SEARCH_URL = "https://www.blinkit.com/s/?q={query}"


class BlinkitCollector(BaseCollector):
    platform_name = "Blinkit"

    def parse_payload(self, payload: dict) -> list[RawListing]:
        """Parse a captured search-response payload into RawListings."""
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
                    raw=item,
                )
            )
        return listings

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

        # Live path: render the public search page and read the DOM.
        # Kept intentionally plain — if Blinkit serves a bot wall, this
        # raises and the pipeline records a failed job (by design).
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(SEARCH_URL.format(query=query), timeout=30000)
            page.wait_for_timeout(2500)
            cards = page.query_selector_all("[data-testid='product-card']")
            if not cards:
                browser.close()
                raise RuntimeError(
                    "Blinkit returned no product cards (likely bot wall or "
                    "location gate); snapshot data remains in effect"
                )
            payload = {"products": []}
            for card in cards:
                text = card.inner_text().splitlines()
                payload["products"].append({"name": text[0], "price": 0, "raw_text": text})
            browser.close()
        self.cache.put(f"blinkit:{query}", json.loads(json.dumps(payload)))
        return self.parse_payload(payload)
