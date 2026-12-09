"""Red-team remediation tests (RED_TEAM_REPORT.md / RED_TEAM_DEEP_HUNT.md).

Covers: F-02 commission stripping for customers, I-02 vendor email
masking, I-04 login throttling (429), I-07 timing-oracle dummy verify,
F-03 product-detail visibility gate, I-01 literal LIKE search,
D-3 boot refusal without a real JWT secret, F-01/D-2 seed gate, and
the scraper live-mode graceful 502.
"""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core import rate_limit
from app.core.security import DUMMY_PASSWORD_HASH
from app.db.base import SessionLocal
from app.models.catalog import Product
from app.models.jobs import PriceFetchJob
from app.models.users import Vendor

API_DIR = Path(__file__).resolve().parents[1]

ADDRESS = {
    "name": "Remediation Tester",
    "phone": "9999999999",
    "line1": "9 Audit Lane",
    "city": "Jaipur",
    "pincode": "302001",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, email, password="demo1234"):
    resp = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _register(client, email, password="password123"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Remediation Tester", "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


@pytest.fixture(autouse=True)
def _clean_limiters():
    rate_limit.login_failure_limiter.reset()
    rate_limit.login_account_limiter.reset()
    rate_limit.register_attempt_limiter.reset()
    yield
    rate_limit.login_failure_limiter.reset()
    rate_limit.login_account_limiter.reset()
    rate_limit.register_attempt_limiter.reset()


# --- F-02 / I-02: order-view privacy ---------------------------------------


def test_customer_order_list_hides_economics_vendor_keeps_them(client):
    customer = _login(client, "customer@demo.in")
    # Seed a fresh order via the marketplace: first sellable product,
    # remembering which demo vendor owns it.
    products = client.get("/api/v1/products", params={"page_size": 1}).json()
    product_id = products["results"][0]["id"]
    vendor_email = {
        "Fresh Farms Daily": "vendor@demo.in",
        "Daily Needs Store": "vendor2@demo.in",
    }[products["results"][0]["vendor_store"]]
    resp = client.post(
        "/api/v1/cart/items",
        headers=_auth(customer),
        json={"product_id": product_id, "qty": 1},
    )
    assert resp.status_code == 200, resp.text
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(customer),
        json={"address": ADDRESS, "payment_method": "cod"},
    )
    assert resp.status_code == 201, resp.text

    orders = client.get("/api/v1/orders", headers=_auth(customer)).json()
    assert orders, "expected at least one order"
    for order in orders:
        for sub in order["sub_orders"]:
            assert "commission_rate" not in sub
            assert "commission_amount" not in sub
            assert "vendor_payout" not in sub

    # The vendor still sees their own economics + masked customer info.
    vendor = _login(client, vendor_email)
    vendor_orders = client.get(
        "/api/v1/vendor/orders", headers=_auth(vendor)
    ).json()
    assert vendor_orders, "expected the vendor to have sub-orders"
    sub = vendor_orders[0]
    assert "commission_amount" in sub
    assert "vendor_payout" in sub
    assert "customer_email" not in sub
    assert sub["customer_city"] == "Jaipur"


# --- I-04 / I-07: login hardening ------------------------------------------


def test_login_rate_limit_returns_429_after_threshold(client, monkeypatch):
    email = f"ratelimit-{uuid.uuid4().hex[:8]}@example.com"
    _register(client, email)
    monkeypatch.setattr(rate_limit.login_failure_limiter, "max_events", 3)
    for _ in range(3):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
        )
        assert resp.status_code == 401, resp.text
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    assert resp.status_code == 429, resp.text
    assert resp.json()["detail"]["code"] == "rate_limited"
    # Even the CORRECT password is refused while limited.
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert resp.status_code == 429, resp.text


def test_login_account_ceiling_catches_rotating_ips(client, monkeypatch):
    """The per-(email, IP) key never repeats when the source IP rotates
    per request (NAT pools); the per-account ceiling must still 429."""
    email = f"rotating-{uuid.uuid4().hex[:8]}@example.com"
    _register(client, email)
    monkeypatch.setattr(rate_limit.login_account_limiter, "max_events", 3)
    for i in range(3):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
            headers={"X-Forwarded-For": f"203.0.113.{i + 1}"},
        )
        assert resp.status_code == 401, resp.text
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
        headers={"X-Forwarded-For": "203.0.113.99"},
    )
    assert resp.status_code == 429, resp.text


def test_login_unknown_email_runs_dummy_verify(client, monkeypatch):
    calls = []
    real_verify = None
    import app.routers.auth as auth_router

    real_verify = auth_router.verify_password

    def spy(plain, hashed):
        calls.append(hashed)
        return real_verify(plain, hashed)

    monkeypatch.setattr(auth_router, "verify_password", spy)
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": f"ghost-{uuid.uuid4().hex[:8]}@example.com",
            "password": "whatever123",
        },
    )
    assert resp.status_code == 401, resp.text
    assert calls == [DUMMY_PASSWORD_HASH]


def test_register_password_floor_is_eight(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Short Password",
            "email": f"short-{uuid.uuid4().hex[:8]}@example.com",
            "password": "short12",  # 7 chars
        },
    )
    assert resp.status_code == 422, resp.text


# --- F-03: product-detail visibility gate -----------------------------------


def _pending_product_id() -> str:
    db = SessionLocal()
    try:
        vendor = db.scalar(
            select(Vendor).where(Vendor.status == "pending")
        )
        assert vendor is not None, "seed must include a pending vendor"
        product = db.scalar(
            select(Product).where(Product.vendor_id == vendor.id)
        )
        assert product is not None, "pending vendor must own a product"
        return str(product.id)
    finally:
        db.close()


