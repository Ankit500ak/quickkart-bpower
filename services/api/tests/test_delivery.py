"""Delivery partners + per-order ETA (real-world gaps #1/#10):
assignment (admin + self-accept), the partner state machine and its
mirror into sub-order/parent statuses, the vendor shortcut guard,
and COD cash collection + admin remittance."""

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
    email = f"delivery-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Delivery Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _place_order(client, token, method="cod", search="Amul Taaza"):
    results = client.get("/api/v1/products", params={"search": search}).json()[
        "results"
    ]
    product = next(p for p in results if search.split()[0] in p["name"])
    resp = client.post(
        "/api/v1/cart/items",
        json={"product_id": product["id"], "qty": 1},
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    placed = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": method},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def _admin_deliveries(client, admin_token, **params):
    resp = client.get(
        "/api/v1/admin/deliveries", params=params, headers=_auth(admin_token)
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_order_creates_delivery_with_eta(client):
    admin = _login(client, "admin@demo.in")
    token = _fresh_customer(client)
    order = _place_order(client, token)
    sub = order["sub_orders"][0]
    # Tracking is embedded in the customer order view from placement.
    assert sub["delivery"]["status"] == "awaiting_assignment"
    assert sub["delivery"]["partner_name"] is None
    # Fresh Farms ships from pincode 122003, customer is 122001, same
    # city (Gurugram): 10 prep + 20 travel = 30 minutes.
    assert sub["delivery"]["eta_minutes"] == 30
    assert order["estimated_delivery_at"] is not None

    deliveries = _admin_deliveries(client, admin)
    mine = [d for d in deliveries if d["order_id"] == order["id"]]
    assert len(mine) == 1
    assert mine[0]["vendor_store"] == "Fresh Farms Daily"
    assert mine[0]["cod_amount"] == "58.00"  # COD: ₹33 item + ₹25 fee


def test_admin_assignment_and_full_partner_flow(client):
    admin = _login(client, "admin@demo.in")
    rider = _login(client, "rider@demo.in")
    token = _fresh_customer(client)
    order = _place_order(client, token, method="cod")
    delivery = next(
        d for d in _admin_deliveries(client, admin) if d["order_id"] == order["id"]
    )

    partners = client.get(
        "/api/v1/admin/delivery-partners", headers=_auth(admin)
    ).json()
    ravi = next(p for p in partners if p["email"] == "rider@demo.in")

    assigned = client.post(
        f"/api/v1/admin/deliveries/{delivery['id']}/assign",
        json={"partner_user_id": ravi["id"]},
        headers=_auth(admin),
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"

    did = delivery["id"]
    picked = client.post(f"/api/v1/delivery/{did}/pickup", headers=_auth(rider))
    assert picked.status_code == 200, picked.text
    assert picked.json()["status"] == "picked_up"

    # The sub-order mirrored to shipped, and the customer sees it.
    view = client.get(f"/api/v1/orders/{order['id']}", headers=_auth(token)).json()
    assert view["sub_orders"][0]["status"] == "shipped"
    assert view["sub_orders"][0]["delivery"]["status"] == "picked_up"
    assert view["sub_orders"][0]["delivery"]["partner_name"] == "Ravi Rider"
    assert view["status"] == "shipped"

    out = client.post(
        f"/api/v1/delivery/{did}/out-for-delivery", headers=_auth(rider)
    )
    assert out.status_code == 200, out.text

    # COD: cannot complete without confirming the cash.
    refused = client.post(
        f"/api/v1/delivery/{did}/delivered", json={}, headers=_auth(rider)
    )
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"]["code"] == "cod_not_collected"

    done = client.post(
        f"/api/v1/delivery/{did}/delivered",
        json={"cod_collected": True},
        headers=_auth(rider),
    )
    assert done.status_code == 200, done.text
    assert done.json()["cod_collected"] is True

    view = client.get(f"/api/v1/orders/{order['id']}", headers=_auth(token)).json()
    assert view["status"] == "delivered"
    assert view["sub_orders"][0]["delivery"]["status"] == "delivered"

    # COD cash now sits in the partner's pending remittance.
    summary = client.get(
        "/api/v1/admin/deliveries/cod-summary", headers=_auth(admin)
    ).json()
    ravi_row = next(r for r in summary if r["partner_name"] == "Ravi Rider")
    assert _money(ravi_row["cod_pending"]) >= Decimal("58.00")

    remitted = client.post(
        f"/api/v1/admin/deliveries/{did}/cod-remit", headers=_auth(admin)
    )
    assert remitted.status_code == 200, remitted.text
    assert remitted.json()["cod_remitted_at"] is not None


def test_partner_self_accept_from_pool(client):
    rider2 = _login(client, "rider2@demo.in")
    token = _fresh_customer(client)
    order = _place_order(client, token, method="cod", search="Tata Salt")
    pool = client.get("/api/v1/delivery/available", headers=_auth(rider2)).json()
    mine = [d for d in pool if d["order_id"] == order["id"]]
    assert len(mine) == 1
    accepted = client.post(
        f"/api/v1/delivery/{mine[0]['id']}/accept", headers=_auth(rider2)
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["partner_name"] == "Sana Rider"
    # Gone from the pool once accepted.
    pool_after = client.get(
        "/api/v1/delivery/available", headers=_auth(rider2)
    ).json()
    assert all(d["order_id"] != order["id"] for d in pool_after)


def test_partner_cannot_touch_others_delivery(client):
    admin = _login(client, "admin@demo.in")
    rider = _login(client, "rider@demo.in")
    rider2 = _login(client, "rider2@demo.in")
    token = _fresh_customer(client)
    order = _place_order(client, token)
    delivery = next(
        d for d in _admin_deliveries(client, admin) if d["order_id"] == order["id"]
    )
    partners = client.get(
        "/api/v1/admin/delivery-partners", headers=_auth(admin)
    ).json()
    ravi = next(p for p in partners if p["email"] == "rider@demo.in")
    client.post(
        f"/api/v1/admin/deliveries/{delivery['id']}/assign",
        json={"partner_user_id": ravi["id"]},
        headers=_auth(admin),
    )
    resp = client.post(
        f"/api/v1/delivery/{delivery['id']}/pickup", headers=_auth(rider2)
    )
    assert resp.status_code == 403, resp.text
    # Skipping a step is a conflict, not a silent jump.
    resp = client.post(
        f"/api/v1/delivery/{delivery['id']}/delivered",
        json={"cod_collected": True},
        headers=_auth(rider),
    )
    assert resp.status_code == 409, resp.text


def test_delivery_endpoints_require_delivery_role(client, customer_token):
    assert client.get("/api/v1/delivery/mine", headers=_auth(customer_token)).status_code == 403
    assert client.get("/api/v1/delivery/available", headers=_auth(customer_token)).status_code == 403


def test_vendor_cannot_shortcut_assigned_delivery(client):
    admin = _login(client, "admin@demo.in")
    vendor = _login(client, "vendor@demo.in")
    token = _fresh_customer(client)
    order = _place_order(client, token)
    sub_id = order["sub_orders"][0]["id"]
    delivery = next(
        d for d in _admin_deliveries(client, admin) if d["order_id"] == order["id"]
    )
    partners = client.get(
        "/api/v1/admin/delivery-partners", headers=_auth(admin)
    ).json()
    ravi = next(p for p in partners if p["email"] == "rider@demo.in")
    client.post(
        f"/api/v1/admin/deliveries/{delivery['id']}/assign",
        json={"partner_user_id": ravi["id"]},
        headers=_auth(admin),
    )
    # Vendor walks the sub-order to shipped the manual way…
    for target in ("confirmed", "shipped"):
        resp = client.patch(
            f"/api/v1/vendor/orders/{sub_id}/status",
            json={"status": target},
            headers=_auth(vendor),
        )
        assert resp.status_code == 200, resp.text
    # …but cannot mark it delivered while the partner is on it.
    resp = client.patch(
        f"/api/v1/vendor/orders/{sub_id}/status",
        json={"status": "delivered"},
        headers=_auth(vendor),
    )
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "delivery_partner_assigned"
