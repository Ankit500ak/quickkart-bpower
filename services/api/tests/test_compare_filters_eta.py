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
