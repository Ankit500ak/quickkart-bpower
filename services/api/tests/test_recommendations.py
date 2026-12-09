"""Recommendation engine tests: guest fallback ranking, personalised
affinity reasons for a user with order history, cart exclusion, and
the limit contract. See docs/RECOMMENDATIONS.md for the model.

A fresh registered user is used for the personalised cases so the
shared demo customer's history (mutated by other test files) can
never make these assertions flaky.
"""

import uuid

ADDRESS = {
    "name": "Reco Tester",
    "phone": "9999999999",
    "line1": "1 Test Street",
    "city": "Jaipur",
    "pincode": "302001",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _register_customer(client):
    email = f"reco-{uuid.uuid4().hex[:10]}@demo.in"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Reco Tester",
            "email": email,
            "password": "demo1234",
            "role": "customer",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _product_id(client, search):
    resp = client.get("/api/v1/products", params={"search": search})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert results, f"no marketplace product for {search!r}"
    return results[0]["id"]


def _order_product(client, token, product_id):
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "qty": 1},
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(token),
        json={"address": ADDRESS, "payment_method": "mock_card"},
    )
    assert resp.status_code == 201, resp.text


def test_guest_gets_ranked_fallback_with_reasons(client):
    resp = client.get("/api/v1/recommendations")
    assert resp.status_code == 200
    body = resp.json()
    assert body["personalized"] is False
    assert body["count"] > 0
    assert body["count"] == len(body["results"])
    for item in body["results"]:
        assert item["reason"], "every recommendation must explain itself"
        assert isinstance(item["score"], (int, float))
        assert item["name"]
    # Ranked: scores are non-increasing.
    scores = [item["score"] for item in body["results"]]
    assert scores == sorted(scores, reverse=True)


def test_guest_reasons_are_popularity_or_savings(client):
    body = client.get("/api/v1/recommendations").json()
    for item in body["results"]:
        assert item["reason"].startswith(("Popular", "Save ")), item["reason"]


def test_invalid_token_falls_back_to_guest(client):
    resp = client.get(
        "/api/v1/recommendations", headers=_auth("not-a-real-token")
    )
    assert resp.status_code == 200
    assert resp.json()["personalized"] is False


def test_limit_is_respected_and_capped(client):
    body = client.get("/api/v1/recommendations", params={"limit": 3}).json()
    assert body["count"] == 3
    resp = client.get("/api/v1/recommendations", params={"limit": 100})
    assert resp.status_code == 422


def test_user_with_order_gets_personalized_affinity_reasons(client):
    token = _register_customer(client)
    milk_id = _product_id(client, "Amul Taaza Toned Milk")
    _order_product(client, token, milk_id)

    body = client.get("/api/v1/recommendations", headers=_auth(token)).json()
    assert body["personalized"] is True
    reasons = [item["reason"] for item in body["results"]]
    # The dairy category-mates of the ordered milk must surface with an
    # affinity / co-purchase / vendor explanation — not a bare
    # popularity reason.
    assert any(
        r.startswith("Because you ordered Amul Taaza Toned Milk")
        or r.startswith("Frequently bought with")
        or "a store you order from" in r
        for r in reasons
    ), reasons
    dairy = [
        item
        for item in body["results"]
        if item["category"] == "Dairy, Bread & Eggs"
    ]
    assert dairy, "category-mates of the ordered product should be recommended"


def test_cart_items_are_excluded(client):
    token = _register_customer(client)
    salt_id = _product_id(client, "Tata Salt")
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": salt_id, "qty": 1},
    )
    assert resp.status_code == 200, resp.text

    body = client.get(
        "/api/v1/recommendations", params={"limit": 30}, headers=_auth(token)
    ).json()
    returned_ids = {item["id"] for item in body["results"]}
    assert salt_id not in returned_ids
