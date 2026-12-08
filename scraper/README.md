# Scraper / data pipeline

Standalone package. See `docs/SCRAPER_APPROACH.md` for the full design
and the honest live-vs-simulated boundary.

## Run

```bash
cd <repo root>
python -m scraper.pipeline            # DEMO_MODE: fixtures -> matching -> report
python -m scraper.pipeline --live milk  # best-effort live fetch (usually blocked
                                        # by the platforms' anti-bot systems)
```

## Layout

- `collectors/base.py` — `BaseCollector` (rate limit, retry/backoff, file cache), `RawListing`
- `collectors/blinkit.py`, `collectors/zepto.py` — Playwright collectors + fixture parsers
- `matching.py` — name normalisation, pack-size extraction, token matching with thresholds
- `pipeline.py` — collect → match → report/upsert driver
- `fixtures/` — captured sample payloads used by DEMO_MODE

## What is live vs simulated

- Matching, parsing, rate limiting, caching, retry: **real code, runs today**.
- DEMO_MODE data: **captured sample payloads** (fixtures), labelled as such.
- Live fetching from production Blinkit/Zepto: **best-effort only** — both
  platforms actively block automated access, and no circumvention is
  implemented. In production this interface is where a licensed/partner
  feed would plug in.
