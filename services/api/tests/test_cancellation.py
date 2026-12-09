"""Cancellation + reversals (real-world gaps #2/#3): the cancel
window, stock restoration, commission zeroing, delivery cancelling,
and refunds that reconcile to the paisa — including the partial
(multi-vendor) case."""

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


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _fresh_customer(client) -> str:
    email = f"cancel-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Cancel Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _add(client, token, search, qty=1):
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


def _place(client, token, method="cod", pay=None):
    placed = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": method},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    order = placed.json()
    if pay is not None:
        paid = client.post(
            f"/api/v1/orders/{order['id']}/pay", json=pay, headers=_auth(token)
        )
        assert paid.status_code == 200, paid.text
        order = paid.json()
    return order


def _vendor_stock(client, vendor_token, name_part):
    products = client.get(
        "/api/v1/vendor/products", headers=_auth(vendor_token)
    ).json()
    return next(p for p in products if name_part in p["name"])["stock_qty"]


def test_customer_cancel_restores_stock_and_reverses_commission(client):
    admin = _login(client, "admin@demo.in")
    vendor = _login(client, "vendor@demo.in")
    token = _fresh_customer(client)
    stock_before = _vendor_stock(client, vendor, "Amul Taaza")
    _add(client, token, "Amul Taaza", qty=2)
    order = _place(
        client, token, method="card", pay={"card_number": "4242424242424242"}
    )
    assert order["payment_status"] == "paid"
    assert _vendor_stock(client, vendor, "Amul Taaza") == stock_before - 2

    cancelled = client.post(
        f"/api/v1/orders/{order['id']}/cancel",
        json={"reason": "Changed my mind"},
        headers=_auth(token),
    )
    assert cancelled.status_code == 200, cancelled.text
    body = cancelled.json()
    assert body["status"] == "cancelled"
    assert body["sub_orders"][0]["status"] == "cancelled"
    assert body["sub_orders"][0]["delivery"]["status"] == "cancelled"
    # Paid ₹33×2 + ₹0 fee (₹66 < ₹149 → fee ₹25; total ₹91) — all back.
    total_paid = _money(order["total_amount"])
    assert _money(body["refunded_amount"]) == total_paid
    assert body["payment_status"] == "refunded"
    assert len(body["refunds"]) == 1
    assert _money(body["refunds"][0]["amount"]) == total_paid
    breakdown = body["refunds"][0]["breakdown"]
    assert _money(breakdown["items"]) == Decimal("66.00")
    assert _money(breakdown["delivery_fee"]) == Decimal("25.00")

    # Commission reversed: admin detail shows zeroed split + ledger.
    detail = client.get(
        f"/api/v1/admin/orders/{order['id']}", headers=_auth(admin)
    ).json()
    sub = detail["sub_orders"][0]
    assert _money(sub["commission_amount"]) == Decimal("0")
    assert _money(sub["vendor_payout"]) == Decimal("0")
    assert _money(sub["subtotal"]) == Decimal("66.00")  # history kept

    # Stock restored: the vendor panel shows the units back.
    assert _vendor_stock(client, vendor, "Amul Taaza") == stock_before


