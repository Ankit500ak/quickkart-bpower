"""Reorder ('order again'): a past order's items go back into the
cart at today's prices; unavailable items are reported, not fatal."""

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


def _fresh_customer(client) -> str:
    email = f"reorder-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Reorder Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _place(client, token):
    for search in ("Amul Taaza", "Tata Salt"):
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
        json={"address": ADDRESS, "payment_method": "cod"},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_reorder_refills_cart(client):
    token = _fresh_customer(client)
    order = _place(client, token)
    # Cart is empty after checkout.
    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    assert cart["items"] == []

    resp = client.post(
        f"/api/v1/orders/{order['id']}/reorder", headers=_auth(token)
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["added"]) == 2
    assert body["skipped"] == []
    names = {item["name"] for item in body["cart"]["items"]}
    assert any("Amul Taaza" in n for n in names)
    assert any("Tata Salt" in n for n in names)

    # Reordering again merges quantities instead of duplicating lines.
    resp = client.post(
        f"/api/v1/orders/{order['id']}/reorder", headers=_auth(token)
    )
    assert resp.status_code == 200, resp.text
    qtys = {item["name"]: item["qty"] for item in resp.json()["cart"]["items"]}
    assert all(qty == 2 for qty in qtys.values())


def test_reorder_someone_elses_order_is_404(client, customer_token):
    token = _fresh_customer(client)
    order = _place(client, token)
    resp = client.post(
        f"/api/v1/orders/{order['id']}/reorder", headers=_auth(customer_token)
    )
    assert resp.status_code == 404, resp.text
