"""Final deep-dive (10 Dec 2026) regression tests: rider-pool PII
redaction (R2-02), COD-collected refunds (R2-03), request body limit
(C-1), address validation strictness (C-2/C-3), vendor description
bound (C-4) and the sequential face of checkout idempotency (storm 6).
The parallel race faces of R2-01/storms 2/4/6 are guarded by row
locks + atomic updates and are re-verified against the live Postgres
deployment (SQLite renders FOR UPDATE as a no-op)."""

import uuid
from decimal import Decimal

ADDRESS = {
    "name": "Deep Dive Tester",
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
    email = f"deepdive-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Deep Dive Tester", "email": email, "password": "password123"},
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


def _place(client, token, method="cod"):
    placed = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": method},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_rider_pool_hides_customer_pii_until_accept(client):
    rider = _login(client, "rider@demo.in")
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    order = _place(client, token, method="cod")

    pool = client.get("/api/v1/delivery/available", headers=_auth(rider))
    assert pool.status_code == 200, pool.text
    mine = [d for d in pool.json() if d["order_id"] == order["id"]]
    assert len(mine) == 1
    entry = mine[0]
    # Pool view: area only — no phone, no street address, first name.
    assert entry["customer_name"] == "Deep"
    snapshot = entry["address_snapshot"] or {}
    assert snapshot.get("city") == "Gurugram"
    assert snapshot.get("pincode") == "122001"
    assert "phone" not in snapshot
    assert "line1" not in snapshot
    assert "name" not in snapshot

    accepted = client.post(
        f"/api/v1/delivery/{entry['id']}/accept", headers=_auth(rider)
    )
    assert accepted.status_code == 200, accepted.text
    # After acceptance the assigned partner legitimately sees it all.
    full = accepted.json()
    assert full["customer_name"] == "Deep Dive Tester"
    assert full["address_snapshot"]["phone"] == "9876543210"
    assert full["address_snapshot"]["line1"] == "221, MG Road"


def test_cod_collected_then_sibling_cancel_refunds_pending_manual(client):
    admin = _login(client, "admin@demo.in")
    rider = _login(client, "rider@demo.in")
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")  # Fresh Farms
    _add(client, token, "Fortune")  # Daily Needs
    order = _place(client, token, method="cod")

    deliveries = client.get(
        "/api/v1/admin/deliveries", headers=_auth(admin)
    ).json()
    mine = [d for d in deliveries if d["order_id"] == order["id"]]
    assert len(mine) == 2
    # The full COD amount rides on exactly one delivery (the first
    # sub-order's); deliver THAT one with cash collected, then cancel
    # the other vendor's still-placed slice.
    cash_delivery = next(d for d in mine if _money(d["cod_amount"]) > 0)
    assert _money(cash_delivery["cod_amount"]) == _money(order["total_amount"])
    other_sub_id = next(
        s["id"] for s in order["sub_orders"] if s["id"] != cash_delivery["sub_order_id"]
    )
    other_subtotal = next(
        s["subtotal"] for s in order["sub_orders"] if s["id"] == other_sub_id
    )
    did = cash_delivery["id"]
    assert (
        client.post(f"/api/v1/delivery/{did}/accept", headers=_auth(rider))
        .status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/delivery/{did}/pickup", headers=_auth(rider))
        .status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/delivery/{did}/out-for-delivery", headers=_auth(rider)
        ).status_code
        == 200
    )
    delivered = client.post(
        f"/api/v1/delivery/{did}/delivered",
        json={"cod_collected": True},
        headers=_auth(rider),
    )
    assert delivered.status_code == 200, delivered.text

    # The cash for the whole order is now in the rider's hands, so
    # cancelling the other vendor's slice DOES owe a manual payout.
    resp = client.post(
        f"/api/v1/orders/{order['id']}/sub-orders/{other_sub_id}/cancel",
        json={},
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    refunds = resp.json()["refunds"]
    assert len(refunds) == 1
    assert refunds[0]["status"] == "pending_manual"
    assert refunds[0]["provider"] == "cod"
    assert _money(refunds[0]["amount"]) == _money(other_subtotal)


def test_oversized_body_is_413(client):
    resp = client.post(
        "/api/v1/auth/login",
        content=b'{"email": "' + b"a" * 1_100_000 + b'"}',
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 413, resp.text
    assert resp.json()["detail"]["code"] == "payload_too_large"


def test_address_validation_strictness(client):
    token = _fresh_customer(client)
    bad_pin = client.post(
        "/api/v1/auth/me/addresses",
        json={**ADDRESS, "pincode": "12345"},
        headers=_auth(token),
    )
    assert bad_pin.status_code == 422, bad_pin.text
    bad_phone = client.post(
        "/api/v1/auth/me/addresses",
        json={**ADDRESS, "phone": "abcdefghij"},
        headers=_auth(token),
    )
    assert bad_phone.status_code == 422, bad_phone.text
    good = client.post(
        "/api/v1/auth/me/addresses", json=ADDRESS, headers=_auth(token)
    )
    assert good.status_code in (200, 201), good.text


def test_vendor_description_bounded(client):
    vendor = _login(client, "vendor@demo.in")
    resp = client.patch(
        "/api/v1/vendor/profile",
        json={"description": "x" * 5001},
        headers=_auth(vendor),
    )
    assert resp.status_code == 422, resp.text


def test_second_checkout_submit_finds_empty_cart(client):
    token = _fresh_customer(client)
    _add(client, token, "Amul Taaza")
    first = _place(client, token, method="cod")
    assert first["status"] == "placed"
    second = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": "cod"},
        headers=_auth(token),
    )
    assert second.status_code == 400, second.text
    assert second.json()["detail"]["code"] == "cart_empty"
