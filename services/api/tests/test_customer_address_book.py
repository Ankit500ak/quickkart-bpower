"""Address book: multiple saved addresses per customer, a single
default, and checkout by address_id (the order snapshots the saved
address)."""

import uuid

HOME = {
    "label": "Home",
    "name": "Book Tester",
    "phone": "9876543210",
    "line1": "1, Home Street",
    "city": "Gurugram",
    "pincode": "122001",
}
OFFICE = {
    "label": "Office",
    "name": "Book Tester",
    "phone": "9876543210",
    "line1": "9, Office Tower",
    "city": "Gurugram",
    "pincode": "122002",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _fresh_customer(client) -> str:
    email = f"addr-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Book Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _add_address(client, token, payload):
    resp = client.post(
        "/api/v1/auth/me/addresses", json=payload, headers=_auth(token)
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_crud_and_single_default(client):
    token = _fresh_customer(client)
    home = _add_address(client, token, HOME)
    assert home["is_default"] is True  # first address defaults
    office = _add_address(client, token, {**OFFICE, "is_default": True})
    assert office["is_default"] is True

    book = client.get("/api/v1/auth/me/addresses", headers=_auth(token)).json()
    assert len(book) == 2
    defaults = [a for a in book if a["is_default"]]
    assert len(defaults) == 1 and defaults[0]["label"] == "Office"

    patched = client.patch(
        f"/api/v1/auth/me/addresses/{home['id']}",
        json={"line1": "2, Moved Street", "is_default": True},
        headers=_auth(token),
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["line1"] == "2, Moved Street"
    book = client.get("/api/v1/auth/me/addresses", headers=_auth(token)).json()
    assert [a["label"] for a in book if a["is_default"]] == ["Home"]

    deleted = client.delete(
        f"/api/v1/auth/me/addresses/{home['id']}", headers=_auth(token)
    )
    assert deleted.status_code == 200, deleted.text
    book = client.get("/api/v1/auth/me/addresses", headers=_auth(token)).json()
    assert len(book) == 1
    assert book[0]["is_default"] is True  # promoted after default deleted


def test_addresses_are_private(client):
    owner = _fresh_customer(client)
    other = _fresh_customer(client)
    mine = _add_address(client, owner, HOME)
    assert (
        client.get(
            "/api/v1/auth/me/addresses", headers=_auth(other)
        ).json()
        == []
    )
    assert (
        client.patch(
            f"/api/v1/auth/me/addresses/{mine['id']}",
            json={"city": "Delhi"},
            headers=_auth(other),
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/auth/me/addresses/{mine['id']}", headers=_auth(other)
        ).status_code
        == 404
    )


def test_checkout_with_saved_address(client):
    token = _fresh_customer(client)
    office = _add_address(client, token, OFFICE)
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
        json={"address_id": office["id"], "payment_method": "cod"},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    snapshot = placed.json()["address_snapshot"]
    assert snapshot["line1"] == "9, Office Tower"
    assert snapshot["pincode"] == "122002"
    # Clean up the order: this module runs before test_admin.py in
    # the shared session DB, whose settlement assertions are exact —
    # cancelling zeroes this order's commission contribution.
    cancelled = client.post(
        f"/api/v1/orders/{placed.json()['id']}/cancel",
        json={},
        headers=_auth(token),
    )
    assert cancelled.status_code == 200, cancelled.text


def test_checkout_with_someone_elses_address_id_is_404(client):
    owner = _fresh_customer(client)
    other = _fresh_customer(client)
    mine = _add_address(client, owner, HOME)
    results = client.get("/api/v1/products", params={"search": "Tata Salt"}).json()[
        "results"
    ]
    product = next(p for p in results if "Tata" in p["name"])
    client.post(
        "/api/v1/cart/items",
        json={"product_id": product["id"], "qty": 1},
        headers=_auth(other),
    )
    resp = client.post(
        "/api/v1/orders",
        json={"address_id": mine["id"], "payment_method": "cod"},
        headers=_auth(other),
    )
    assert resp.status_code == 404, resp.text


def test_checkout_without_any_address_is_400(client):
    token = _fresh_customer(client)
    results = client.get("/api/v1/products", params={"search": "Tata Salt"}).json()[
        "results"
    ]
    product = next(p for p in results if "Tata" in p["name"])
    client.post(
        "/api/v1/cart/items",
        json={"product_id": product["id"], "qty": 1},
        headers=_auth(token),
    )
    resp = client.post(
        "/api/v1/orders", json={"payment_method": "cod"}, headers=_auth(token)
    )
    assert resp.status_code == 400, resp.text
    assert resp.json()["detail"]["code"] == "address_required"
