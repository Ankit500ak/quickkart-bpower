"""Server-side favourites: persisted per customer, idempotent add,
owner-scoped remove."""

import uuid


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _fresh_customer(client) -> str:
    email = f"fav-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Fav Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _product(client, search):
    results = client.get("/api/v1/products", params={"search": search}).json()[
        "results"
    ]
    return next(p for p in results if search.split()[0] in p["name"])


def test_favourite_lifecycle(client):
    token = _fresh_customer(client)
    milk = _product(client, "Amul Taaza")

    added = client.post(f"/api/v1/favourites/{milk['id']}", headers=_auth(token))
    assert added.status_code == 201, added.text
    assert added.json()["id"] == milk["id"]

    # Idempotent: adding again does not duplicate.
    again = client.post(f"/api/v1/favourites/{milk['id']}", headers=_auth(token))
    assert again.status_code == 201, again.text
    favourites = client.get("/api/v1/favourites", headers=_auth(token)).json()
    assert [f["id"] for f in favourites] == [milk["id"]]

    removed = client.delete(f"/api/v1/favourites/{milk['id']}", headers=_auth(token))
    assert removed.status_code == 200, removed.text
    assert client.get("/api/v1/favourites", headers=_auth(token)).json() == []
    # Removing twice is a 404.
    assert (
        client.delete(f"/api/v1/favourites/{milk['id']}", headers=_auth(token)).status_code
        == 404
    )


def test_favourites_are_per_customer(client):
    one = _fresh_customer(client)
    two = _fresh_customer(client)
    milk = _product(client, "Amul Taaza")
    client.post(f"/api/v1/favourites/{milk['id']}", headers=_auth(one))
    assert client.get("/api/v1/favourites", headers=_auth(two)).json() == []
    # The other customer cannot remove it either.
    assert (
        client.delete(f"/api/v1/favourites/{milk['id']}", headers=_auth(two)).status_code
        == 404
    )


def test_favourites_require_login(client):
    assert client.get("/api/v1/favourites").status_code == 401
    milk = _product(client, "Amul Taaza")
    assert client.post(f"/api/v1/favourites/{milk['id']}").status_code == 401


def test_favourite_unknown_product_is_404(client):
    token = _fresh_customer(client)
    resp = client.post(
        f"/api/v1/favourites/{uuid.uuid4()}", headers=_auth(token)
    )
    assert resp.status_code == 404, resp.text
