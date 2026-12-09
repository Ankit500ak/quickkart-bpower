"""Vendor order visibility + sub-order status updates (Task 2 vendor
functions the audit found missing): a vendor lists/views ONLY their own
sub-orders and moves them through the fulfilment state machine;
cross-vendor access is a 403, anonymous is a 401, and the parent order
status rolls up from its sub-orders.
"""

from decimal import Decimal

import pytest

ADDRESS = {
    "name": "Demo Customer",
    "phone": "9999999999",
    "line1": "1 Demo Street",
    "city": "Jaipur",
    "pincode": "302001",
}


def _login(client, email, password="demo1234"):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _money(value) -> Decimal:
    return Decimal(str(value))


@pytest.fixture(scope="module")
def fresh_token(client):
    return _login(client, "vendor@demo.in")  # Fresh Farms Daily


@pytest.fixture(scope="module")
def daily_token(client):
    return _login(client, "vendor2@demo.in")  # Daily Needs Store


def _clear_cart(client, token):
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    for item in cart["items"]:
        client.delete(f"/api/v1/cart/items/{item['id']}", headers=_auth(token))


def _place_order(client, token, searches):
    _clear_cart(client, token)
    for search in searches:
        results = client.get(
            "/api/v1/products", params={"search": search}
        ).json()["results"]
        product = next(p for p in results if search.split()[0] in p["name"])
        resp = client.post(
            "/api/v1/cart/items",
            json={"product_id": product["id"], "qty": 1},
            headers=_auth(token),
        )
        assert resp.status_code == 200, resp.text
    placed = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": "card"},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


@pytest.fixture(scope="module")
def mixed_order(client, customer_token):
    """One order spanning both approved vendors: milk (Fresh Farms,
    ₹33 @10%) + oil (Daily Needs, ₹142 @12%)."""
    return _place_order(client, customer_token, ["Amul Taaza", "Fortune"])


def _sub_for(order, store_name):
    return next(s for s in order["sub_orders"] if s["vendor_store"] == store_name)


def test_vendor_orders_require_auth_and_vendor_role(client, customer_token):
    assert client.get("/api/v1/vendor/orders").status_code == 401
    resp = client.get("/api/v1/vendor/orders", headers=_auth(customer_token))
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "role_forbidden"


def test_vendor_sees_only_own_sub_orders(client, fresh_token, daily_token, mixed_order):
    fresh_sub = _sub_for(mixed_order, "Fresh Farms Daily")
    daily_sub = _sub_for(mixed_order, "Daily Needs Store")

    fresh_list = client.get(
        "/api/v1/vendor/orders", headers=_auth(fresh_token)
    ).json()
    fresh_ids = {s["id"] for s in fresh_list}
    assert fresh_sub["id"] in fresh_ids
    assert daily_sub["id"] not in fresh_ids

    daily_list = client.get(
        "/api/v1/vendor/orders", headers=_auth(daily_token)
    ).json()
    daily_ids = {s["id"] for s in daily_list}
    assert daily_sub["id"] in daily_ids
    assert fresh_sub["id"] not in daily_ids


def test_vendor_order_detail_carries_customer_city_and_amounts(
    client, fresh_token, mixed_order
):
    fresh_sub = _sub_for(mixed_order, "Fresh Farms Daily")
    resp = client.get(
        f"/api/v1/vendor/orders/{fresh_sub['id']}", headers=_auth(fresh_token)
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["order_id"] == mixed_order["id"]
    # The vendor view masks the customer's email (red-team I-02):
    # name + delivery city only.
    assert "customer_email" not in body
    assert body["customer_city"] == "Jaipur"
    assert body["customer_name"] == "Demo Customer"
    assert body["payment_status"] == "pending"
    assert _money(body["subtotal"]) == Decimal("33.00")
    assert _money(body["commission_amount"]) == Decimal("3.30")
    assert _money(body["vendor_payout"]) == Decimal("29.70")
    assert len(body["items"]) == 1
    assert body["items"][0]["name"] == "Amul Taaza Toned Milk"
    assert body["items"][0]["qty"] == 1


def test_cross_vendor_order_access_is_403(client, fresh_token, daily_token, mixed_order):
    daily_sub = _sub_for(mixed_order, "Daily Needs Store")
    resp = client.get(
        f"/api/v1/vendor/orders/{daily_sub['id']}", headers=_auth(fresh_token)
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "not_your_sub_order"

    resp = client.patch(
        f"/api/v1/vendor/orders/{daily_sub['id']}/status",
        json={"status": "confirmed"},
        headers=_auth(fresh_token),
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "not_your_sub_order"

    missing = client.get(
        "/api/v1/vendor/orders/00000000-0000-0000-0000-000000000000",
        headers=_auth(daily_token),
    )
    assert missing.status_code == 404


def test_invalid_status_transition_rejected(client, daily_token, mixed_order):
    daily_sub = _sub_for(mixed_order, "Daily Needs Store")
    # placed -> delivered skips the machine's intermediate states.
    resp = client.patch(
        f"/api/v1/vendor/orders/{daily_sub['id']}/status",
        json={"status": "delivered"},
        headers=_auth(daily_token),
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "invalid_status_transition"


def test_status_walk_updates_sub_order_and_parent(
    client, customer_token, fresh_token
):
    order = _place_order(client, customer_token, ["Amul Taaza"])
    sub = _sub_for(order, "Fresh Farms Daily")
    assert sub["status"] == "placed"

    for target in ("confirmed", "shipped", "delivered"):
        resp = client.patch(
            f"/api/v1/vendor/orders/{sub['id']}/status",
            json={"status": target},
            headers=_auth(fresh_token),
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == target

    # Single-vendor order: the parent status follows the sub-order.
    parent = client.get(
        f"/api/v1/orders/{order['id']}", headers=_auth(customer_token)
    ).json()
    assert parent["status"] == "delivered"

    # delivered is terminal.
    resp = client.patch(
        f"/api/v1/vendor/orders/{sub['id']}/status",
        json={"status": "cancelled"},
        headers=_auth(fresh_token),
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "invalid_status_transition"
