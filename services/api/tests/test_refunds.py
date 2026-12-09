"""Refunds (real-world gap #4): the provider layer gains a refund
action and orders gain a refunds ledger. Only provider-confirmed
refunds count toward refunded_amount; COD refunds are recorded as
pending_manual worklist rows."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.errors import ApiError
from app.db.base import SessionLocal
from app.models.orders import Order
from app.payments.local_test import LocalTestProvider
from app.payments.service import refund_order_amount

ADDRESS = {
    "name": "Demo Customer",
    "phone": "9876543210",
    "line1": "221, MG Road",
    "city": "Gurugram",
    "pincode": "122001",
}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _money(value) -> Decimal:
    return Decimal(str(value))


def _fresh_customer(client) -> str:
    email = f"refund-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Refund Tester", "email": email, "password": "password123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _place(client, token, method, search="Amul Taaza", pay=None):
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
        json={"address": ADDRESS, "payment_method": method},
        headers=_auth(token),
    )
    assert placed.status_code == 201, placed.text
    order = placed.json()
    if pay is not None:
        paid = client.post(
            f"/api/v1/orders/{order['id']}/pay", json=pay, headers=_auth(token)
        )
        assert paid.status_code == 200, paid.text
        order = paid.json()
    return order


def _refund(order_id, amount, **kwargs):
    db = SessionLocal()
    try:
        order = db.get(Order, uuid.UUID(order_id))
        return refund_order_amount(
            db, order, amount=Decimal(amount), reason="test refund", **kwargs
        )
    finally:
        db.close()


def test_local_provider_refund_succeeds():
    provider = LocalTestProvider()
    outcome = provider.refund(
        payment_id="pay_test", refund_id="ref_test", amount_paise=100, reason="x"
    )
    assert outcome.status == "succeeded"
    assert outcome.provider_status == "succeeded"
    assert outcome.provider_refund_id == "test_ref_test"


def test_paid_order_full_refund_flips_payment_status(client, customer_token):
    # Demo customer + 'test' method = paid instantly. ₹33 + ₹25 fee = ₹58.
    order = _place(client, customer_token, "test", pay={})
    assert order["payment_status"] == "paid"
    refund = _refund(order["id"], "58.00")
    assert refund.status == "succeeded"
    assert refund.provider == "test"

    db = SessionLocal()
    try:
        stored = db.get(Order, uuid.UUID(order["id"]))
        assert _money(stored.refunded_amount) == Decimal("58.00")
        assert stored.payment_status == "refunded"
    finally:
        db.close()


def test_partial_refunds_accumulate_and_cap(client, customer_token):
    # Card paid through the local test provider: ₹33 + ₹25 = ₹58.
    token = _fresh_customer(client)
    order = _place(
        client, token, "card", pay={"card_number": "4242424242424242"}
    )
    assert order["payment_status"] == "paid"

    first = _refund(order["id"], "33.00")
    assert first.status == "succeeded"
    assert first.provider == "hyperswitch_test"
    second = _refund(order["id"], "25.00")
    assert second.status == "succeeded"

    db = SessionLocal()
    try:
        stored = db.get(Order, uuid.UUID(order["id"]))
        assert _money(stored.refunded_amount) == Decimal("58.00")
        assert stored.payment_status == "refunded"
    finally:
        db.close()

    # Nothing left to refund — the cap is enforced.
    with pytest.raises(ApiError) as excinfo:
        _refund(order["id"], "1.00")
    assert excinfo.value.code == "refund_exceeds_payment"


def test_cod_refund_is_pending_manual_and_not_counted(client):
    token = _fresh_customer(client)
    order = _place(client, token, "cod")
    assert order["payment_status"] == "pending"
    refund = _refund(order["id"], "58.00")
    assert refund.status == "pending_manual"
    assert refund.provider == "cod"

    db = SessionLocal()
    try:
        stored = db.get(Order, uuid.UUID(order["id"]))
        assert _money(stored.refunded_amount) == Decimal("0")
        assert stored.payment_status == "pending"
        rows = db.scalars(
            select(Order).where(Order.id == uuid.UUID(order["id"]))
        ).all()
        assert len(rows) == 1
    finally:
        db.close()


def test_unpaid_card_order_has_nothing_to_refund(client):
    token = _fresh_customer(client)
    order = _place(client, token, "card")  # initiated, never paid
    with pytest.raises(ApiError) as excinfo:
        _refund(order["id"], "10.00")
    assert excinfo.value.code == "nothing_to_refund"


def test_refunds_appear_on_order_view(client, customer_token):
    order = _place(client, customer_token, "test", pay={})
    _refund(order["id"], "20.00")
    view = client.get(
        f"/api/v1/orders/{order['id']}", headers=_auth(customer_token)
    ).json()
    assert len(view["refunds"]) == 1
    assert _money(view["refunds"][0]["amount"]) == Decimal("20.00")
    assert view["refunds"][0]["status"] == "succeeded"
    assert _money(view["refunded_amount"]) == Decimal("20.00")
    assert view["payment_status"] == "paid"  # partial — not fully refunded
