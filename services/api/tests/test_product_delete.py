"""Product deletion must never 500 (found live 10 Dec 2026).

A bare db.delete(product) worked on SQLite (no FK enforcement in the
test harness) but exploded on production Postgres whenever cart rows,
favourites, price history or order items referenced the product — the
two red-team probe products could not be removed from the live
catalogue at all. These tests pin the safe behaviour:

- carted/favourited (never ordered) product: delete succeeds and the
  disposable references go with it;
- ordered product: clean 409 product_has_orders from BOTH the vendor
  and admin panels, and the product survives (deactivation is the
  supported path).
"""

import pytest

from app.seed.seed_data import DEMO_PASSWORD

ADDRESS = {
    "name": "Demo Customer",
    "phone": "9999999999",
    "line1": "1 Demo Street",
    "city": "Jaipur",
    "pincode": "302001",
}


def _login(client, email, password=None):
    if password is None:
        password = DEMO_PASSWORD
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin_token(client):
    return _login(client, "admin@demo.in")


@pytest.fixture(scope="module")
def vendor_token(client):
    return _login(client, "vendor@demo.in")


def _make_product(client, vendor_token, name):
    resp = client.post(
        "/api/v1/vendor/products",
        headers=_auth(vendor_token),
        json={
            "name": name,
            "category_slug": "dairy-bread-eggs",
            "quantity_value": 100,
            "quantity_unit": "g",
            "price": "50.00",
            "mrp": "60.00",
            "stock_qty": 5,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _clear_cart(client, token):
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    for item in cart["items"]:
        client.delete(f"/api/v1/cart/items/{item['id']}", headers=_auth(token))


def test_delete_product_with_cart_and_favourite_refs(
    client, customer_token, vendor_token, admin_token
):
    pid = _make_product(client, vendor_token, "Delete With Refs Product")
    _clear_cart(client, customer_token)
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": pid, "qty": 1},
    )
    assert resp.status_code in (200, 201), resp.text
    resp = client.post(
        f"/api/v1/favourites/{pid}", headers=_auth(customer_token)
    )
    assert resp.status_code in (200, 201), resp.text

    resp = client.delete(
        f"/api/v1/admin/products/{pid}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "deleted"

    # Gone from the storefront, and the customer's cart/favourites no
    # longer reference it.
    listing = client.get("/api/v1/products?search=Delete With Refs").json()
    assert all(p["id"] != pid for p in listing["results"])
    cart = client.get("/api/v1/cart", headers=_auth(customer_token)).json()
    assert all(i["product_id"] != pid for i in cart["items"])
    favs = client.get("/api/v1/favourites", headers=_auth(customer_token)).json()
    fav_items = favs["results"] if isinstance(favs, dict) else favs
    assert all(
        (f.get("product_id") or f.get("id")) != pid for f in fav_items
    )


def test_delete_ordered_product_conflicts_409(
    client, customer_token, vendor_token, admin_token
):
    pid = _make_product(client, vendor_token, "Delete Ordered Product")
    _clear_cart(client, customer_token)
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": pid, "qty": 1},
    )
    assert resp.status_code in (200, 201), resp.text
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(customer_token),
        json={"address": ADDRESS, "payment_method": "cod"},
    )
    assert resp.status_code in (200, 201), resp.text

    for path, token in (
        (f"/api/v1/vendor/products/{pid}", vendor_token),
        (f"/api/v1/admin/products/{pid}", admin_token),
    ):
        resp = client.delete(path, headers=_auth(token))
        assert resp.status_code == 409, (path, resp.text)
        assert resp.json()["detail"]["code"] == "product_has_orders"

    # The product survives; deactivation (the supported path) works.
    listing = client.get("/api/v1/products?search=Delete Ordered").json()
    assert any(p["id"] == pid for p in listing["results"])
    resp = client.patch(
        f"/api/v1/admin/products/{pid}",
        headers=_auth(admin_token),
        json={"is_active": False},
    )
    assert resp.status_code == 200, resp.text
    listing = client.get("/api/v1/products?search=Delete Ordered").json()
    assert all(p["id"] != pid for p in listing["results"])
