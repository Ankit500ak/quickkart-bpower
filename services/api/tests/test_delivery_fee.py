"""Delivery fee (real-world gap #6): flat fee + free-delivery
threshold, quoted in the cart, stored on the order, included in the
amount charged — and never part of commission math."""

import uuid
from decimal import Decimal

ADDRESS = {
    "name": "Demo Customer",
    "phone": "9876543210",
    "line1": "221, MG Road",
    "city": "Gurugram",
    "pincode": "122001",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _money(value) -> Decimal:
    return Decimal(str(value))


def _fresh_customer(client) -> str:
    """A brand-new customer (session fixtures share one DB, so the
    seeded demo customer's cart would leak between tests)."""
    email = f"fee-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Fee Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _add_product(client, token, search, qty=1):
    results = client.get("/api/v1/products", params={"search": search}).json()[
        "results"
    ]
    product = next(p for p in results if search.split()[0] in p["name"])
    resp = client.post(
        "/api/v1/cart/items",
        json={"product_id": product["id"], "qty": qty},
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    return product


def _checkout(client, token, method="cod"):
    resp = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": method},
        headers=_auth(token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_cart_quotes_fee_below_threshold(client):
    token = _fresh_customer(client)
    # Amul Taaza milk ₹33 — below the ₹149 free-delivery threshold.
    _add_product(client, token, "Amul Taaza")
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    assert _money(cart["total"]) == Decimal("33.00")
    assert _money(cart["delivery_fee"]) == Decimal("25.00")
    assert _money(cart["payable_total"]) == Decimal("58.00")


def test_cart_fee_free_above_threshold(client):
    token = _fresh_customer(client)
    # Fortune oil ₹142 + Amul milk ₹33 = ₹175 ≥ ₹149 → free delivery.
    _add_product(client, token, "Fortune")
    _add_product(client, token, "Amul Taaza")
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    assert _money(cart["total"]) == Decimal("175.00")
    assert _money(cart["delivery_fee"]) == Decimal("0")
    assert _money(cart["payable_total"]) == Decimal("175.00")


def test_empty_cart_has_no_fee(client):
    token = _fresh_customer(client)
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    assert _money(cart["delivery_fee"]) == Decimal("0")
    assert _money(cart["payable_total"]) == Decimal("0")


def test_order_stores_fee_and_total_includes_it(client):
    token = _fresh_customer(client)
    _add_product(client, token, "Amul Taaza")
    order = _checkout(client, token)
    assert _money(order["delivery_fee"]) == Decimal("25.00")
    assert _money(order["total_amount"]) == Decimal("58.00")
    subtotal_sum = sum(_money(s["subtotal"]) for s in order["sub_orders"])
    # Reconciliation: total == items + fee.
    assert _money(order["total_amount"]) == subtotal_sum + _money(
        order["delivery_fee"]
    )
    # The payment attempt charges the full payable amount.
    assert _money(order["payments"][0]["amount"]) == Decimal("58.00")


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_fee_never_enters_commission_math(client):
    admin_token = _login(client, "admin@demo.in")
    token = _fresh_customer(client)
    # ₹33 milk @10% commission: commission stays ₹3.30 even though the
    # customer paid ₹58 (fee included in the charge, not the split).
    _add_product(client, token, "Amul Taaza")
    _checkout(client, token)
    settlements = client.get(
        "/api/v1/admin/settlements", headers=_auth(admin_token)
    ).json()
    fresh = next(
        v for v in settlements["vendors"] if v["store_name"] == "Fresh Farms Daily"
    )
    # Settlements accumulate across the session DB; assert this order's
    # slice by re-deriving from a delta is overkill — instead check the
    # vendor-order view economics for the placed sub-order directly.
    order = client.get("/api/v1/orders", headers=_auth(token)).json()[0]
    sub_id = order["sub_orders"][0]["id"]
    detail = client.get(
        f"/api/v1/admin/orders/{order['id']}", headers=_auth(admin_token)
    ).json()
    sub = next(s for s in detail["sub_orders"] if s["id"] == sub_id)
    assert _money(sub["subtotal"]) == Decimal("33.00")
    assert _money(sub["commission_amount"]) == Decimal("3.30")
    assert _money(sub["vendor_payout"]) == Decimal("29.70")
    assert _money(fresh["gross"]) >= Decimal("33.00")
