# Data sources — where the prices come from, honestly

QuickKart compares prices across **Blinkit**, **Zepto** and its **own
marketplace**. Every price row in `product_prices` carries a `source`
label, and the UI renders it as a badge — **LIVE** only for
`source = 'live'`, **SNAPSHOT** for everything else — plus a
**Source ↗** link to the exact product page the row came from whenever
one is known. This document records what was actually attempted, what
blocked it, and how genuine live rows are produced.

## Labels

| `source` | Meaning |
|---|---|
| `live` | Captured from the platform by a collector run in that run — price, image and product-page URL all come from the platform payload. |
| `scraper` | Written by the pipeline from fixture/demo data (DEMO_MODE or `--demo-db`). Real pipeline code, demonstration data. |
| `seed` | Loaded by the seed script: the assignment brief's own sample table plus common staples, stamped with the actual seed-run time. |
| `vendor` | The marketplace's own price row, maintained by the vendor's product CRUD. |

Nothing in the demo database is labelled `live`, because nothing in
this build environment could be fetched live — see below. Faking that
label would be trivial and is deliberately not done.

## What was attempted from this build environment

This VM's internet egress is in **New York, US**. Both platforms are
India-only services.

### Blinkit

- Attempted: `GET https://www.blinkit.com/s/?q=<query>` (plain HTTP and
  a real headless Chromium via Playwright).
- Result: **Cloudflare 403** in both cases — a geo-fence, not a parsing
  problem. Blinkit does not serve its catalog outside India.
- Payload shape the collector targets (documented from Blinkit's web
  app): search/product pages server-render their catalog state as
  `window.grofers.PRELOADED_STATE = {...}` in the HTML; product objects
  inside carry `name` / `price` / `mrp` / `image_url` / `product_url`.
  `BlinkitCollector.parse_preloaded_state` extracts that object
  (brace-matched, not regex-cut) and walks it for product-shaped dicts.

### Zepto

- Attempted: `GET https://www.zepto.com/search?query=<query>` (plain
  HTTP and headless Chromium), and the API host `api.zepto.co.in`.
- Result: **AWS WAF challenge** — HTTP 202 with
  `x-amzn-waf-action: challenge`; a real browser receives only the
  challenge shell, no product data. The API host is reachable but its
  search paths are session/signature-bound (they require tokens minted
  by solving that challenge in a real session).
- Payload shapes the collector targets: product pages embed a
  schema.org **JSON-LD** block (`@type: Product`, `offers.price`,
  `offers.availability`) — `ZeptoCollector.parse_json_ld`; search pages
  are Next.js and stream product data in the **RSC payload**
  (`self.__next_f.push([1, "..."])` chunks) — `parse_rsc_stream`
  unescapes the chunks, recovers the JSON objects and walks them.

### What is NOT implemented, deliberately

No CAPTCHA/WAF solving, no fingerprint spoofing, no proxy rotation, no
geo-fence circumvention. When a fetch is blocked, the collector raises,
the pipeline writes a `price_fetch_jobs` row with `status = 'failed'`
and the reason, and the last good snapshot keeps serving. The admin
overview shows those failed jobs — the block is visible in the product,
not hidden.

## How genuine live rows are produced

Run the same collector from an **Indian connection** — e.g. the
project owner's machine, or the Docker stack running in India:

```bash
# from the repo root, with the API/database up (docker compose up)
python -m scraper.pipeline --live milk
```

For each platform the run:

1. Loads the public search page in headless Chromium (Playwright).
2. Parses the real payload (PRELOADED_STATE for Blinkit; RSC stream,
   falling back to JSON-LD, for Zepto). If the payload is absent the
   run is recorded as failed — no row is written.
3. Matches each listing to the canonical catalog with
   `scraper/matching.py`: identical pack-size fingerprint **and**
   token similarity ≥ 0.90 auto-matches; 0.75–0.90 is flagged for
   review and never force-written; below that is a new product.
4. Upserts `product_prices` with the platform's own `price`, `mrp`,
   `image_url` and the product-page `source_url`, stamped
   `fetched_at = now` and `source = 'live'`, and writes the
   `price_fetch_jobs` audit row (found/matched counts).

From that point the UI shows the row with a green **LIVE** badge and a
**Source ↗** link, so anyone can open the platform page and verify the
price and image directly — which is exactly what the labels are for.

## Parser tests without live access

The parsers are covered by tests in
`services/api/tests/test_scraper_pipeline.py`, running on clearly
labelled **synthetic reconstructions** of the payload shapes in
`scraper/fixtures/` (see that folder's README — no fixture is a genuine
capture). A genuine capture, once available from an Indian connection,
drops in next to them and runs through the same parsers unchanged.

## Transport layers (how a fetch actually happens)

Each collector tries its paths in order, cheapest first:

1. **JSON API via `requests`** (`HttpFetcher` in
   `scraper/collectors/base.py`) — Zepto's search API host, paginated
   via `BaseCollector.fetch_paginated` (next-page cursor following,
   cross-page de-duplication). Anonymous calls are session/signature-
   bound and refused; the refusal is an `HttpFetchError`, not data.
2. **Plain page GET via `requests`** (Blinkit) → PRELOADED_STATE
   parsing, then the BeautifulSoup fallback.
3. **Headless Chromium (Playwright)** for the fully rendered page →
   the same parsers, plus the **BeautifulSoup fallback**
   (`scraper/collectors/html_fallback.py`: schema.org microdata and
   DOM-located JSON-LD) when the structured payloads are absent.

All transports share one token-bucket rate limiter per collector
(20 req/min), retry transient failures with exponential backoff, and
fail fast on 403/202 (a bot wall does not change its mind when the
identical request is repeated).

## Scheduled refresh

Refresh is a *trigger plus an audit trail*, not a hidden daemon:

- **`POST /api/v1/scraper/run`** (admin-only) runs the pipeline now:
  `{"mode": "demo"}` upserts the fixture payloads as `source='scraper'`;
  `{"mode": "live", "query": "milk"}` attempts a genuine fetch and
  writes `source='live'` rows — or `failed` job rows with the reason.
- Every run writes a `price_fetch_jobs` row; the admin overview and
  `GET /api/v1/admin/fetch-jobs` are the freshness feed.
- Wire it to any scheduler. Cron example (every 30 minutes, matching
  the design in `docs/SCRAPER_APPROACH.md`):

```cron
*/30 * * * * curl -s -X POST https://<host>/api/v1/scraper/run \
  -H "Authorization: Bearer <admin-jwt>" \
  -H "Content-Type: application/json" \
  -d '{"mode": "live", "query": "milk"}'
```

  The CLI equivalent for a worker box is
  `python -m scraper.pipeline --live milk` on the same schedule.
