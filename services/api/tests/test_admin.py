"""Admin panel tests: RBAC (real 403s for non-admins), the vendor
approval queue + approve/reject flow, and settlement reconciliation.

Approvals are exercised on freshly-registered vendors so the seeded
Green Basket stays pending for the demo; the seeded queue itself is
asserted read-only.
"""

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.base import SessionLocal
from app.models.catalog import Product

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
def admin_token(client):
    return _login(client, "admin@demo.in")


ADMIN_GETS = [
    "/api/v1/admin/overview",
    "/api/v1/admin/vendors",
    "/api/v1/admin/settlements",
    "/api/v1/admin/commissions",
    "/api/v1/admin/fetch-jobs",
]


def test_admin_endpoints_require_authentication(client):
    for path in ADMIN_GETS:
        resp = client.get(path)
        assert resp.status_code == 401, path
        assert resp.json()["detail"]["code"] == "unauthorized"


def test_admin_endpoints_forbid_non_admin_roles(client, customer_token):
    vendor_token = _login(client, "vendor@demo.in")
    for path in ADMIN_GETS:
        for token in (customer_token, vendor_token):
            resp = client.get(path, headers=_auth(token))
            assert resp.status_code == 403, (path, resp.text)
            assert resp.json()["detail"]["code"] == "role_forbidden"


