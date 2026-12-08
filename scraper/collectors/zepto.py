"""Zepto collector (Playwright skeleton).

Same contract and same honesty rules as the Blinkit collector: public
pages only, rate limited and cached, no anti-bot circumvention. Against
production Zepto the live path will typically be blocked; DEMO_MODE runs
the identical parse/match/store path against captured payloads in
scraper/fixtures/.
"""

import json

from .base import BaseCollector, RawListing

SEARCH_URL = "https://www.zepto.com/search?query={query}"


class ZeptoCollector(BaseCollector):
    platform_name = "Zepto"

    def parse_payload(self, payload: dict) -> list[RawListing]:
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
        cached = self.cache.get(f"zepto:{query}")
        if cached is not None:
            return self.parse_payload(cached)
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
            cards = page.query_selector_all("[data-testid='product-card']")
            if not cards:
                browser.close()
                raise RuntimeError(
                    "Zepto returned no product cards (likely bot wall or "
                    "location gate); snapshot data remains in effect"
                )
            payload = {"products": []}
            for card in cards:
                text = card.inner_text().splitlines()
                payload["products"].append({"name": text[0], "price": 0, "raw_text": text})
            browser.close()
        self.cache.put(f"zepto:{query}", json.loads(json.dumps(payload)))
        return self.parse_payload(payload)
