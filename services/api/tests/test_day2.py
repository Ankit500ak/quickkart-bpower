"""Day-2 tests: cart, checkout split + commission reconciliation, vendor
ownership enforcement (REVIEW probe 7), approval gate, order privacy.

The reconciliation test reproduces REVIEW probe 6 with its exact shape:
₹500 from a 10%-commission vendor + ₹300 from a 12%-commission vendor
must split into payables ₹450 / ₹264 with the platform keeping ₹86, and
the parent total must equal the sum of the sub-orders.
"""

from decimal import Decimal

import pytest

from app.db.base import SessionLocal
from app.models.orders import Commission

ADDRESS = {
    "name": "Demo Customer",
    "phone": "9999999999",
    "line1": "1 Demo Street",
    "city": "Jaipur",
    "pincode": "302001",
}


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _money(value) -> Decimal:
    return Decimal(str(value))


@pytest.fixture(scope="session")
def fresh_token(client):
    return _login(client, "vendor@demo.in")  # Fresh Farms Daily, 10%


@pytest.fixture(scope="session")
def daily_token(client):
    return _login(client, "vendor2@demo.in")  # Daily Needs Store, 12%


@pytest.fixture(scope="session")
def pending_token(client):
    return _login(client, "vendor3@demo.in")  # Green Basket, pending


def _marketplace_product(client, search):
    resp = client.get("/api/v1/products", params={"search": search})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert results, f"no marketplace product matching {search!r}"
    return results[0]


def _vendor_create(client, token, name, price, stock=10):
    resp = client.post(
        "/api/v1/vendor/products",
        headers=_auth(token),
        json={"name": name, "price": price, "mrp": price, "stock_qty": stock},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- Cart -------------------------------------------------------------------


def test_cart_add_update_remove_and_live_total(client, customer_token):
    milk = _marketplace_product(client, "Amul Taaza Toned Milk")  # QuickKart ₹33
    salt = _marketplace_product(client, "Tata Salt")  # QuickKart ₹27

    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": milk["id"], "qty": 2},
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": salt["id"], "qty": 1},
    )
    assert resp.status_code == 200, resp.text
    cart = resp.json()
    assert _money(cart["total"]) == Decimal("93.00")  # 2*33 + 27

    milk_item = next(i for i in cart["items"] if i["product_id"] == milk["id"])
    resp = client.patch(
        f"/api/v1/cart/items/{milk_item['id']}",
        headers=_auth(customer_token),
        json={"qty": 1},
    )
    assert resp.status_code == 200
    assert _money(resp.json()["total"]) == Decimal("60.00")  # 33 + 27

    resp = client.delete(
        f"/api/v1/cart/items/{milk_item['id']}", headers=_auth(customer_token)
    )
    assert resp.status_code == 200
    assert _money(resp.json()["total"]) == Decimal("27.00")

    # Leave the shared demo cart empty for the checkout tests.
    salt_item = resp.json()["items"][0]
    client.delete(
        f"/api/v1/cart/items/{salt_item['id']}", headers=_auth(customer_token)
    )


def test_cart_rejects_pending_vendor_product(client, customer_token):
    # Tomato belongs to the pending vendor and has no QuickKart price.
    # Its id comes from the DB: since the D-3 fix, pending vendors'
    # products no longer leak through compare search to supply it.
    from sqlalchemy import select

    from app.models.catalog import Product

    db = SessionLocal()
    try:
        tomato_id = db.scalar(select(Product.id).where(Product.name == "Tomato"))
    finally:
        db.close()
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": str(tomato_id), "qty": 1},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "product_not_sellable"


def test_cart_is_customer_only(client, fresh_token):
    milk = _marketplace_product(client, "Amul Taaza Toned Milk")
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(fresh_token),
        json={"product_id": milk["id"], "qty": 1},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "role_forbidden"


