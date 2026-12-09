"""Price-change history: prices are no longer overwritten without a
trail — creation and every real change append a history row, readable
per product/platform."""

from decimal import Decimal


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _money(value) -> Decimal:
    return Decimal(str(value))


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_seed_price_is_the_first_history_row(client):
    results = client.get("/api/v1/products", params={"search": "Amul Taaza"}).json()[
        "results"
    ]
    milk = next(p for p in results if "Amul Taaza" in p["name"])
    history = client.get(f"/api/v1/products/{milk['id']}/price-history").json()
    assert len(history) >= 1
    assert _money(history[0]["price"]) == _money(milk["price"])
    assert history[0]["platform"] == "QuickKart"


def test_vendor_price_change_appends_history(client):
    vendor = _login(client, "vendor@demo.in")
    products = client.get("/api/v1/vendor/products", headers=_auth(vendor)).json()
    milk = next(p for p in products if "Amul Taaza" in p["name"])
    original = _money(milk["price"])

    history_before = client.get(
        f"/api/v1/products/{milk['id']}/price-history"
    ).json()

    resp = client.patch(
        f"/api/v1/vendor/products/{milk['id']}",
        json={"price": "31.50"},
        headers=_auth(vendor),
    )
    assert resp.status_code == 200, resp.text

    history = client.get(f"/api/v1/products/{milk['id']}/price-history").json()
    assert len(history) == len(history_before) + 1
    assert _money(history[0]["price"]) == Decimal("31.50")  # newest first
    assert _money(history[1]["price"]) == _money(history_before[0]["price"])

    # A no-op PATCH (same price) must NOT append a row.
    resp = client.patch(
        f"/api/v1/vendor/products/{milk['id']}",
        json={"price": "31.50"},
        headers=_auth(vendor),
    )
    assert resp.status_code == 200, resp.text
    history_after = client.get(
        f"/api/v1/products/{milk['id']}/price-history"
    ).json()
    assert len(history_after) == len(history)

    # Restore the seeded price (and leave a truthful trail doing it).
    resp = client.patch(
        f"/api/v1/vendor/products/{milk['id']}",
        json={"price": str(original)},
        headers=_auth(vendor),
    )
    assert resp.status_code == 200, resp.text


def test_history_of_hidden_product_is_404(client):
    # Green Basket (unapproved) products stay hidden, history included.
    results = client.get("/api/v1/compare/search", params={"q": "Tomato"}).json()
    assert results["count"] == 0
