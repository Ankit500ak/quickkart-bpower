"""Admin audit log (real-world gap #9): consequential admin actions
write a log row in the same flow, and the log is readable (admin
only) with filters."""

import uuid

ADDRESS = {
    "name": "Demo Customer",
    "phone": "9876543210",
    "line1": "221, MG Road",
    "city": "Gurugram",
    "pincode": "122001",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _log(client, admin, **params):
    resp = client.get("/api/v1/admin/audit-log", params=params, headers=_auth(admin))
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_vendor_approve_and_reject_are_logged(client):
    admin = _login(client, "admin@demo.in")
    vendors = client.get("/api/v1/admin/vendors", headers=_auth(admin)).json()
    green = next(v for v in vendors if v["store_name"] == "Green Basket")
    before = len(_log(client, admin, entity_type="vendor"))

    resp = client.post(
        f"/api/v1/admin/vendors/{green['id']}/approve", headers=_auth(admin)
    )
    assert resp.status_code == 200, resp.text
    entries = _log(client, admin, entity_type="vendor")
    assert len(entries) == before + 1
    entry = entries[0]
    assert entry["action"] == "vendor.approved"
    assert entry["entity_id"] == green["id"]
    assert entry["detail"]["store_name"] == "Green Basket"
    assert entry["detail"]["to_status"] == "approved"
    assert entry["admin_email"] == "admin@demo.in"

    # Put it back to pending-adjacent state for other tests: reject.
    resp = client.post(
        f"/api/v1/admin/vendors/{green['id']}/reject", headers=_auth(admin)
    )
    assert resp.status_code == 200, resp.text
    entries = _log(client, admin, action="vendor.rejected")
    assert entries[0]["entity_id"] == green["id"]
    # Restore the seeded state ('pending') directly in the DB — the
    # session database is shared, and other suites assert Green
    # Basket's products stay hidden while it is unapproved. There is
    # deliberately no API to move a vendor back to pending.
    from sqlalchemy import select

    from app.db.base import SessionLocal
    from app.models.users import Vendor

    db = SessionLocal()
    try:
        vendor = db.scalar(select(Vendor).where(Vendor.id == uuid.UUID(green["id"])))
        vendor.status = "pending"
        db.commit()
    finally:
        db.close()


def test_category_and_product_actions_are_logged(client):
    admin = _login(client, "admin@demo.in")
    created = client.post(
        "/api/v1/admin/categories",
        json={"name": f"Audit Cat {uuid.uuid4().hex[:6]}"},
        headers=_auth(admin),
    )
    assert created.status_code == 201, created.text
    cat_id = created.json()["id"]
    entries = _log(client, admin, action="category.create")
    assert entries[0]["entity_id"] == cat_id

    products = client.get("/api/v1/admin/products", headers=_auth(admin)).json()
    target = products[0]
    resp = client.patch(
        f"/api/v1/admin/products/{target['id']}",
        json={"brand": "AuditBrand"},
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    entries = _log(client, admin, action="product.update")
    assert entries[0]["entity_id"] == target["id"]
    assert "brand" in entries[0]["detail"]["fields"]

    deleted = client.delete(
        f"/api/v1/admin/categories/{cat_id}", headers=_auth(admin)
    )
    assert deleted.status_code == 200, deleted.text
    entries = _log(client, admin, action="category.delete")
    assert entries[0]["entity_id"] == cat_id


def test_settle_and_cancel_are_logged(client):
    admin = _login(client, "admin@demo.in")
    token_resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Audit Buyer",
            "email": f"audit-{uuid.uuid4().hex[:8]}@example.com",
            "password": "password123",
        },
    )
    token = token_resp.json()["access_token"]
    results = client.get("/api/v1/products", params={"search": "Tata Salt"}).json()[
        "results"
    ]
    product = next(p for p in results if "Tata" in p["name"])
    client.post(
        "/api/v1/cart/items",
        json={"product_id": product["id"], "qty": 1},
        headers=_auth(token),
    )
    placed = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": "cod"},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    order_id = placed.json()["id"]

    commissions = client.get(
        "/api/v1/admin/commissions", headers=_auth(admin)
    ).json()
    mine = next(c for c in commissions if c["order_id"] == order_id)
    resp = client.post(
        f"/api/v1/admin/commissions/{mine['id']}/settle", headers=_auth(admin)
    )
    assert resp.status_code == 200, resp.text
    entries = _log(client, admin, action="commission.settle")
    assert entries[0]["entity_id"] == mine["id"]

    resp = client.post(
        f"/api/v1/admin/orders/{order_id}/cancel",
        json={"reason": "audit test"},
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    entries = _log(client, admin, action="order.cancel")
    assert entries[0]["entity_id"] == order_id
    assert entries[0]["detail"]["reason"] == "audit test"


def test_audit_log_is_admin_only(client, customer_token):
    assert (
        client.get("/api/v1/admin/audit-log", headers=_auth(customer_token)).status_code
        == 403
    )