def test_add_beyond_stock_conflicts(client, customer_token):
    milk = _marketplace_product(client, "Amul Taaza Toned Milk")  # stock 50
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": milk["id"], "qty": 51},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "insufficient_stock"


# --- Checkout: split + commission reconciliation (REVIEW probe 6) -----------


def test_checkout_splits_and_commission_reconciles(
    client, customer_token, fresh_token, daily_token
):
    prod_a = _vendor_create(client, fresh_token, "Probe Six Basket A", 500)
    prod_b = _vendor_create(client, daily_token, "Probe Six Basket B", 300)

    for prod in (prod_a, prod_b):
        resp = client.post(
            "/api/v1/cart/items",
            headers=_auth(customer_token),
            json={"product_id": prod["id"], "qty": 1},
        )
        assert resp.status_code == 200, resp.text

    resp = client.post(
        "/api/v1/orders",
        headers=_auth(customer_token),
        json={"address": ADDRESS, "payment_method": "card"},
    )
    assert resp.status_code == 201, resp.text
    order = resp.json()

    assert _money(order["total_amount"]) == Decimal("800.00")
    assert len(order["sub_orders"]) == 2
    subs = {s["vendor_store"]: s for s in order["sub_orders"]}
    fresh = subs["Fresh Farms Daily"]  # 10% commission
    daily = subs["Daily Needs Store"]  # 12% commission
    assert _money(fresh["subtotal"]) == Decimal("500.00")
    assert _money(daily["subtotal"]) == Decimal("300.00")

    # The CUSTOMER view must not carry the platform economics
    # (red-team F-02): no commission rate/amount, no vendor payout.
    for s in subs.values():
        assert "commission_rate" not in s
        assert "commission_amount" not in s
        assert "vendor_payout" not in s

    # The economics live on the ADMIN order detail — reconciliation is
    # verified there instead.
    admin_token = _login(client, "admin@demo.in")
    resp = client.get(
        f"/api/v1/admin/orders/{order['id']}", headers=_auth(admin_token)
    )
    assert resp.status_code == 200, resp.text
    subs = {s["vendor_store"]: s for s in resp.json()["sub_orders"]}
    fresh = subs["Fresh Farms Daily"]
    daily = subs["Daily Needs Store"]
    assert _money(fresh["commission_amount"]) == Decimal("50.00")
    assert _money(fresh["vendor_payout"]) == Decimal("450.00")
    assert _money(daily["commission_amount"]) == Decimal("36.00")
    assert _money(daily["vendor_payout"]) == Decimal("264.00")

    # Reconciliation: parts sum back to the whole, both ways.
    assert sum(_money(s["subtotal"]) for s in subs.values()) == Decimal("800.00")
    assert sum(_money(s["commission_amount"]) for s in subs.values()) == Decimal(
        "86.00"
    )
    for s in subs.values():
        assert _money(s["commission_amount"]) + _money(
            s["vendor_payout"]
        ) == _money(s["subtotal"])

    # The commissions ledger rows written at checkout match the sub-orders.
    import uuid as _uuid

    db = SessionLocal()
    try:
        rows = (
            db.query(Commission)
            .filter(
                Commission.sub_order_id.in_(
                    [_uuid.UUID(s["id"]) for s in subs.values()]
                )
            )
            .all()
        )
        assert len(rows) == 2
        assert sum(r.commission_amount for r in rows) == Decimal("86.00")
        assert all(not r.settled for r in rows)
    finally:
        db.close()

    # Payment attempt: initiated at checkout, paid via /pay through
    # the payment layer (no Hyperswitch key in tests → the local test
    # provider, so the response must be labelled test_mode).
    payment = order["payments"][0]
    assert _money(payment["amount"]) == Decimal("800.00")
    assert payment["status"] == "initiated"
    assert order["payment_status"] == "pending"

    resp = client.post(
        f"/api/v1/orders/{order['id']}/pay",
        headers=_auth(customer_token),
        json={"card_number": "4242424242424242"},
    )
    assert resp.status_code == 200, resp.text
    paid = resp.json()
    assert paid["payment_status"] == "paid"
    attempt = paid["payments"][-1]
    assert attempt["status"] == "success"
    assert attempt["provider"] == "hyperswitch_test"
    assert attempt["provider_status"] == "succeeded"
    assert attempt["test_mode"] is True
    assert attempt["instrument_label"].endswith("4242")

    # Paying twice is a conflict, not a silent success.
    resp = client.post(
        f"/api/v1/orders/{order['id']}/pay",
        headers=_auth(customer_token),
        json={"card_number": "4242424242424242"},
    )
    assert resp.status_code == 409

    # Cart was cleared by checkout.
    resp = client.get("/api/v1/cart", headers=_auth(customer_token))
    assert resp.json()["items"] == []


