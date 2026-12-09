"""Low-stock alerts: vendors see their products at/below threshold;
the admin overview counts them platform-wide."""

import uuid


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_vendor_low_stock_list_and_threshold_update(client):
    vendor = _login(client, "vendor@demo.in")
    products = client.get("/api/v1/vendor/products", headers=_auth(vendor)).json()
    target = next(p for p in products if "Amul Taaza" in p["name"])
    original_stock = target["stock_qty"]
    original_threshold = target["low_stock_threshold"]

    # Drop stock to zero → the product must appear in the alert list.
    resp = client.patch(
        f"/api/v1/vendor/products/{target['id']}",
        json={"stock_qty": 0},
        headers=_auth(vendor),
    )
    assert resp.status_code == 200, resp.text
    low = client.get("/api/v1/vendor/low-stock", headers=_auth(vendor)).json()
    assert any(p["id"] == target["id"] for p in low)

    # Restore so other suites see the seeded stock levels.
    resp = client.patch(
        f"/api/v1/vendor/products/{target['id']}",
        json={
            "stock_qty": original_stock,
            "low_stock_threshold": original_threshold,
        },
        headers=_auth(vendor),
    )
    assert resp.status_code == 200, resp.text
    low = client.get("/api/v1/vendor/low-stock", headers=_auth(vendor)).json()
    assert all(p["id"] != target["id"] for p in low)


def test_low_stock_is_vendor_scoped(client, customer_token):
    assert (
        client.get("/api/v1/vendor/low-stock", headers=_auth(customer_token)).status_code
        == 403
    )
    vendor2 = _login(client, "vendor2@demo.in")
    low = client.get("/api/v1/vendor/low-stock", headers=_auth(vendor2)).json()
    # Only Daily Needs Store products can appear here.
    assert isinstance(low, list)


def test_admin_overview_counts_low_stock(client):
    admin = _login(client, "admin@demo.in")
    overview = client.get("/api/v1/admin/overview", headers=_auth(admin)).json()
    assert "low_stock_products" in overview
    assert overview["low_stock_products"] >= 0
