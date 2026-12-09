"""Admin management surfaces the audit found missing (Task 2): view ALL
orders (list + detail), manage ANY vendor's products (list/edit/delete),
and full category CRUD — all behind real admin RBAC (401 anonymous,
403 for customer/vendor tokens).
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
def admin_token(client):
    return _login(client, "admin@demo.in")


@pytest.fixture(scope="module")
def vendor_token(client):
    return _login(client, "vendor@demo.in")


NEW_ADMIN_GETS = [
    "/api/v1/admin/orders",
    "/api/v1/admin/products",
    "/api/v1/admin/categories",
]


def test_admin_management_requires_authentication(client):
    for path in NEW_ADMIN_GETS:
        assert client.get(path).status_code == 401, path


def test_admin_management_forbids_non_admin_roles(client, customer_token, vendor_token):
    for path in NEW_ADMIN_GETS:
        for token in (customer_token, vendor_token):
            resp = client.get(path, headers=_auth(token))
            assert resp.status_code == 403, (path, resp.text)
            assert resp.json()["detail"]["code"] == "role_forbidden"
    # A write attempt by a vendor is equally forbidden.
    resp = client.post(
        "/api/v1/admin/categories",
        json={"name": "Vendor Sneak Category"},
        headers=_auth(vendor_token),
    )
    assert resp.status_code == 403


def _clear_cart(client, token):
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    for item in cart["items"]:
        client.delete(f"/api/v1/cart/items/{item['id']}", headers=_auth(token))


def _place_order(client, token, search):
    _clear_cart(client, token)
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
        json={"address": ADDRESS, "payment_method": "mock_card"},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_admin_lists_and_reads_all_orders(client, admin_token, customer_token):
    order = _place_order(client, customer_token, "Tata Salt")

    listing = client.get("/api/v1/admin/orders", headers=_auth(admin_token))
    assert listing.status_code == 200
    mine = next(o for o in listing.json() if o["id"] == order["id"])
    assert mine["customer_email"] == "customer@demo.in"
    assert mine["customer_name"] == "Demo Customer"
    assert _money(mine["total_amount"]) == _money(order["total_amount"])
    assert mine["vendor_stores"] == ["Daily Needs Store"]
    assert mine["sub_order_count"] == 1

    filtered = client.get(
        "/api/v1/admin/orders",
        params={"status": "placed"},
        headers=_auth(admin_token),
    )
    assert any(o["id"] == order["id"] for o in filtered.json())
    assert all(o["status"] == "placed" for o in filtered.json())

    detail = client.get(
        f"/api/v1/admin/orders/{order['id']}", headers=_auth(admin_token)
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["customer_email"] == "customer@demo.in"
    assert len(body["sub_orders"]) == 1
    assert body["sub_orders"][0]["items"][0]["name"] == "Tata Salt"

    missing = client.get(
        "/api/v1/admin/orders/00000000-0000-0000-0000-000000000000",
        headers=_auth(admin_token),
    )
    assert missing.status_code == 404


def _register_and_approve_vendor(client, admin_token, email, store_name):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Mgmt Test Owner",
            "email": email,
            "password": "secret1",
            "role": "vendor",
            "store_name": store_name,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    vendors = client.get("/api/v1/admin/vendors", headers=_auth(admin_token)).json()
    vendor_id = next(v["id"] for v in vendors if v["store_name"] == store_name)
    approved = client.post(
        f"/api/v1/admin/vendors/{vendor_id}/approve", headers=_auth(admin_token)
    )
    assert approved.status_code == 200
    return token


@pytest.fixture(scope="module")
def managed_product(client, admin_token):
    """A product created by a throwaway vendor, for the admin to manage."""
    token = _register_and_approve_vendor(
        client, admin_token, "mgmt-vendor@demo.in", "Mgmt Test Store"
    )
    categories = client.get("/api/v1/categories").json()
    dairy = next(c for c in categories if c["slug"] == "dairy-bread-eggs")
    created = client.post(
        "/api/v1/vendor/products",
        json={
            "name": "Mgmt Test Paneer",
            "brand": "TestCo",
            "category_id": dairy["id"],
            "quantity_value": 200,
            "quantity_unit": "g",
            "price": 90,
            "mrp": 110,
            "stock_qty": 12,
        },
        headers=_auth(token),
    )
    assert created.status_code == 201, created.text
    return created.json()


def test_admin_lists_all_products_including_pending_vendors(
    client, admin_token, managed_product
):
    resp = client.get("/api/v1/admin/products", headers=_auth(admin_token))
    assert resp.status_code == 200
    products = resp.json()
    by_name = {p["name"]: p for p in products}
    # The pending vendor's unsellable products are visible to the admin.
    assert by_name["Tomato"]["vendor_store"] == "Green Basket"
    mine = by_name["Mgmt Test Paneer"]
    assert mine["id"] == managed_product["id"]
    assert _money(mine["price"]) == Decimal("90")
    assert mine["stock_qty"] == 12
    assert mine["is_active"] is True


def test_admin_edits_and_deletes_any_vendors_product(
    client, admin_token, vendor_token, managed_product
):
    pid = managed_product["id"]
    edited = client.patch(
        f"/api/v1/admin/products/{pid}",
        json={"price": 75, "stock_qty": 7},
        headers=_auth(admin_token),
    )
    assert edited.status_code == 200, edited.text
    assert _money(edited.json()["price"]) == Decimal("75")
    assert edited.json()["stock_qty"] == 7

    # Deactivation removes it from the public marketplace at once.
    deactivated = client.patch(
        f"/api/v1/admin/products/{pid}",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert deactivated.json()["is_active"] is False
    public = client.get(
        "/api/v1/products", params={"search": "Mgmt Test Paneer"}
    ).json()
    assert public["count"] == 0

    deleted = client.delete(
        f"/api/v1/admin/products/{pid}", headers=_auth(admin_token)
    )
    assert deleted.status_code == 200
    listing = client.get("/api/v1/admin/products", headers=_auth(admin_token)).json()
    assert all(p["id"] != pid for p in listing)

    missing = client.patch(
        "/api/v1/admin/products/00000000-0000-0000-0000-000000000000",
        json={"price": 10},
        headers=_auth(admin_token),
    )
    assert missing.status_code == 404


def test_admin_category_crud(client, admin_token, managed_product):
    created = client.post(
        "/api/v1/admin/categories",
        json={"name": "Mgmt Test Category"},
        headers=_auth(admin_token),
    )
    assert created.status_code == 201, created.text
    category = created.json()
    assert category["slug"] == "mgmt-test-category"
    assert category["product_count"] == 0

    duplicate = client.post(
        "/api/v1/admin/categories",
        json={"name": "Mgmt Test Category"},
        headers=_auth(admin_token),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "category_exists"

    # Public list picks it up.
    public = client.get("/api/v1/categories").json()
    assert any(c["id"] == category["id"] for c in public)

    renamed = client.patch(
        f"/api/v1/admin/categories/{category['id']}",
        json={"name": "Mgmt Renamed Category"},
        headers=_auth(admin_token),
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Mgmt Renamed Category"
    assert renamed.json()["slug"] == "mgmt-test-category"  # slug unchanged

    deleted = client.delete(
        f"/api/v1/admin/categories/{category['id']}",
        headers=_auth(admin_token),
    )
    assert deleted.status_code == 200
    after = client.get("/api/v1/admin/categories", headers=_auth(admin_token)).json()
    assert all(c["id"] != category["id"] for c in after)

    missing = client.delete(
        "/api/v1/admin/categories/00000000-0000-0000-0000-000000000000",
        headers=_auth(admin_token),
    )
    assert missing.status_code == 404


def test_admin_category_delete_detaches_products(client, admin_token):
    """A product in a deleted category survives with category = None."""
    created = client.post(
        "/api/v1/admin/categories",
        json={"name": "Detach Test Category"},
        headers=_auth(admin_token),
    )
    category = created.json()
    token = _register_and_approve_vendor(
        client, admin_token, "detach-vendor@demo.in", "Detach Test Store"
    )
    product = client.post(
        "/api/v1/vendor/products",
        json={
            "name": "Detach Test Ghee",
            "brand": "TestCo",
            "category_id": category["id"],
            "quantity_value": 500,
            "quantity_unit": "ml",
            "price": 300,
            "mrp": 340,
            "stock_qty": 5,
        },
        headers=_auth(token),
    )
    assert product.status_code == 201, product.text
    pid = product.json()["id"]

    removed = client.delete(
        f"/api/v1/admin/categories/{category['id']}",
        headers=_auth(admin_token),
    )
    assert removed.status_code == 200
    products = client.get(
        "/api/v1/admin/products", headers=_auth(admin_token)
    ).json()
    survivor = next(p for p in products if p["id"] == pid)
    assert survivor["category"] is None
    assert survivor["category_id"] is None
