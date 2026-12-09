"""Collector transport tests (audit Task 1 'expected knowledge' gaps):
the requests-based HttpFetcher, paginated API collection, the
BeautifulSoup HTML fallback extractor, and the admin /scraper/run
refresh trigger. Everything runs offline — fake sessions and the
labelled synthetic fixtures; no live platform is contacted.
"""

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from scraper.collectors.base import (  # noqa: E402
    HttpFetchError,
    HttpFetcher,
    TokenBucket,
)
from scraper.collectors.blinkit import BlinkitCollector  # noqa: E402
from scraper.collectors.html_fallback import extract_listings_from_html  # noqa: E402
from scraper.collectors.zepto import ZeptoCollector  # noqa: E402

FIXTURES = REPO_ROOT / "scraper" / "fixtures"


class _FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class _FakeSession:
    """Minimal requests.Session stand-in: routes by a handler fn."""

    def __init__(self, handler):
        self.handler = handler
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.handler(url, params or {})


def _fetcher(session) -> HttpFetcher:
    # Huge token bucket: the limiter must not slow the test suite.
    return HttpFetcher(
        limiter=TokenBucket(rate_per_minute=100_000), session=session
    )


def test_http_fetcher_get_json():
    session = _FakeSession(
        lambda url, params: _FakeResponse(200, {"ok": True, "n": 3})
    )
    fetcher = _fetcher(session)
    assert fetcher.get_json("https://example.com/api") == {"ok": True, "n": 3}


def test_http_fetcher_bot_wall_fails_fast():
    session = _FakeSession(lambda url, params: _FakeResponse(403))
    fetcher = _fetcher(session)
    with pytest.raises(HttpFetchError, match="bot wall"):
        fetcher.get_text("https://example.com/blocked")
    # 403 is not retried — the identical request would change nothing.
    assert len(session.calls) == 1


_PAGE_1 = {
    "products": [
        {"name": "Amul Taaza Toned Milk 500ml", "price": 34, "mrp": 38},
        {"name": "Tata Salt 1kg", "price": 28, "mrp": 30},
    ],
    "next_page_token": "page-2",
}
_PAGE_2 = {
    "products": [
        {"name": "Tata Salt 1kg", "price": 28, "mrp": 30},  # boundary repeat
        {"name": "Maggi Masala Noodles 70 g", "price": 15, "mrp": 15},
    ]
}


def test_zepto_search_api_walks_pagination_and_dedupes():
    def handler(url, params):
        if params.get("page_token") == "page-2":
            return _FakeResponse(200, _PAGE_2)
        return _FakeResponse(200, _PAGE_1)

    collector = ZeptoCollector()
    collector.fetcher = _fetcher(_FakeSession(handler))
    listings = collector.fetch_search_api("milk")
    by_name = {l.name: l for l in listings}
    assert len(listings) == 3  # salt appears on both pages, counted once
    assert by_name["Amul Taaza Toned Milk 500ml"].price == 34
    assert by_name["Maggi Masala Noodles 70 g"].price == 15
    assert all(l.platform == "Zepto" for l in listings)


def test_beautifulsoup_fallback_extracts_microdata_and_json_ld():
    html = (FIXTURES / "microdata_demo.html").read_text()
    listings = extract_listings_from_html(html, "Blinkit", "https://www.blinkit.com")
    by_name = {l.name: l for l in listings}
    # Microdata milk + salt (the JSON-LD salt is the same (name, price)
    # and de-duplicates); the Organization block is not a product.
    assert len(listings) == 2
    milk = by_name["Amul Taaza Toned Milk 500 ml"]
    assert milk.price == 34
    assert milk.image_url.endswith("amul-milk.jpg")
    assert milk.source_url.endswith("/prid/160")
    assert by_name["Tata Salt 1 kg"].price == 26


def test_collectors_fall_back_to_beautifulsoup_path():
    html = (FIXTURES / "microdata_demo.html").read_text()
    blinkit = BlinkitCollector().parse_html_fallback(html)
    assert {l.name for l in blinkit} == {
        "Amul Taaza Toned Milk 500 ml",
        "Tata Salt 1 kg",
    }
    # Zepto's parse_page reaches the same fallback when no RSC/JSON-LD
    # regex payload is present (the fixture's JSON-LD is found by the
    # BS4 DOM pass here).
    zepto = ZeptoCollector().parse_page(html)
    assert "Tata Salt 1 kg" in {l.name for l in zepto}


def _login(client, email, password="demo1234"):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_scraper_run_requires_admin(client, customer_token):
    assert client.post("/api/v1/scraper/run", json={}).status_code == 401
    resp = client.post(
        "/api/v1/scraper/run",
        json={},
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert resp.status_code == 403


def test_scraper_run_demo_mode_writes_audited_jobs(client):
    admin = _login(client, "admin@demo.in")
    resp = client.post(
        "/api/v1/scraper/run",
        json={"mode": "demo"},
        headers={"Authorization": f"Bearer {admin}"},
    )
    assert resp.status_code == 200, resp.text
    jobs = resp.json()
    assert {j["platform"] for j in jobs} == {"Blinkit", "Zepto"}
    assert all(j["status"] == "done" for j in jobs)
    assert all(j["items_found"] > 0 for j in jobs)

    # The runs are visible in the admin freshness feed afterwards.
    feed = client.get(
        "/api/v1/admin/fetch-jobs",
        headers={"Authorization": f"Bearer {admin}"},
    )
    assert feed.status_code == 200
    assert len(feed.json()) >= 2
