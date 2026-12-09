"""Vendor store address + statutory ids (real-world gaps #7/#8):
the vendor profile carries a pickup address and optional
format-validated GSTIN / FSSAI fields, editable via PATCH."""


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, email):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "demo1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_seed_vendors_have_store_addresses(client):
    token = _login(client, "vendor@demo.in")
    profile = client.get("/api/v1/vendor/profile", headers=_auth(token)).json()
    assert profile["address_line"]
    assert profile["city"] == "Gurugram"
    assert profile["pincode"] == "122003"
    assert profile["gstin"] == "06AAKCF1234A1Z5"
    assert profile["fssai_licence"] == "10012043001234"


def test_vendor_can_update_profile(client):
    token = _login(client, "vendor2@demo.in")
    resp = client.patch(
        "/api/v1/vendor/profile",
        json={
            "address_line": "New Warehouse 9, Industrial Estate",
            "city": "Gurugram",
            "pincode": "122015",
            "description": "Updated description",
        },
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["address_line"] == "New Warehouse 9, Industrial Estate"
    assert body["pincode"] == "122015"
    # Untouched fields survive a partial update.
    assert body["gstin"] == "06BBNCD5678B2Z6"


def test_gstin_format_is_validated(client):
    token = _login(client, "vendor@demo.in")
    for bad in ("123", "06AAKCF1234A1Z", "AAKCF1234A1Z5X", "06123456789ABCZ"):
        resp = client.patch(
            "/api/v1/vendor/profile",
            json={"gstin": bad},
            headers=_auth(token),
        )
        assert resp.status_code == 422, (bad, resp.text)


def test_gstin_is_normalised_uppercase(client):
    token = _login(client, "vendor@demo.in")
    resp = client.patch(
        "/api/v1/vendor/profile",
        json={"gstin": "06aakcf1234a1z5"},
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["gstin"] == "06AAKCF1234A1Z5"


def test_fssai_must_be_14_digits(client):
    token = _login(client, "vendor@demo.in")
    resp = client.patch(
        "/api/v1/vendor/profile",
        json={"fssai_licence": "1001204300123"},  # 13 digits
        headers=_auth(token),
    )
    assert resp.status_code == 422, resp.text
    resp = client.patch(
        "/api/v1/vendor/profile",
        json={"fssai_licence": "10012043001234"},
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text


def test_pincode_must_be_6_digits(client):
    token = _login(client, "vendor@demo.in")
    resp = client.patch(
        "/api/v1/vendor/profile",
        json={"pincode": "1220"},
        headers=_auth(token),
    )
    assert resp.status_code == 422, resp.text


def test_profile_endpoints_are_vendor_only(client, customer_token):
    assert (
        client.get("/api/v1/vendor/profile", headers=_auth(customer_token)).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/v1/vendor/profile",
            json={"city": "Delhi"},
            headers=_auth(customer_token),
        ).status_code
        == 403
    )