def test_checkout_decrements_stock_and_freezes_price(
    client, customer_token, fresh_token
):
    prod = _vendor_create(client, fresh_token, "Freeze Test Jam", 100, stock=5)
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": prod["id"], "qty": 2},
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(customer_token),
        json={"address": ADDRESS, "payment_method": "upi"},
    )
    assert resp.status_code == 201, resp.text
    order = resp.json()
    item = order["sub_orders"][0]["items"][0]
    assert _money(item["unit_price"]) == Decimal("100.00")

    # Stock went 5 -> 3.
    resp = client.get("/api/v1/vendor/products", headers=_auth(fresh_token))
    mine = next(p for p in resp.json() if p["id"] == prod["id"])
    assert mine["stock_qty"] == 3

    # Vendor raises the price afterwards; the placed order must not move.
    resp = client.patch(
        f"/api/v1/vendor/products/{prod['id']}",
        headers=_auth(fresh_token),
        json={"price": 999},
    )
    assert resp.status_code == 200, resp.text
    resp = client.get(
        f"/api/v1/orders/{order['id']}", headers=_auth(customer_token)
    )
    assert _money(resp.json()["sub_orders"][0]["items"][0]["unit_price"]) == Decimal(
        "100.00"
    )


def test_checkout_with_stock_removed_conflicts(
    client, customer_token, fresh_token
):
    prod = _vendor_create(client, fresh_token, "Vanishing Stock Pickle", 60, stock=1)
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": prod["id"], "qty": 1},
    )
    assert resp.status_code == 200, resp.text
    # Vendor sells the last unit elsewhere (stock -> 0) before checkout.
    resp = client.patch(
        f"/api/v1/vendor/products/{prod['id']}",
        headers=_auth(fresh_token),
        json={"stock_qty": 0},
    )
    assert resp.status_code == 200, resp.text

    before = client.get("/api/v1/orders", headers=_auth(customer_token)).json()
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(customer_token),
        json={"address": ADDRESS, "payment_method": "card"},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "insufficient_stock"
    after = client.get("/api/v1/orders", headers=_auth(customer_token)).json()
    assert len(after) == len(before)  # no half-created order leaked

    # Clean the shared cart back out.
    cart = client.get("/api/v1/cart", headers=_auth(customer_token)).json()
    for item in cart["items"]:
        client.delete(
            f"/api/v1/cart/items/{item['id']}", headers=_auth(customer_token)
        )


