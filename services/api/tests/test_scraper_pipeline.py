"""Collector parser tests (against the clearly-labelled synthetic
fixtures in scraper/fixtures/ — see that folder's README: no fixture is
a genuine capture) and the pipeline's DB write path (upsert +
price_fetch_jobs), exercised with source='scraper' because the data
comes from fixtures, never 'live'.
"""

import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from app.db.base import SessionLocal  # noqa: E402
from app.models.catalog import Platform, Product, ProductPrice  # noqa: E402
from app.models.jobs import PriceFetchJob  # noqa: E402
from scraper.collectors.blinkit import BlinkitCollector  # noqa: E402
from scraper.collectors.zepto import ZeptoCollector  # noqa: E402
from scraper.store import record_failure, record_run  # noqa: E402

FIXTURES = REPO_ROOT / "scraper" / "fixtures"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_blinkit_preloaded_state_parser():
    listings = BlinkitCollector().parse_preloaded_state(
        _read("blinkit_preloaded_demo.html")
    )
    by_name = {l.name: l for l in listings}
    # The sale banner has a name but no price — not a listing.
    assert "Diwali Sale" not in by_name
    milk = by_name["Amul Taaza Toned Milk 500ml"]
    assert milk.price == 34 and milk.mrp == 38
    assert milk.image_url and milk.image_url.endswith("pro_160.jpg")
    assert milk.source_url == (
        "https://www.blinkit.com/prn/amul-taaza-toned-milk/prid/160"
    )
    # The 1 L variant is a separate listing (pack size discriminates).
    assert by_name["Amul Taaza Toned Milk 1L"].price == 66
    assert by_name["Tata Salt 1kg"].in_stock is False


def test_zepto_json_ld_parser():
    listings = ZeptoCollector().parse_json_ld(_read("zepto_product_demo.html"))
    assert len(listings) == 1
    listing = listings[0]
    assert listing.name == "Amul Taaza Toned Milk 500 ml"
    assert listing.price == 32
    assert listing.in_stock is True  # schema.org/InStock
    assert listing.source_url and "zepto.com" in listing.source_url
    assert listing.image_url and listing.image_url.endswith(".jpg")


def test_zepto_rsc_stream_parser():
    listings = ZeptoCollector().parse_rsc_stream(_read("zepto_rsc_demo.html"))
    by_name = {l.name: l for l in listings}
    assert by_name["Tata Salt 1 kg"].price == 26  # sellingPrice alias
    assert by_name["Tata Salt 1 kg"].mrp == 30
    assert by_name["Maggi Masala Noodles 70 g"].price == 15


def _price_row(db, product_name: str, platform_name: str) -> ProductPrice:
    return db.scalar(
        select(ProductPrice)
        .join(Product, ProductPrice.product_id == Product.id)
        .join(Platform, ProductPrice.platform_id == Platform.id)
        .where(Product.name == product_name, Platform.name == platform_name)
    )


def test_record_run_upserts_and_audits():
    listings = BlinkitCollector().parse_preloaded_state(
        _read("blinkit_preloaded_demo.html")
    )
    db = SessionLocal()
    watched = [
        ("Amul Taaza Toned Milk", "Blinkit"),
        ("Tata Salt", "Blinkit"),
    ]
    originals = {}
    try:
        for product_name, platform_name in watched:
            row = _price_row(db, product_name, platform_name)
            originals[(product_name, platform_name)] = (
                row.price,
                row.mrp,
                row.in_stock,
                row.source,
                row.image_url,
                row.source_url,
                row.fetched_at,
            )
        job = record_run(db, "Blinkit", listings, source="scraper")
        job_id = job.id
        assert job.status == "done"
        assert job.items_found == 3
        # 500 ml milk + salt auto-match; the 1 L variant must not
        # force-match the 500 ml product (pack-size hard rule).
        assert job.items_matched == 2

        milk_row = _price_row(db, "Amul Taaza Toned Milk", "Blinkit")
        assert milk_row.source == "scraper"  # fixture data — never 'live'
        assert milk_row.image_url.endswith("pro_160.jpg")
        assert "blinkit.com" in milk_row.source_url
    finally:
        for (product_name, platform_name), values in originals.items():
            row = _price_row(db, product_name, platform_name)
            (
                row.price,
                row.mrp,
                row.in_stock,
                row.source,
                row.image_url,
                row.source_url,
                row.fetched_at,
            ) = values
        job_row = db.get(PriceFetchJob, job_id)
        if job_row is not None:
            db.delete(job_row)
        db.commit()
        db.close()


def test_record_failure_writes_failed_job():
    db = SessionLocal()
    try:
        record_failure(db, "Zepto", "AWS WAF challenge (HTTP 202)")
        job = db.scalar(
            select(PriceFetchJob)
            .join(Platform, PriceFetchJob.platform_id == Platform.id)
            .where(Platform.name == "Zepto")
            .order_by(PriceFetchJob.created_at.desc())
        )
        assert job.status == "failed"
        assert "WAF" in job.error
        db.delete(job)
        db.commit()
    finally:
        db.close()
