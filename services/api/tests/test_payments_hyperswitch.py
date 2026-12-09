"""Hyperswitch payment layer + demo-only test method.

No Hyperswitch key is configured in tests, so card/UPI payments run
through the built-in local test provider — every response must say
so (provider 'hyperswitch_test', test_mode true). Covered:

- test-card success / decline / processing + UPI @ok / @fail
- a failed attempt stays on the order; retry creates a NEW attempt
- full card numbers are never persisted (label shows last4 only)
- GET /orders/{id}/payment ownership rules
- webhook: test-mode simulated events, event_id idempotency, and
  HMAC-SHA512 signature verification once a secret is configured
- the 'test' method: demo account can use it; a freshly registered
  user — even on a new @demo.in address — is rejected server-side
"""

import hashlib
import hmac
import json
import uuid

from app.core.config import settings
from app.db.base import SessionLocal
from app.models.orders import Payment
from app.payments.local_test import make_webhook_event

ADDRESS = {
    "name": "Pay Tester",
    "phone": "9999999999",
    "line1": "1 Payment Street",
    "city": "Jaipur",
    "pincode": "302001",
}
GOOD_CARD = "4242424242424242"
DECLINE_CARD = "4000000000000002"
PROCESSING_CARD = "4000000000000101"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _register(client, domain="example.com"):
    email = f"pay-{uuid.uuid4().hex[:10]}@{domain}"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Pay Tester",
            "email": email,
            "password": "demo1234",
            "role": "customer",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _checkout(client, token, method):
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
        json={"address": ADDRESS, "payment_method": method},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _pay(client, token, order_id, **instrument):
    return client.post(
        f"/api/v1/orders/{order_id}/pay", headers=_auth(token), json=instrument
    )


def _latest(order):
    return order["payments"][-1]


# --- Local test provider flows ----------------------------------------------


def test_card_success_via_test_provider(client):
    token = _register(client)
    order = _checkout(client, token, "card")
    resp = _pay(client, token, order["id"], card_number=GOOD_CARD)
    assert resp.status_code == 200, resp.text
    paid = resp.json()
    attempt = _latest(paid)
    assert paid["payment_status"] == "paid"
    assert attempt["status"] == "success"
    assert attempt["provider"] == "hyperswitch_test"
    assert attempt["provider_status"] == "succeeded"
    assert attempt["test_mode"] is True
    assert attempt["provider_payment_id"].startswith("pay_")
    assert attempt["instrument_label"].endswith("4242")
    # The full card number appears NOWHERE in the API response...
    assert GOOD_CARD not in resp.text
    # ...and nowhere in the stored row either (label keeps last4 only).
    db = SessionLocal()
    try:
        row = db.get(Payment, uuid.UUID(attempt["id"]))
        stored = " ".join(
            str(v)
            for v in (
                row.provider,
                row.provider_payment_id,
                row.provider_status,
                row.instrument_label,
                row.error_message,
                row.status_history,
            )
        )
        assert GOOD_CARD not in stored
        assert "4242" in row.instrument_label
        statuses = [h["status"] for h in row.status_history]
        assert statuses == ["initiated", "processing", "success"]
    finally:
        db.close()


def test_upi_success_and_failure(client):
    token = _register(client)
    order = _checkout(client, token, "upi")
    resp = _pay(client, token, order["id"], upi_id="tester@ok")
    assert resp.status_code == 200, resp.text
    attempt = _latest(resp.json())
    assert attempt["status"] == "success"
    assert attempt["instrument_label"] == "UPI tester@ok"

    token2 = _register(client)
    order2 = _checkout(client, token2, "upi")
    resp = _pay(client, token2, order2["id"], upi_id="tester@fail")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["payment_status"] == "pending"
    assert _latest(body)["status"] == "failed"
    assert _latest(body)["provider_status"] == "failed"


