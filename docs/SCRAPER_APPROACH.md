# Scraper / Data-Collection Approach

## The honest position

Blinkit and Zepto actively block automated scraping (Cloudflare checks, dynamic rendering, location-gated catalogs, terms that prohibit automated access). **This project implements no anti-bot circumvention** — no CAPTCHA solving, no fingerprint spoofing, no proxy rotation. The assignment brief itself asks for data from "permitted data sources" and automation "where browser automation is permitted"; the design follows that line.

## Layered design

1. **Seed / snapshot data (what the demo runs on).** Realistic catalog and price rows loaded by `services/api/app/seed/`. Every price row carries `source` and `fetched_at`, so freshness display works identically whatever the source.
2. **Collector skeleton (`scraper/collectors/`).** `BaseCollector` provides a token-bucket rate limiter, exponential-backoff retries, a file cache (URL + location key, 30 min TTL) and a `fetch → parse → RawListing` contract. `blinkit.py` / `zepto.py` are Playwright-based collectors that read a platform's public search page where permitted; against production sites they will typically hit the bot wall — that is expected and documented, not hidden.
3. **DEMO_MODE.** The pipeline runs end-to-end against sample payloads in `scraper/fixtures/`, proving the parse → match → upsert path without live access. The collectors also parse the platforms' real payload shapes (Blinkit `PRELOADED_STATE`, Zepto JSON-LD/RSC) and write genuine `source='live'` rows when run from an Indian connection — see `docs/DATA_SOURCES.md` for what blocks live fetches from this build environment and how a live run works.
4. **Product matching (`scraper/matching.py`).** Normalise names (case, punctuation, unit standardisation: `500 ml` / `500ml` / `0.5 L` → 500 ml), then fingerprint on `(name tokens, quantity_value, quantity_unit)` so 500 ml never matches 1 L, and variant words (e.g. "Toned" vs "Full Cream") act as discriminators. Fuzzy fallback: token-set similarity ≥ 0.9 auto-matches, 0.75–0.9 is logged for manual review, below that creates a new product. Unmatched listings are never force-matched.
5. **Pipeline + freshness.** `pipeline.py`: collect → match → upsert into `product_prices` → write a `price_fetch_jobs` audit row. In production this would run on a schedule (cron, every ~30 min per platform) and, realistically, be fed by a licensed/partner feed plugged into the same collector interface. If a refresh fails, the platform keeps serving the last good snapshot with its age displayed — it never fabricates a fresher timestamp.
