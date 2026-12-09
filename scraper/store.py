"""Database write path for the pipeline: match listings against the
canonical catalog and upsert rows into `product_prices`, recording every
run in `price_fetch_jobs`.

Source labelling is the honesty contract of this project:
- `source='live'` is written ONLY for listings that came from a genuine
  platform fetch in the same run.
- Fixture-driven runs (DEMO_MODE data) write `source='scraper'`.
Callers choose the label; this module never upgrades one.

Matching reuses scraper/matching.py unchanged: a listing auto-matches a
product when the pack-size fingerprint is identical and the token
similarity is >= 0.90. 'review' / 'new' listings are counted in the job
row but never force-written.
"""

import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "api"))

from scraper.collectors.base import RawListing  # noqa: E402
from scraper.matching import classify, match_score  # noqa: E402


def _catalog(db) -> list[tuple[object, str]]:
    """(product, matchable_name) pairs: the canonical name plus its
    structured pack size, e.g. 'Amul Taaza Toned Milk 500 ml'."""
    from sqlalchemy import select

    from app.models.catalog import Product

    products = list(db.scalars(select(Product)))
    return [(p, f"{p.name} {p.quantity_label}".strip()) for p in products]


def upsert_listings(db, platform_name: str, listings: list[RawListing], source: str) -> tuple[int, int]:
    """Upsert auto-matched listings into product_prices for one
    platform. Returns (items_found, items_matched)."""
    from sqlalchemy import select

    from app.models.catalog import Platform, ProductPrice

    platform = db.scalar(select(Platform).where(Platform.name == platform_name))
    if platform is None:
        raise ValueError(f"unknown platform: {platform_name}")

    catalog = _catalog(db)
    matched = 0
    for listing in listings:
        scored = sorted(
            ((match_score(listing.name, name), product) for product, name in catalog),
            key=lambda pair: pair[0],
            reverse=True,
        )
        if not scored or classify(scored[0][0]) != "auto":
            continue
        product = scored[0][1]
        row = db.scalar(
            select(ProductPrice).where(
                ProductPrice.product_id == product.id,
                ProductPrice.platform_id == platform.id,
            )
        )
        now = datetime.now(timezone.utc)
        is_new = row is None
        if is_new:
            row = ProductPrice(
                product_id=product.id,
                platform_id=platform.id,
                price=Decimal(str(listing.price)),
                source=source,
                fetched_at=now,
            )
            db.add(row)
        before = (row.price, row.mrp)
        row.price = Decimal(str(listing.price))
        row.mrp = Decimal(str(listing.mrp)) if listing.mrp is not None else None
        row.in_stock = listing.in_stock
        if listing.delivery_eta_minutes is not None:
            row.delivery_eta_minutes = listing.delivery_eta_minutes
        row.image_url = listing.image_url
        row.source_url = listing.source_url
        row.source = source
        row.fetched_at = now
        if is_new or (row.price, row.mrp) != before:
            # Keep the price-change trail: the current row is
            # overwritten, the history is not (gaps build).
            from app.services.pricing import record_price_history

            db.flush()
            record_price_history(db, row)
        matched += 1
    db.flush()
    return len(listings), matched


def record_run(db, platform_name: str, listings: list[RawListing], source: str):
    """Write one price_fetch_jobs audit row + the upserts, atomically."""
    from sqlalchemy import select

    from app.models.catalog import Platform
    from app.models.jobs import PriceFetchJob

    platform = db.scalar(select(Platform).where(Platform.name == platform_name))
    if platform is None:
        raise ValueError(f"unknown platform: {platform_name}")
    started = datetime.now(timezone.utc)
    job = PriceFetchJob(
        platform_id=platform.id, status="running", started_at=started
    )
    db.add(job)
    db.flush()
    found, matched = upsert_listings(db, platform_name, listings, source)
    job.items_found = found
    job.items_matched = matched
    job.status = "done"
    job.finished_at = datetime.now(timezone.utc)
    db.commit()
    return job


def record_failure(db, platform_name: str, error: str) -> None:
    """Record a failed run (e.g. the platform's bot wall) so the admin
    freshness panel shows the attempt and its reason, while the last
    good snapshot keeps serving."""
    from sqlalchemy import select

    from app.models.catalog import Platform
    from app.models.jobs import PriceFetchJob

    platform = db.scalar(select(Platform).where(Platform.name == platform_name))
    if platform is None:
        return
    now = datetime.now(timezone.utc)
    db.add(
        PriceFetchJob(
            platform_id=platform.id,
            status="failed",
            error=error[:500],
            started_at=now,
            finished_at=now,
        )
    )
    db.commit()