def test_admin_overview_counts(client, admin_token):
    resp = client.get("/api/v1/admin/overview", headers=_auth(admin_token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["users"] >= 5
    assert body["vendors_total"] == 3
    assert body["vendors_pending"] >= 1  # Green Basket (+ any test vendors)
    assert body["vendors_approved"] == 2
    assert body["products"] >= 17
    assert body["orders"] >= 0
    # Seed wrote one done fetch-job per external platform.
    jobs = body["recent_fetch_jobs"]
    assert {j["platform"] for j in jobs} <= {"Blinkit", "Zepto"}
    assert all(j["status"] == "done" for j in jobs)


def test_pending_queue_contains_green_basket(client, admin_token):
    resp = client.get(
        "/api/v1/admin/vendors",
        params={"status": "pending"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    vendors = resp.json()
    assert all(v["status"] == "pending" for v in vendors)
    green = [v for v in vendors if v["store_name"] == "Green Basket"]
    assert len(green) == 1
    assert green[0]["owner_email"] == "vendor3@demo.in"
    assert green[0]["product_count"] == 2  # Tomato + Spinach, unsellable


def _register_vendor(client, email, store_name):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Test Vendor Owner",
            "email": email,
            "password": "secret1",
            "role": "vendor",
            "store_name": store_name,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _vendor_id_by_store(client, admin_token, store_name):
    resp = client.get("/api/v1/admin/vendors", headers=_auth(admin_token))
    assert resp.status_code == 200
    for vendor in resp.json():
        if vendor["store_name"] == store_name:
            return vendor["id"]
    raise AssertionError(f"vendor {store_name} not listed")


def _new_product_payload(client):
    categories = client.get("/api/v1/categories").json()
    dairy = next(c for c in categories if c["slug"] == "dairy-bread-eggs")
    return {
        "name": "Approval Test Cheese",
        "brand": "TestCo",
        "category_id": dairy["id"],
        "quantity_value": 200,
        "quantity_unit": "g",
        "price": 120,
        "mrp": 140,
        "stock_qty": 10,
    }


def test_approve_flow_unblocks_vendor(client, admin_token):
    token = _register_vendor(client, "approve-me@demo.in", "Approval Test Store")
    payload = _new_product_payload(client)

    blocked = client.post(
        "/api/v1/vendor/products", json=payload, headers=_auth(token)
    )
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "vendor_not_approved"

    vendor_id = _vendor_id_by_store(client, admin_token, "Approval Test Store")
    approved = client.post(
        f"/api/v1/admin/vendors/{vendor_id}/approve", headers=_auth(admin_token)
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    created = client.post(
        "/api/v1/vendor/products", json=payload, headers=_auth(token)
    )
    assert created.status_code == 201, created.text

    # And the product is immediately public in price comparison.
    found = client.get("/api/v1/compare/search", params={"q": "Approval Test Cheese"})
    assert found.status_code == 200
    assert found.json()["count"] == 1


def test_reject_flow_keeps_vendor_blocked(client, admin_token):
    token = _register_vendor(client, "reject-me@demo.in", "Rejection Test Store")
    vendor_id = _vendor_id_by_store(client, admin_token, "Rejection Test Store")
    rejected = client.post(
        f"/api/v1/admin/vendors/{vendor_id}/reject", headers=_auth(admin_token)
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    blocked = client.post(
        "/api/v1/vendor/products",
        json=_new_product_payload(client),
        headers=_auth(token),
    )
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "vendor_not_approved"


def test_approve_unknown_vendor_is_404(client, admin_token):
    resp = client.post(
        "/api/v1/admin/vendors/00000000-0000-0000-0000-000000000000/approve",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 404


def _add_to_cart(client, token, search, qty=1):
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


def test_settlements_reconcile_and_settle(client, admin_token, customer_token):
    # Fresh Farms milk ₹33 @10% + Daily Needs oil ₹142 @12%.
    _add_to_cart(client, customer_token, "Amul Taaza")
    _add_to_cart(client, customer_token, "Fortune")
    placed = client.post(
        "/api/v1/orders",
        json={"address": ADDRESS, "payment_method": "mock_card"},
        headers=_auth(customer_token),
    )
    assert placed.status_code == 201, placed.text
    assert _money(placed.json()["total_amount"]) == Decimal("175.00")

    resp = client.get("/api/v1/admin/settlements", headers=_auth(admin_token))
    assert resp.status_code == 200
    body = resp.json()
    by_store = {v["store_name"]: v for v in body["vendors"]}

    fresh = by_store["Fresh Farms Daily"]
    assert _money(fresh["gross"]) == Decimal("33.00")
    assert _money(fresh["commission"]) == Decimal("3.30")
    assert _money(fresh["payout"]) == Decimal("29.70")

    daily = by_store["Daily Needs Store"]
    assert _money(daily["gross"]) == Decimal("142.00")
    assert _money(daily["commission"]) == Decimal("17.04")
    assert _money(daily["payout"]) == Decimal("124.96")

    # Every row and the totals reconcile: gross == commission + payout.
    for row in body["vendors"]:
        assert _money(row["gross"]) == _money(row["commission"]) + _money(
            row["payout"]
        )
    totals = body["totals"]
    assert _money(totals["gross"]) == Decimal("175.00")
    assert _money(totals["commission"]) == Decimal("20.34")
    assert _money(totals["payout"]) == Decimal("154.66")
    assert _money(totals["pending_payout"]) == Decimal("154.66")

    # Settle the Fresh Farms commission; a second settle is a conflict.
    commissions = client.get(
        "/api/v1/admin/commissions", headers=_auth(admin_token)
    ).json()
    assert len(commissions) == 2
    fresh_commission = next(
        c for c in commissions if c["store_name"] == "Fresh Farms Daily"
    )
    settled = client.post(
        f"/api/v1/admin/commissions/{fresh_commission['id']}/settle",
        headers=_auth(admin_token),
    )
    assert settled.status_code == 200
    assert settled.json()["settled"] is True
    assert settled.json()["settled_at"] is not None

    again = client.post(
        f"/api/v1/admin/commissions/{fresh_commission['id']}/settle",
        headers=_auth(admin_token),
    )
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "commission_already_settled"

    after = client.get(
        "/api/v1/admin/settlements", headers=_auth(admin_token)
    ).json()
    fresh_after = next(
        v for v in after["vendors"] if v["store_name"] == "Fresh Farms Daily"
    )
    assert _money(fresh_after["settled_payout"]) == Decimal("29.70")
    assert _money(fresh_after["pending_payout"]) == Decimal("0.00")
    assert _money(after["totals"]["pending_payout"]) == Decimal("124.96")


def test_fetch_jobs_listed_for_admin(client, admin_token):
    resp = client.get("/api/v1/admin/fetch-jobs", headers=_auth(admin_token))
    assert resp.status_code == 200
    jobs = resp.json()
    assert len(jobs) >= 2
    assert all("platform" in j and "status" in j for j in jobs)


def test_green_basket_still_pending_after_admin_tests(client, admin_token):
    """The demo's approval queue must survive the test suite untouched."""
    db = SessionLocal()
    try:
        from app.models.users import Vendor

        green = db.scalar(select(Vendor).where(Vendor.store_name == "Green Basket"))
        assert green is not None and green.status == "pending"
        tomato = db.scalar(select(Product).where(Product.name == "Tomato"))
        assert tomato is not None and tomato.vendor_id == green.id
    finally:
        db.close()
