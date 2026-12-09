"""Compare-surface additions from the audit: per-platform delivery ETA
on every price row (the brief treats delivery time as part of the
"price") and the min/max price-range filter.
"""

from decimal import Decimal


def _search(client, **params):
    resp = client.get("/api/v1/compare/search", params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _product(body, name_part):
    return next(r for r in body["results"] if name_part in r["name"])


def test_every_seeded_price_row_carries_delivery_eta(client):
    body = _search(client, q="Amul Taaza")
    milk = _product(body, "Amul Taaza")
    by_platform = {p["platform"]: p for p in milk["prices"]}
    # Seed values: the platforms' advertised ballparks at seed time.
    assert by_platform["Blinkit"]["delivery_eta_minutes"] == 10
    assert by_platform["Zepto"]["delivery_eta_minutes"] == 8
    assert by_platform["QuickKart"]["delivery_eta_minutes"] == 15


def test_eta_present_on_detail_and_lowest_board(client):
    body = _search(client, q="Tata Salt")
    salt = _product(body, "Tata Salt")
    detail = client.get(f"/api/v1/compare/products/{salt['product_id']}")
    assert detail.status_code == 200
    assert all(
        p["delivery_eta_minutes"] is not None for p in detail.json()["prices"]
    )

    board = client.get("/api/v1/compare/lowest")
    assert board.status_code == 200
    for result in board.json()["results"]:
        for row in result["prices"]:
            assert row["delivery_eta_minutes"] in (8, 10, 15)


def _lowest(body, name_part):
    return Decimal(str(_product(body, name_part)["lowest_price"]))


def test_price_range_max_bound(client):
    body = _search(client, max_price=30)
    names = {r["name"] for r in body["results"]}
    assert "Tata Salt" in names  # best 26
    assert "Maggi Masala Noodles" in names  # best 14
    assert "Amul Taaza Toned Milk" not in names  # best 32 > 30
    assert all(
        Decimal(str(r["lowest_price"])) <= 30 for r in body["results"]
    )


def test_price_range_min_bound(client):
    body = _search(client, min_price=100)
    names = {r["name"] for r in body["results"]}
    assert "Aashirvaad Shudh Chakki Atta" in names  # best 259
    assert "Fortune Sun Lite Sunflower Oil" in names  # best 142
    assert "Tata Salt" not in names  # best 26 < 100
    assert all(
        Decimal(str(r["lowest_price"])) >= 100 for r in body["results"]
    )


def test_price_range_both_bounds(client):
    body = _search(client, min_price=25, max_price=35)
    assert _lowest(body, "Tata Salt") == Decimal("26")
    assert _lowest(body, "Amul Taaza") == Decimal("32")
    names = {r["name"] for r in body["results"]}
    assert "Maggi Masala Noodles" not in names  # 14 < 25
    assert "Madhur Sugar" not in names  # 44 > 35


def test_price_range_applies_after_platform_filter(client):
    # Onion's Zepto price (29) is within range, but filtered to Blinkit
    # its best is 32 — the range judges the rows actually shown.
    body = _search(client, platform="Blinkit", max_price=30)
    names = {r["name"] for r in body["results"]}
    assert "Onion" not in names
    assert "Tata Salt" in names  # Blinkit 28


def test_price_range_inverted_is_400(client):
    resp = client.get(
        "/api/v1/compare/search", params={"min_price": 100, "max_price": 10}
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "invalid_price_range"
    resp = client.get(
        "/api/v1/compare/search", params={"min_price": -5}
    )
    assert resp.status_code == 422