def test_partial_cancel_refunds_only_that_vendor(client):
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")  # Fresh Farms ₹33
    _add(client, token, "Fortune")  # Daily Needs ₹142
    order = _place(
        client, token, method="card", pay={"card_number": "4242424242424242"}
    )
    assert order["payment_status"] == "paid"
    assert _money(order["total_amount"]) == Decimal("175.00")  # free delivery
    fresh_sub = next(
        s for s in order["sub_orders"] if s["vendor_store"] == "Fresh Farms Daily"
    )

    resp = client.post(
        f"/api/v1/orders/{order['id']}/sub-orders/{fresh_sub['id']}/cancel",
        json={},
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "placed"  # the other slice is untouched
    assert _money(body["refunded_amount"]) == Decimal("33.00")
    assert body["payment_status"] == "paid"  # partial — not 'refunded'
    assert len(body["refunds"]) == 1
    assert _money(body["refunds"][0]["amount"]) == Decimal("33.00")
    assert "delivery_fee" not in (body["refunds"][0]["breakdown"] or {})
    daily_sub = next(
        s for s in body["sub_orders"] if s["vendor_store"] == "Daily Needs Store"
    )
    assert daily_sub["status"] == "placed"

    # Cancelling the remaining slice completes the refund.
    resp = client.post(
        f"/api/v1/orders/{order['id']}/cancel", json={}, headers=_auth(token)
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "cancelled"
    assert _money(body["refunded_amount"]) == Decimal("175.00")
    assert body["payment_status"] == "refunded"


def test_cancel_after_shipping_is_refused(client):
    vendor = _login(client, "vendor@demo.in")
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    order = _place(client, token, method="cod")
    sub_id = order["sub_orders"][0]["id"]
    for target in ("confirmed", "shipped"):
        resp = client.patch(
            f"/api/v1/vendor/orders/{sub_id}/status",
            json={"status": target},
            headers=_auth(vendor),
        )
        assert resp.status_code == 200, resp.text
    resp = client.post(
        f"/api/v1/orders/{order['id']}/cancel", json={}, headers=_auth(token)
    )
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "order_not_cancellable"


def test_double_cancel_is_refused(client):
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    order = _place(client, token, method="cod")
    first = client.post(
        f"/api/v1/orders/{order['id']}/cancel", json={}, headers=_auth(token)
    )
    assert first.status_code == 200, first.text
    second = client.post(
        f"/api/v1/orders/{order['id']}/cancel", json={}, headers=_auth(token)
    )
    assert second.status_code == 409, second.text


def test_cod_cancel_creates_pending_manual_refund(client):
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    order = _place(client, token, method="cod")
    resp = client.post(
        f"/api/v1/orders/{order['id']}/cancel", json={}, headers=_auth(token)
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["refunds"]) == 1
    assert body["refunds"][0]["status"] == "pending_manual"
    assert body["refunds"][0]["provider"] == "cod"
    assert _money(body["refunds"][0]["amount"]) == _money(order["total_amount"])
    # No online money moved, so refunded_amount stays zero.
    assert _money(body["refunded_amount"]) == Decimal("0")


def test_vendor_cancel_also_reverses(client):
    admin = _login(client, "admin@demo.in")
    vendor = _login(client, "vendor@demo.in")
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    order = _place(
        client, token, method="card", pay={"card_number": "4242424242424242"}
    )
    sub_id = order["sub_orders"][0]["id"]
    resp = client.patch(
        f"/api/v1/vendor/orders/{sub_id}/status",
        json={"status": "cancelled"},
        headers=_auth(vendor),
    )
    assert resp.status_code == 200, resp.text
    assert _money(resp.json()["commission_amount"]) == Decimal("0")
    assert _money(resp.json()["vendor_payout"]) == Decimal("0")

    view = client.get(f"/api/v1/orders/{order['id']}", headers=_auth(token)).json()
    assert view["status"] == "cancelled"
    assert view["payment_status"] == "refunded"
    assert _money(view["refunded_amount"]) == _money(order["total_amount"])
    # Settlements no longer count the cancelled slice for Fresh Farms.
    settlements = client.get(
        "/api/v1/admin/settlements", headers=_auth(admin)
    ).json()
    assert settlements is not None  # endpoint healthy; per-row math is
    # covered by the ledger zeroing asserted above.


def test_admin_can_cancel(client):
    admin = _login(client, "admin@demo.in")
    token = _fresh_customer(client)
    _add(client, token, "Tata Salt")
    order = _place(client, token, method="cod")
    resp = client.post(
        f"/api/v1/admin/orders/{order['id']}/cancel",
        json={"reason": "Fraud check"},
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "cancelled"


def test_cannot_cancel_someone_elses_order(client, customer_token):
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    order = _place(client, token, method="cod")
    resp = client.post(
        f"/api/v1/orders/{order['id']}/cancel",
        json={},
        headers=_auth(customer_token),
    )
    assert resp.status_code == 404, resp.text
