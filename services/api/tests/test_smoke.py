"""Smoke tests: health, auth flow + error shape, compare correctness,
marketplace gating, and the role dependency."""


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_login_and_me(client, customer_token):
    resp = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {customer_token}"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == "customer@demo.in"
    assert body["role"] == "customer"


def test_login_wrong_password_error_shape(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@demo.in", "password": "wrong-password"},
    )
    assert resp.status_code == 401
    detail = resp.json()["detail"]
    assert detail["code"] == "invalid_credentials"
    assert "message" in detail


def test_me_without_token_is_401(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "unauthorized"


def test_register_duplicate_email_conflict(client):
    payload = {
        "name": "Copy Cat",
        "email": "customer@demo.in",
        "password": "secret123",
        "role": "customer",
    }
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "email_exists"


def test_compare_brief_sample_prices(client):
    """The brief's own sample table must come back with correct prices
    and the Zepto row flagged lowest for milk."""
    resp = client.get("/api/v1/compare/search", params={"q": "milk"})
    assert resp.status_code == 200
    results = resp.json()["results"]
    milk = next(r for r in results if "Milk" in r["name"] and "500" in r["quantity_label"])
    by_platform = {p["platform"]: p for p in milk["prices"]}
    assert float(by_platform["Blinkit"]["price"]) == 34
    assert float(by_platform["Zepto"]["price"]) == 32
    assert by_platform["Zepto"]["is_lowest"] is True
    assert by_platform["Blinkit"]["is_lowest"] is False
    assert milk["lowest_price"] == "32.00" or float(milk["lowest_price"]) == 32


def test_compare_out_of_stock_never_lowest(client):
    resp = client.get("/api/v1/compare/search", params={"q": "eggs"})
    eggs = resp.json()["results"][0]
    by_platform = {p["platform"]: p for p in eggs["prices"]}
    assert by_platform["Zepto"]["in_stock"] is False
    assert by_platform["Zepto"]["is_lowest"] is False
    assert by_platform["Blinkit"]["is_lowest"] is True


def test_marketplace_excludes_pending_vendor_products(client):
    resp = client.get("/api/v1/products")
    names = {p["name"] for p in resp.json()["results"]}
    assert "Tomato" not in names and "Spinach" not in names
    assert "Amul Taaza Toned Milk" in names


def test_require_role_dependency():
    from app.core.deps import require_role
    from app.core.errors import ApiError
    from app.models.users import User

    admin_only = require_role("admin")
    customer = User(name="C", email="c@x.in", password_hash="x", role="customer")
    try:
        admin_only(customer)
        raise AssertionError("customer should have been rejected")
    except ApiError as exc:
        assert exc.status_code == 403
        assert exc.code == "role_forbidden"
