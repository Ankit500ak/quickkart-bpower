# Scraper / data pipeline

Standalone package. See `docs/SCRAPER_APPROACH.md` for the full design
and the honest live-vs-simulated boundary.

## Run

```bash
cd <repo root>
python -m scraper.pipeline            # DEMO_MODE: fixtures -> matching -> report
python -m scraper.pipeline --demo-db  # fixture run written to the DB
                                      # (source='scraper' + price_fetch_jobs rows)
python -m scraper.pipeline --live milk  # genuine live fetch attempt; success is
                                        # upserted as source='live', a block is
                                        # recorded as a failed job (see
                                        # docs/DATA_SOURCES.md for why this
                                        # environment cannot fetch live)
```

`DATABASE_URL` selects the target database, exactly as for the API.

## Layout

- `collectors/base.py` — `BaseCollector` (rate limit, retry/backoff, file cache), `RawListing`, and the alias-tolerant payload walker (`find_product_listings`)
- `collectors/blinkit.py` — fixture parser + `parse_preloaded_state` for Blinkit's real server-rendered `window.grofers.PRELOADED_STATE` payload
- `collectors/zepto.py` — fixture parser + `parse_json_ld` (schema.org product blocks) and `parse_rsc_stream` (Next.js `__next_f` chunks) for Zepto's real page payloads
- `matching.py` — name normalisation, pack-size extraction, token matching with thresholds
- `store.py` — DB write path: match → upsert `product_prices` → `price_fetch_jobs` audit row (also `record_failure` for blocked runs)
- `pipeline.py` — collect → match → report/upsert driver
- `fixtures/` — demo payloads + labelled synthetic reconstructions of the real payload shapes (see `fixtures/README.md` — no fixture is a genuine capture)

## What is live vs simulated

- Matching, parsing, rate limiting, caching, retry: **real code, runs today**.
- DEMO_MODE data: **captured sample payloads** (fixtures), labelled as such.
- Live fetching from production Blinkit/Zepto: **best-effort only** — both
  platforms actively block automated access, and no circumvention is
  implemented. In production this interface is where a licensed/partner
  feed would plug in.
