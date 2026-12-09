"""Pipeline: collect -> match -> upsert into product_prices.

Modes:
- DEMO_MODE (default): reads captured-shape payloads from fixtures/,
  runs the real matching code against a small in-memory catalog, and
  prints what *would* be upserted. Proves the parse/match path
  end-to-end without live access to Blinkit/Zepto.
- --demo-db: the same fixture listings, but matched against the real
  database catalog and upserted with source='scraper', with a
  price_fetch_jobs audit row per platform. (Fixture data is never
  labelled 'live'.)
- --live <query>: a genuine fetch attempt per platform. Successful
  listings are upserted with source='live'; a blocked fetch records a
  'failed' job row with the reason and the snapshot keeps serving.

Run (DATABASE_URL selects the target DB, same as the API):
    python -m scraper.pipeline                 # DEMO_MODE report
    python -m scraper.pipeline --demo-db       # fixture run into the DB
    python -m scraper.pipeline --live milk     # live attempt + DB write
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scraper.collectors.base import RawListing  # noqa: E402
from scraper.collectors.blinkit import BlinkitCollector  # noqa: E402
from scraper.collectors.zepto import ZeptoCollector  # noqa: E402
from scraper.matching import classify, match_score  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# Canonical catalog names the matcher runs against in DEMO_MODE
# (in the full system these come from the products table).
DEMO_CATALOG = [
    "Amul Taaza Toned Milk 500 ml",
    "Tata Salt 1 kg",
    "Aashirvaad Shudh Chakki Atta 5 kg",
    "Fortune Sun Lite Sunflower Oil 1 L",
    "Maggi Masala Noodles 70 g",
]

COLLECTORS = (BlinkitCollector, ZeptoCollector)
FIXTURE_FILES = {
    "Blinkit": "blinkit_sample.json",
    "Zepto": "zepto_sample.json",
}


def load_fixture(collector_cls, filename: str) -> list[RawListing]:
    payload = json.loads((FIXTURES / filename).read_text())
    return collector_cls().parse_payload(payload)


def match_listings(listings: list[RawListing], catalog: list[str]) -> list[dict]:
    results = []
    for listing in listings:
        scored = [(match_score(listing.name, name), name) for name in catalog]
        scored.sort(reverse=True)
        best_score, best_name = scored[0] if scored else (0.0, None)
        results.append(
            {
                "platform": listing.platform,
                "listing": listing.name,
                "price": listing.price,
                "matched_product": best_name if best_score > 0 else None,
                "score": round(best_score, 3),
                "decision": classify(best_score),
            }
        )
    return results


def run_demo() -> None:
    all_listings: list[RawListing] = []
    for collector_cls in COLLECTORS:
        all_listings += load_fixture(
            collector_cls, FIXTURE_FILES[collector_cls.platform_name]
        )
    results = match_listings(all_listings, DEMO_CATALOG)
    for r in results:
        print(
            f"[{r['platform']}] {r['listing']!r} ₹{r['price']} -> "
            f"{r['matched_product']!r} (score {r['score']}, {r['decision']})"
        )
    matched = sum(1 for r in results if r["decision"] == "auto")
    print(f"\nDEMO_MODE: {len(results)} listings, {matched} auto-matched, "
          f"{len(results) - matched} review/new. No database writes in demo.")


def _db_session():
    from app.db.base import SessionLocal

    return SessionLocal()


def run_demo_db() -> None:
    from scraper.store import record_run

    db = _db_session()
    try:
        for collector_cls in COLLECTORS:
            listings = load_fixture(
                collector_cls, FIXTURE_FILES[collector_cls.platform_name]
            )
            job = record_run(
                db, collector_cls.platform_name, listings, source="scraper"
            )
            print(
                f"[{collector_cls.platform_name}] job {job.id}: "
                f"{job.items_found} found, {job.items_matched} matched "
                f"(source='scraper' — fixture data, not live)"
            )
    finally:
        db.close()


def run_live(query: str) -> None:
    from scraper.store import record_failure, record_run

    db = _db_session()
    try:
        for collector in (BlinkitCollector(), ZeptoCollector()):
            try:
                listings = collector.fetch_with_retry(query)
            except RuntimeError as exc:
                record_failure(db, collector.platform_name, str(exc))
                print(f"[{collector.platform_name}] FAILED (job recorded): {exc}")
                continue
            job = record_run(db, collector.platform_name, listings, source="live")
            print(
                f"[{collector.platform_name}] job {job.id}: "
                f"{job.items_found} found, {job.items_matched} matched "
                f"(source='live')"
            )
    finally:
        db.close()


if __name__ == "__main__":
    if "--live" in sys.argv:
        idx = sys.argv.index("--live")
        run_live(sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "milk")
    elif "--demo-db" in sys.argv:
        run_demo_db()
    else:
        run_demo()
