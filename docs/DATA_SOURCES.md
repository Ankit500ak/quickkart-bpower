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

## Product images — real packshots, fetched from this environment

Prices could not be fetched live from this US-egress VM (above), but
product **images** could. On 9 Dec 2026 all 17 seeded products were
given real photographs, shipped locally in
`apps/web/public/products/<slug>.jpg|png` and wired in via the seed's
`PRODUCT_IMAGES` map. A photo is a product-level visual only — it
never changes a price row's `source` label, and no price was taken
from an image listing.

### Methods tried, measured from this VM

| Method | Result |
|---|---|
| **Blinkit CDN direct** (`cdn.grofers.com`, real URLs recovered from the search index, e.g. the Amul Taaza listing `prid/561270`) | **Blocked.** Cloudflare 403 ("Attention Required") for plain HTTP, browser headers, and the `cdn-cgi/image` resize variant alike — the CDN host is bot-walled from this egress, not just the storefront. Headless Chromium could not even open a tunnel through this VM's egress proxy. |
| **Zepto CDN direct** (`cdn.zeptonow.com`) | **Works.** Unlike the `zepto.com` storefront (AWS WAF), the image CDN serves files directly — the Tata Sampann Toor Dal packshot below came from Zepto itself in 1.33s. Only one seeded product's Zepto CDN URL was recoverable from the index, so this lane alone could not cover the catalog. |
| **Search-index discovery + retailer-CDN fetch (the method used)** | **Fastest workable.** A search-engine image index is queried per product (~0.7s/search); it returns the original image URL on whatever CDN hosts the packshot — Zepto, Swiggy Instamart, BigBasket (`bbassets`), Amazon's media CDN, and smaller retailer CDNs all serve files to this egress. Each candidate was downloaded, magic-byte-checked and eyeballed against the seeded product/pack size before acceptance (one rejection: an "eggs" result that was a photo of *empty* cartons). **17/17 products, ~1.7s average per image, ~30s of fetching in total.** |
| **Third-party scraper APIs** (DataBlue Blinkit Product/Scraper API, api.sh Blinkit Search) | Report-only: both return images + prices as JSON, but both need an account, an API key and paid credits. Not signed up for; not needed for images. They remain an option if live *prices* are ever wanted without an Indian connection. |
| **India-side collector run** (Ankit's Docker, `--live`) | Still the fallback — and the only route that produces genuine `live` **price** rows. |

Every accepted image was then **verified product-by-product**: the
downloaded file was looked at and checked against the seeded product
— same brand, same variant, same pack size (pack text read off the
photo where printed: "SALTED" + the 100 g listing for the butter,
"1Kg" on the Madhur pouch, "Masala" + the 70 g serve line on the
Maggi pack, "45 gm" on the Nescafé Classic listing, "1 kg" on the
Tata Sampann pack, "12 EGGS" on the egg carton). Two candidates were
**rejected** in this pass and re-fetched: an Amul Butter shot that
turned out to be the green **unsalted export** pack, and an eggs shot
that showed empty cartons rather than eggs. A wrong photo is worse
than the drawn illustration, so anything unverifiable would have
stayed on the SVG fallback — in the event, all 17 verified.

### Category tile images

The category rail's tiles (`apps/web/public/categories/<slug>.jpg`)
are crops of the same verified packshots — no new fetches and no
illustrations: Amul Taaza milk (Dairy, Bread & Eggs), the tomato
photograph (Fruits & Vegetables), Aashirvaad atta (Atta, Rice & Dal),
the Fortune Sunlite pouch, cropped to drop the listing's side banner
(Masala, Oil & More), the Maggi pack (Snacks & Instant Food), and a
2×2 collage of the milk/tomato/atta/Maggi crops for "All".

### Per-product image provenance (fetched 9 Dec 2026)

| Product | CDN host | Fetch | Source URL |
|---|---|---|---|
| Amul Taaza Toned Milk | m.media-amazon.com | 0.79s | https://m.media-amazon.com/images/I/81jBZSGusFL._AC_SL384_.jpg |
| Tata Salt | m.media-amazon.com | 0.88s | https://m.media-amazon.com/images/I/614mm2hYHyL._AC_SL640_.jpg |
| Aashirvaad Shudh Chakki Atta | cdn.justgotochef.com | 2.12s | https://cdn.justgotochef.com/uploads/1534421707-Aashirvaad-Shudh%20Chakki%20Atta-Front.jpg?w=268&h=274&fit=crop |
| Fortune Sun Lite Sunflower Oil | cdn.dotpe.in | 2.82s | http://cdn.dotpe.in/longtail/store-items/8254871/nOlCrthI.jpeg |
| Maggi Masala Noodles | m.media-amazon.com | 1.19s | https://m.media-amazon.com/images/I/71T0QfFl+3L.jpg |
| Amul Curd | instamart-media-assets.swiggy.com | 1.53s | https://instamart-media-assets.swiggy.com/swiggy/image/upload/fl_lossy,f_auto,q_auto,w_1200,h_630/NI_CATALOG/IMAGES/CIW/2024/3/21/b9e49037-6d14-4e8f-bfc2-fa822b6d1b7f_curd_2Z098URK36_AL1.png |
| Amul Butter | osmcart.in | 1.54s | https://osmcart.in/storage/2023/11/amul-butter-salted-100g-1.jpg |
| Farm Eggs | 131268224.cdn6.editmysite.com | 0.86s | https://131268224.cdn6.editmysite.com/uploads/1/3/1/2/131268224/s988596285247667158_p2114_i1_w960.jpeg |
| India Gate Basmati Rice | cdn.freshngreen.online | 2.06s | https://cdn.freshngreen.online/assets/uploads/product/7271.jpg |
| Tata Sampann Toor Dal | cdn.zeptonow.com | 1.33s | https://cdn.zeptonow.com/production///tr:w-640,ar-1000-1000,pr-true,f-auto,q-80/cms/product_variant/685d8745-e4d5-4a1f-a459-7115bd4d1891.jpeg |
| Madhur Sugar | www.bbassets.com | 4.13s | https://www.bbassets.com/media/uploads/p/xl/244096_6-madhur-sugar-refined.jpg |
| Onion | thefreshdelivery.co.uk | 1.78s | http://thefreshdelivery.co.uk/cdn/shop/products/onions1_1200x1200.jpg?v=1752549599 |
| Potato | m.media-amazon.com | 0.84s | https://m.media-amazon.com/images/I/41ZptAiD3EL.jpg |
| Robusta Banana | www.bbassets.com | 3.16s | https://www.bbassets.com/media/uploads/p/xxl/10000027-4_6-fresho-banana-robusta.jpg |
| Nescafe Classic Instant Coffee | bd-live-21.slatic.net | 2.97s | https://bd-live-21.slatic.net/kf/S252540ee00b44c5cae31c154610ed45cF.jpg |
| Tomato | d31f1ehqijlcua.cloudfront.net | 1.14s | https://d31f1ehqijlcua.cloudfront.net/n/f/8/0/9/f809b0252923a750abef0b544b69ff0c1ec9c51a_FreshVegetables_499775_04.jpg |
| Spinach | cdn.prod.website-files.com | 0.8s | https://cdn.prod.website-files.com/62305b652c19ea5fafa8152f/64147b484ddd3ffc3d88c25e_%E0%B9%84%E0%B8%A1%E0%B9%88%E0%B8%A1%E0%B8%B7%E0%B8%8A%E0%B8%B7%E0%B9%88%E0%B8%AD%20(768%20%C3%97%201024px)%20(5).jpg |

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