def test_product_detail_gate(client, customer_token):
    pending_id = _pending_product_id()
    # Guests and unrelated customers: 404 (existence not leaked).
    assert client.get(f"/api/v1/products/{pending_id}").status_code == 404
    resp = client.get(
        f"/api/v1/products/{pending_id}", headers=_auth(customer_token)
    )
    assert resp.status_code == 404
    # The owning (pending) vendor can still see their own product.
    owner = _login(client, "vendor3@demo.in")
    resp = client.get(
        f"/api/v1/products/{pending_id}", headers=_auth(owner)
    )
    assert resp.status_code == 200, resp.text
    # And an admin can inspect anything.
    admin = _login(client, "admin@demo.in")
    resp = client.get(
        f"/api/v1/products/{pending_id}", headers=_auth(admin)
    )
    assert resp.status_code == 200, resp.text
    # A public product stays public.
    listed = client.get("/api/v1/products", params={"page_size": 1}).json()
    public_id = listed["results"][0]["id"]
    assert client.get(f"/api/v1/products/{public_id}").status_code == 200


# --- I-01: LIKE wildcards are literal ---------------------------------------


def test_search_wildcards_match_literally(client):
    for q in ("%", "_"):
        resp = client.get("/api/v1/compare/search", params={"q": q})
        assert resp.status_code == 200, resp.text
        assert resp.json()["count"] == 0, f"q={q!r} must not match everything"
        resp = client.get("/api/v1/products", params={"search": q})
        assert resp.status_code == 200, resp.text
        assert resp.json()["count"] == 0
    resp = client.get("/api/v1/compare/search", params={"q": "milk"})
    assert resp.json()["count"] >= 1


# --- Scraper: live failure is a graceful 502 ---------------------------------


def test_scraper_live_failure_is_graceful_502(client, monkeypatch):
    # The scraper package lives at the repo root (same sys.path fix
    # the router applies before importing it).
    repo_root = str(Path(__file__).resolve().parents[3])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from scraper.collectors.blinkit import BlinkitCollector
    from scraper.collectors.zepto import ZeptoCollector

    def boom(self, query):
        raise RuntimeError("platform unreachable (test double)")

    monkeypatch.setattr(BlinkitCollector, "fetch_with_retry", boom)
    monkeypatch.setattr(ZeptoCollector, "fetch_with_retry", boom)

    db = SessionLocal()
    try:
        before = db.query(PriceFetchJob).filter_by(status="failed").count()
    finally:
        db.close()

    admin = _login(client, "admin@demo.in")
    resp = client.post(
        "/api/v1/scraper/run",
        headers=_auth(admin),
        json={"mode": "live", "query": "milk"},
    )
    assert resp.status_code == 502, resp.text
    assert resp.json()["detail"]["code"] == "live_fetch_unavailable"

    db = SessionLocal()
    try:
        after = db.query(PriceFetchJob).filter_by(status="failed").count()
    finally:
        db.close()
    assert after >= before + 2  # one failed job row per platform


# --- D-3 / seed gate: subprocess-level behaviour ------------------------------


def _clean_env(**overrides):
    env = dict(os.environ)
    for key in ("JWT_SECRET", "ALLOW_DEV_SECRET", "SEED_DEMO_ACCOUNTS"):
        env.pop(key, None)
    env.update(overrides)
    return env


def test_boot_refused_without_real_jwt_secret():
    result = subprocess.run(
        [sys.executable, "-c", "from app.core.config import Settings; Settings()"],
        cwd=API_DIR,
        env=_clean_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode != 0
    assert "JWT_SECRET" in result.stderr


def test_boot_allowed_with_dev_hatch():
    result = subprocess.run(
        [sys.executable, "-c", "from app.core.config import Settings; Settings()"],
        cwd=API_DIR,
        env=_clean_env(ALLOW_DEV_SECRET="1"),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr


def test_seed_gate(tmp_path):
    db_file = tmp_path / "gate.db"
    base_env = _clean_env(
        DATABASE_URL=f"sqlite:///{db_file}",
        JWT_SECRET="gate-test-secret-gate-test-secret",
    )
    init = subprocess.run(
        [sys.executable, "-m", "app.db.init_db"],
        cwd=API_DIR,
        env=base_env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert init.returncode == 0, init.stderr

    gated = subprocess.run(
        [sys.executable, "-m", "app.seed.seed_data"],
        cwd=API_DIR,
        env=base_env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert gated.returncode == 0, gated.stderr
    assert "SEED_DEMO_ACCOUNTS is not enabled" in gated.stdout

    import sqlite3

    conn = sqlite3.connect(db_file)
    try:
        (count,) = conn.execute("SELECT COUNT(*) FROM users").fetchone()
    finally:
        conn.close()
    assert count == 0, "no demo users may be created while the gate is off"

    enabled = subprocess.run(
        [sys.executable, "-m", "app.seed.seed_data"],
        cwd=API_DIR,
        env=_clean_env(
            DATABASE_URL=f"sqlite:///{db_file}",
            JWT_SECRET="gate-test-secret-gate-test-secret",
            SEED_DEMO_ACCOUNTS="true",
        ),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert enabled.returncode == 0, enabled.stderr
    assert "Seeded:" in enabled.stdout
    conn = sqlite3.connect(db_file)
    try:
        (count,) = conn.execute("SELECT COUNT(*) FROM users").fetchone()
    finally:
        conn.close()
    # 5 original demo accounts + 2 delivery partners (gaps build).
    assert count == 7