def test_empty_cart_checkout_rejected(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Empty Cart User",
            "email": "emptycart@demo.in",
            "password": "demo1234",
            "role": "customer",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(token),
        json={"address": ADDRESS, "payment_method": "cod"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "cart_empty"


# --- Vendor ownership + approval gate (REVIEW probe 7) -----------------------


def test_cross_vendor_edit_and_delete_forbidden(client, fresh_token, daily_token):
    salt = _marketplace_product(client, "Tata Salt")  # belongs to Daily Needs
    resp = client.patch(
        f"/api/v1/vendor/products/{salt['id']}",
        headers=_auth(fresh_token),
        json={"price": 1},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "not_your_product"

    resp = client.delete(
        f"/api/v1/vendor/products/{salt['id']}", headers=_auth(fresh_token)
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "not_your_product"

    # And the product is untouched for its real owner.
    resp = client.get("/api/v1/vendor/products", headers=_auth(daily_token))
    mine = next(p for p in resp.json() if p["id"] == salt["id"])
    assert _money(mine["price"]) == Decimal("27.00")


def test_vendor_product_not_found_is_404(client, fresh_token):
    import uuid

    resp = client.patch(
        f"/api/v1/vendor/products/{uuid.uuid4()}",
        headers=_auth(fresh_token),
        json={"price": 1},
    )
    assert resp.status_code == 404


def test_pending_vendor_cannot_manage_products(client, pending_token):
    resp = client.post(
        "/api/v1/vendor/products",
        headers=_auth(pending_token),
        json={"name": "Sneaky Greens", "price": 40, "stock_qty": 5},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "vendor_not_approved"

    # Even editing its own seeded product is gated while pending.
    resp = client.get("/api/v1/vendor/products", headers=_auth(pending_token))
    assert resp.status_code == 200  # viewing own products is fine
    own = resp.json()[0]
    resp = client.patch(
        f"/api/v1/vendor/products/{own['id']}",
        headers=_auth(pending_token),
        json={"price": 45},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "vendor_not_approved"


def test_vendor_profile_and_own_products(client, fresh_token):
    resp = client.get("/api/v1/vendor/profile", headers=_auth(fresh_token))
    assert resp.status_code == 200
    profile = resp.json()
    assert profile["store_name"] == "Fresh Farms Daily"
    assert profile["status"] == "approved"
    assert _money(profile["commission_rate"]) == Decimal("10.00")

    resp = client.get("/api/v1/vendor/products", headers=_auth(fresh_token))
    names = {p["name"] for p in resp.json()}
    assert "Amul Taaza Toned Milk" in names
    assert "Tata Salt" not in names  # other vendor's product never leaks in


# --- Order privacy ------------------------------------------------------------


def test_order_history_is_private(client, customer_token):
    orders = client.get("/api/v1/orders", headers=_auth(customer_token)).json()
    assert orders, "expected the demo customer to have orders by now"
    order_id = orders[0]["id"]

    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Nosy Neighbour",
            "email": "nosy@demo.in",
            "password": "demo1234",
            "role": "customer",
        },
    )
    assert resp.status_code == 201, resp.text
    other_token = resp.json()["access_token"]

    resp = client.get(f"/api/v1/orders/{order_id}", headers=_auth(other_token))
    assert resp.status_code == 404  # not 403: existence is not leaked
    resp = client.get("/api/v1/orders", headers=_auth(other_token))
    assert resp.json() == []


# --- D-2: COD orders must reject the online pay endpoint ----------------------


def test_cod_order_rejects_online_payment(client, customer_token, fresh_token):
    prod = _vendor_create(client, fresh_token, "COD Test Honey", 120)
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": prod["id"], "qty": 1},
    )
    assert resp.status_code == 200, resp.text

    resp = client.post(
        "/api/v1/orders",
        headers=_auth(customer_token),
        json={"address": ADDRESS, "payment_method": "cod"},
    )
    assert resp.status_code == 201, resp.text
    order = resp.json()
    assert order["payments"][0]["method"] == "cod"

    # The online pay endpoint must refuse a COD order...
    resp = client.post(
        f"/api/v1/orders/{order['id']}/pay", headers=_auth(customer_token)
    )
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "cod_not_payable_online"

    # ...and the order must remain unpaid afterwards.
    resp = client.get(f"/api/v1/orders/{order['id']}", headers=_auth(customer_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["payment_status"] == "pending"
    assert resp.json()["payments"][0]["status"] == "initiated"