def test_decline_leaves_order_payable_and_retry_is_a_new_attempt(client):
    token = _register(client)
    order = _checkout(client, token, "card")
    resp = _pay(client, token, order["id"], card_number=DECLINE_CARD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["payment_status"] == "pending"
    first = _latest(body)
    assert first["status"] == "failed"
    assert "declined" in (first["error_message"] or "")

    resp = _pay(client, token, order["id"], card_number=GOOD_CARD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["payment_status"] == "paid"
    assert len(body["payments"]) == 2  # failed attempt kept + new one
    assert body["payments"][0]["status"] == "failed"
    assert _latest(body)["status"] == "success"
    assert _latest(body)["id"] != first["id"]


def test_missing_instrument_is_rejected(client):
    token = _register(client)
    order = _checkout(client, token, "card")
    resp = _pay(client, token, order["id"])
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "instrument_required"


def test_processing_card_stays_processing_until_webhook(client):
    token = _register(client)
    order = _checkout(client, token, "card")
    resp = _pay(client, token, order["id"], card_number=PROCESSING_CARD)
    assert resp.status_code == 200, resp.text
    attempt = _latest(resp.json())
    assert attempt["status"] == "processing"
    assert resp.json()["payment_status"] == "pending"

    # Paying again while processing is a conflict, not a double charge.
    resp = _pay(client, token, order["id"], card_number=GOOD_CARD)
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "payment_processing"

    # The async resolution arrives as a (simulated, test-mode) webhook.
    event = make_webhook_event(
        attempt["provider_payment_id"], "succeeded", "evt_test_processing_1"
    )
    resp = client.post("/api/v1/payments/webhook", json=event)
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "processed"

    resp = client.get(
        f"/api/v1/orders/{order['id']}/payment", headers=_auth(token)
    )
    assert resp.json()["order_payment_status"] == "paid"
    assert resp.json()["payment"]["status"] == "success"

    # Replay: same event_id → no double effect.
    resp = client.post("/api/v1/payments/webhook", json=event)
    assert resp.status_code == 200
    assert resp.json()["status"] == "already_processed"
    db = SessionLocal()
    try:
        row = db.get(Payment, uuid.UUID(attempt["id"]))
        webhook_entries = [
            h for h in row.status_history if h.get("event_id") == event["event_id"]
        ]
        assert len(webhook_entries) == 1
    finally:
        db.close()


def test_webhook_unknown_payment_is_ignored(client):
    event = make_webhook_event("pay_doesnotexist000000000000", "succeeded", "evt_x")
    resp = client.post("/api/v1/payments/webhook", json=event)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ignored"


def test_webhook_signature_enforced_when_secret_configured(client, monkeypatch):
    token = _register(client)
    order = _checkout(client, token, "card")
    resp = _pay(client, token, order["id"], card_number=PROCESSING_CARD)
    attempt = _latest(resp.json())
    event = make_webhook_event(
        attempt["provider_payment_id"], "succeeded", "evt_signed_1"
    )
    raw = json.dumps(event).encode()

    secret = "whsec_test_secret"
    monkeypatch.setattr(settings, "hyperswitch_" + "webhook_secret", secret)

    # Unsigned delivery → 401.
    resp = client.post(
        "/api/v1/payments/webhook",
        content=raw,
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 401

    # Wrong signature → 401.
    resp = client.post(
        "/api/v1/payments/webhook",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "x-webhook-signature-512": "0" * 128,
        },
    )
    assert resp.status_code == 401

    # Correct HMAC-SHA512 over the raw body → applied.
    sig = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
    resp = client.post(
        "/api/v1/payments/webhook",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "x-webhook-signature-512": sig,
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "processed"
    resp = client.get(
        f"/api/v1/orders/{order['id']}/payment", headers=_auth(token)
    )
    assert resp.json()["order_payment_status"] == "paid"


# --- Payment status endpoint -------------------------------------------------


def test_payment_status_endpoint_ownership(client, customer_token):
    token = _register(client)
    order = _checkout(client, token, "cod")
    resp = client.get(f"/api/v1/orders/{order['id']}/payment", headers=_auth(token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["payment"]["provider"] == "cod"
    assert body["payment"]["test_mode"] is False

    # Another customer's order is a 404 (existence is not leaked).
    resp = client.get(
        f"/api/v1/orders/{order['id']}/payment", headers=_auth(customer_token)
    )
    assert resp.status_code == 404
    # And anonymous callers get 401.
    resp = client.get(f"/api/v1/orders/{order['id']}/payment")
    assert resp.status_code == 401


# --- Demo-only 'test' method ---------------------------------------------------


def test_demo_account_can_use_test_method(client, customer_token):
    order = _checkout(client, customer_token, "test")
    resp = client.post(
        f"/api/v1/orders/{order['id']}/pay", headers=_auth(customer_token)
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    attempt = _latest(body)
    assert body["payment_status"] == "paid"
    assert attempt["method"] == "test"
    assert attempt["provider"] == "test"
    assert attempt["test_mode"] is True


def test_normal_user_rejected_for_test_method(client):
    token = _register(client)  # fresh @example.com account
    resp = client.get("/api/v1/products", params={"search": "Tata Salt"})
    product_id = resp.json()["results"][0]["id"]
    client.post(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "qty": 1},
    )
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(token),
        json={"address": ADDRESS, "payment_method": "test"},
    )
    assert resp.status_code == 403, resp.text
    assert resp.json()["detail"]["code"] == "test_payment_demo_only"


def test_new_demo_domain_registration_is_not_a_demo_account(client):
    # Registering a brand-new @demo.in address must NOT grant demo
    # powers — only the five seeded accounts are demo accounts.
    token = _register(client, domain="demo.in")
    resp = client.get("/api/v1/products", params={"search": "Tata Salt"})
    product_id = resp.json()["results"][0]["id"]
    client.post(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "qty": 1},
    )
    resp = client.post(
        "/api/v1/orders",
        headers=_auth(token),
        json={"address": ADDRESS, "payment_method": "test"},
    )
    assert resp.status_code == 403, resp.text
    assert resp.json()["detail"]["code"] == "test_payment_demo_only"
