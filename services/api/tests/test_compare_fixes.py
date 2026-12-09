"""Regression tests for the TEST_REPORT low defects D-3 and D-6, plus
the live-source price-row fields (image_url / source_url / source='live').

- D-3: a pending vendor's products must not leak into price comparison.
- D-6: `lowest_price` must be computed over the rows the platform filter
  actually returns, not over every platform.
"""

from decimal import Decimal

from sqlalchemy import select

from app.db.base import SessionLocal
from app.models.catalog import Platform, Product, ProductPrice


def _search(client, **params):
    resp = client.get("/api/v1/compare/search", params=params)
    assert resp.status_code == 200
    return resp.json()


def test_d3_pending_vendor_products_hidden_from_compare_search(client):
    for query in ("tomato", "spinach"):
        body = _search(client, q=query)
        assert body["count"] == 0, body
    everything = _search(client)
    names = {r["name"] for r in everything["results"]}
    assert "Tomato" not in names
    assert "Spinach" not in names


def test_d3_pending_vendor_products_hidden_from_lowest_board(client):
    resp = client.get("/api/v1/compare/lowest")
    assert resp.status_code == 200
    names = {r["name"] for r in resp.json()["results"]}
    assert "Tomato" not in names
    assert "Spinach" not in names


def test_d3_pending_vendor_product_detail_is_404(client):
    db = SessionLocal()
    try:
        tomato = db.scalar(select(Product).where(Product.name == "Tomato"))
        assert tomato is not None
        product_id = tomato.id
    finally:
        db.close()
    resp = client.get(f"/api/v1/compare/products/{product_id}")
    assert resp.status_code == 404


def test_d6_lowest_price_respects_platform_filter(client):
    blinkit = _search(client, q="milk", platform="Blinkit")
    assert blinkit["count"] == 1
    result = blinkit["results"][0]
    assert [p["platform"] for p in result["prices"]] == ["Blinkit"]
    # The summary must describe the Blinkit row (₹34), not Zepto's ₹32.
    assert str(result["lowest_price"]) == "34.00"
    assert result["prices"][0]["is_lowest"] is True

    zepto = _search(client, q="milk", platform="Zepto")
    assert str(zepto["results"][0]["lowest_price"]) == "32.00"

    unfiltered = _search(client, q="milk")
    assert str(unfiltered["results"][0]["lowest_price"]) == "32.00"


def test_live_source_row_fields_round_trip(client):
    """A price row written by the live collector path (source='live',
    with the listing's image and verifiable source URL) is served
    unchanged by the compare API. The row is restored afterwards so the
    shared seed state is untouched."""
    db = SessionLocal()
    try:
        milk = db.scalar(select(Product).where(Product.name.like("Amul Taaza%")))
        zepto = db.scalar(select(Platform).where(Platform.name == "Zepto"))
        row = db.scalar(
            select(ProductPrice).where(
                ProductPrice.product_id == milk.id,
                ProductPrice.platform_id == zepto.id,
            )
        )
        original = (row.source, row.image_url, row.source_url)
        row.source = "live"
        row.image_url = "https://cdn.example.com/listings/amul-milk-500ml.jpg"
        row.source_url = "https://www.zepto.com/search?query=amul%20taaza%20milk"
        db.commit()
    finally:
        db.close()

    try:
        body = _search(client, q="milk")
        zepto_row = next(
            p
            for p in body["results"][0]["prices"]
            if p["platform"] == "Zepto"
        )
        assert zepto_row["source"] == "live"
        assert zepto_row["image_url"].endswith("amul-milk-500ml.jpg")
        assert zepto_row["source_url"].startswith("https://www.zepto.com/")
    finally:
        db = SessionLocal()
        try:
            row.source, row.image_url, row.source_url = original
            db.commit()
        finally:
            db.close()


def test_priceless_product_of_approved_vendor_hidden_from_search(client):
    """An approved vendor's product with NO price rows must not render
    as an empty comparison card (found live 10 Dec 2026: the pending
    vendor was approved in the live DB, so its price-less products
    passed is_public and surfaced with prices=[]). The storefront
    list already requires a price row; search now matches it."""
    from app.models.users import Vendor

    db = SessionLocal()
    try:
        fresh = db.scalar(select(Vendor).where(Vendor.store_name == "Fresh Farms Daily"))
        assert fresh is not None and fresh.status == "approved"
        ghost = Product(
            name="Priceless Ghost Product",
            brand="Ghost",
            vendor_id=fresh.id,
            quantity_value=Decimal("1"),
            quantity_unit="pc",
            is_active=True,
        )
        db.add(ghost)
        db.commit()
        ghost_id = ghost.id
    finally:
        db.close()
    try:
        body = _search(client, q="priceless ghost")
        assert body["count"] == 0, body
        everything = _search(client)
        names = {r["name"] for r in everything["results"]}
        assert "Priceless Ghost Product" not in names
    finally:
        db = SessionLocal()
        try:
            row = db.get(Product, ghost_id)
            if row is not None:
                db.delete(row)
                db.commit()
        finally:
            db.close()
