"""Pipeline: collect -> match -> (upsert into product_prices).

DEMO_MODE (default): reads captured payloads from fixtures/, runs the
real matching code against a small in-memory catalog, and prints what
*would* be upserted. This proves the parse/match path end-to-end without
live access to Blinkit/Zepto.

Live mode (--live): calls each collector's fetch_with_retry; failures are
reported per platform (the API keeps serving the last good snapshot).

Run:
    python -m scraper.pipeline              # DEMO_MODE
    python -m scraper.pipeline --live milk  # live attempt for one query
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
    all_listings += load_fixture(BlinkitCollector, "blinkit_sample.json")
    all_listings += load_fixture(ZeptoCollector, "zepto_sample.json")
    results = match_listings(all_listings, DEMO_CATALOG)
    for r in results:
        print(
            f"[{r['platform']}] {r['listing']!r} ₹{r['price']} -> "
            f"{r['matched_product']!r} (score {r['score']}, {r['decision']})"
        )
    matched = sum(1 for r in results if r["decision"] == "auto")
    print(f"\nDEMO_MODE: {len(results)} listings, {matched} auto-matched, "
          f"{len(results) - matched} review/new. No database writes in demo.")


def run_live(query: str) -> None:
    for collector in (BlinkitCollector(), ZeptoCollector()):
        try:
            listings = collector.fetch_with_retry(query)
            print(f"[{collector.platform_name}] fetched {len(listings)} listings")
        except RuntimeError as exc:
            print(f"[{collector.platform_name}] FAILED: {exc}")


if __name__ == "__main__":
    if "--live" in sys.argv:
        idx = sys.argv.index("--live")
        run_live(sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "milk")
    else:
        run_demo()
