"""Saved checkout details: placing an order persists the delivery
details to the account, GET /auth/me/checkout-details returns them for
prefill, and a later order with edited details replaces the saved
copy. Fresh registered users keep this independent of the demo data.
"""

import uuid

ADDRESS_A = {
    "name": "Detail Tester",
    "phone": "9999999999",
    "line1": "1 First Street",
    "city": "Jaipur",
    "pincode": "302001",
}
ADDRESS_B = {
    "name": "Detail Tester",
    "phone": "8888888888",
    "line1": "22 Second Avenue",
    "city": "Delhi",
    "pincode": "110001",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _register(client):
    email = f"checkout-details-{uuid.uuid4().hex[:10]}@demo.in"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Detail Tester",
            "email": email,
            "password": "demo1234",
            "role": "customer",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _place_order(client, token, address):
    resp = client.get("/api/v1/products", params={"search": "Tata Salt"})
    product_id = resp.json()["results"][0]["id"]
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "qty": 1},
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(token),
        json={"address": address, "payment_method": "cod"},
    )
    assert resp.status_code == 201, resp.text


def test_details_saved_after_order_and_returned_for_prefill(client):
    token = _register(client)

    # Nothing saved yet.
    resp = client.get("/api/v1/auth/me/checkout-details", headers=_auth(token))
    assert resp.status_code == 200
    assert resp.json() is None

    _place_order(client, token, ADDRESS_A)

    resp = client.get("/api/v1/auth/me/checkout-details", headers=_auth(token))
    assert resp.status_code == 200
    assert resp.json() == ADDRESS_A


def test_edited_details_replace_saved_copy(client):
    token = _register(client)
    _place_order(client, token, ADDRESS_A)
    _place_order(client, token, ADDRESS_B)

    resp = client.get("/api/v1/auth/me/checkout-details", headers=_auth(token))
    assert resp.json() == ADDRESS_B


def test_details_are_private_to_the_account(client):
    token_a = _register(client)
    token_b = _register(client)
    _place_order(client, token_a, ADDRESS_A)

    resp = client.get("/api/v1/auth/me/checkout-details", headers=_auth(token_b))
    assert resp.status_code == 200
    assert resp.json() is None

    # And the endpoint requires authentication at all.
    resp = client.get("/api/v1/auth/me/checkout-details")
    assert resp.status_code == 401
