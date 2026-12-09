"""Payment orchestration: paying an order through the active
provider, refreshing async payments, and applying webhook events.

State machine per attempt (payments row):
    initiated → processing → success | failed
A failed attempt is final *for that row*; a retry creates a new row.
An order is 'paid' exactly when one of its attempts reaches success.
"""

import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.demo import is_demo_user
from ..core.errors import bad_request, conflict, forbidden
from ..models.common import utcnow
from ..models.orders import Order, Payment, Refund
from ..schemas.commerce import PayIn, PaymentOut, RefundOut
from ..services.pricing import money
from . import get_provider
from .base import PaymentOutcome

# Legacy rows created before the Hyperswitch layer used mock method
# names; they are paid through the equivalent real method.
_LEGACY_METHODS = {"mock_card": "card", "mock_upi": "upi"}


def new_provider_payment_id() -> str:
    # Hyperswitch caps payment_id at 30 chars; "pay_" + 26 hex = 30.
    return "pay_" + uuid.uuid4().hex[:26]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_history(
    payment: Payment,
    *,
    status: str,
    provider_status: str | None,
    source: str,
    event_id: str | None = None,
    test_mode: bool = False,
    note: str | None = None,
) -> None:
    history = list(payment.status_history or [])
    entry = {
        "status": status,
        "provider_status": provider_status,
        "at": _now_iso(),
        "source": source,
    }
    if event_id:
        entry["event_id"] = event_id
    if test_mode:
        entry["test_mode"] = True
    if note:
        entry["note"] = note
    history.append(entry)
    payment.status_history = history


def latest_payment(order: Order) -> Payment | None:
    if not order.payments:
        return None
    return sorted(order.payments, key=lambda p: p.created_at)[-1]


def payment_test_mode(payment: Payment) -> bool:
    """Whether this payment runs (or ran) without real money."""
    if payment.method == "test":
        return True
    if payment.provider == "hyperswitch_test":
        return True
    if payment.provider == "hyperswitch":
        return False
    if payment.method in ("card", "upi", "mock_card", "mock_upi"):
        return get_provider().test_mode
    return False


def payment_out(payment: Payment) -> PaymentOut:
    return PaymentOut(
        id=payment.id,
        method=payment.method,
        amount=payment.amount,
        status=payment.status,
        provider_ref=payment.provider_ref,
        paid_at=payment.paid_at,
        provider=payment.provider,
        provider_payment_id=payment.provider_payment_id,
        provider_status=payment.provider_status,
        test_mode=payment_test_mode(payment),
        instrument_label=payment.instrument_label,
        error_message=payment.error_message,
    )


def instrument_label(method: str, card_number: str | None, upi_id: str | None) -> str:
    """Display-safe label — last4 / VPA only, never the full number."""
    if method == "card":
        digits = re.sub(r"\D", "", card_number or "")
        brand = "Card"
        if digits.startswith("4"):
            brand = "Visa"
        elif digits[:2] in {"51", "52", "53", "54", "55"} or (
            len(digits) >= 2 and 22 <= int(digits[:2]) <= 27
        ):
            brand = "Mastercard"
        elif digits[:2] in {"34", "37"}:
            brand = "Amex"
        elif digits.startswith("6"):
            brand = "RuPay"
        return f"{brand} •••• {digits[-4:]}"
    return f"UPI {upi_id}"


def _apply_outcome(
    db: Session,
    order: Order,
    payment: Payment,
    outcome: PaymentOutcome,
    *,
    source: str,
    record_processing_step: bool = True,
) -> Payment:
    if record_processing_step and outcome.status in ("success", "failed"):
        # Synchronous confirms still pass through processing; record
        # the transition so the history reads like the real flow.
        append_history(
            payment, status="processing", provider_status="processing", source=source
        )
    payment.provider_status = outcome.provider_status
    payment.status = outcome.status
    payment.error_message = outcome.error_message
    append_history(
        payment,
        status=outcome.status,
        provider_status=outcome.provider_status,
        source=source,
    )
    if outcome.status == "success":
        payment.paid_at = utcnow()
        payment.provider_ref = payment.provider_payment_id
        order.payment_status = "paid"
    db.commit()
    db.refresh(payment)
    return payment


def _validate_instrument(method: str, instrument: PayIn) -> tuple[str | None, str | None]:
    """Returns (card_number, upi_id) cleaned, or raises ApiError."""
    if method == "card":
        digits = re.sub(r"\D", "", instrument.card_number or "")
        if not digits:
            raise bad_request(
                "A card number is required to pay by card",
                code="instrument_required",
            )
        if not (12 <= len(digits) <= 19):
            raise bad_request(
                "That card number does not look valid",
                code="invalid_card_number",
            )
        return digits, None
    vpa = (instrument.upi_id or "").strip()
    if not vpa:
        raise bad_request(
            "A UPI id is required to pay by UPI", code="instrument_required"
        )
    if "@" not in vpa or len(vpa) < 3:
        raise bad_request("That UPI id does not look valid", code="invalid_upi_id")
    return None, vpa


def pay_order(db: Session, order: Order, user, instrument: PayIn) -> Payment:
    """Run (or retry) the payment for an order. Returns the attempt."""
    current = latest_payment(order)
    if current is None or current.status == "success":
        raise conflict("This order has no pending payment", code="payment_not_pending")
    if current.method == "cod":
        # Cash on delivery is settled in cash at the door — the online
        # pay endpoint must never flip it to "paid".
        raise conflict(
            "Cash-on-delivery orders are paid in cash at delivery and "
            "cannot be paid online",
            code="cod_not_payable_online",
        )
    if current.status == "processing":
        refreshed = refresh_payment(db, order, current)
        if refreshed.status == "processing":
            raise conflict(
                "This payment is still processing; its final status "
                "arrives via webhook or a later refresh",
                code="payment_processing",
            )
        return refreshed
    if current.status == "failed":
        # Retry = a brand-new attempt row; the failed one stays as the
        # record of the first try.
        current = Payment(
            order_id=order.id,
            method=current.method,
            amount=current.amount,
            status="initiated",
        )
        db.add(current)
        db.flush()
        order.payments.append(current)

    attempt = current
    method = _LEGACY_METHODS.get(attempt.method, attempt.method)

    if method == "test":
        # Demo-only instant payment — the retained pre-Hyperswitch
        # behaviour, hard-gated to the seeded demo accounts.
        if not is_demo_user(user):
            raise forbidden(
                "Test payment is available to demo accounts only",
                code="test_payment_demo_only",
            )
        attempt.provider = "test"
        attempt.provider_payment_id = "test_" + uuid.uuid4().hex[:24]
        attempt.provider_status = "succeeded"
        attempt.status = "success"
        attempt.error_message = None
        append_history(
            attempt,
            status="success",
            provider_status="succeeded",
            source="test_method",
            test_mode=True,
        )
        attempt.paid_at = utcnow()
        attempt.provider_ref = attempt.provider_payment_id
        order.payment_status = "paid"
        db.commit()
        db.refresh(attempt)
        return attempt

    card_number, upi_id = _validate_instrument(method, instrument)
    provider = get_provider()
    if attempt.provider_payment_id is None:
        attempt.provider = provider.name
        attempt.provider_payment_id = new_provider_payment_id()
        attempt.instrument_label = instrument_label(method, card_number, upi_id)
        append_history(
            attempt,
            status="initiated",
            provider_status=None,
            source="pay",
            test_mode=provider.test_mode,
        )
        db.flush()

    outcome = provider.create_and_confirm(
        payment_id=attempt.provider_payment_id,
        amount_paise=int((attempt.amount * Decimal("100")).to_integral_value()),
        currency="INR",
        method=method,
        card_number=card_number,
        upi_id=upi_id,
        customer_name=(order.address_snapshot or {}).get("name"),
        metadata={"order_id": str(order.id)},
    )
    return _apply_outcome(db, order, attempt, outcome, source="pay")


# --- Refunds ---------------------------------------------------------------


def successful_payment(order: Order) -> Payment | None:
    """The attempt that actually took money, if any."""
    successes = [p for p in order.payments if p.status == "success"]
    if not successes:
        return None
    return sorted(successes, key=lambda p: p.created_at)[-1]


def refund_out(refund: Refund) -> RefundOut:
    return RefundOut(
        id=refund.id,
        order_id=refund.order_id,
        payment_id=refund.payment_id,
        sub_order_id=refund.sub_order_id,
        amount=refund.amount,
        status=refund.status,
        provider=refund.provider,
        provider_refund_id=refund.provider_refund_id,
        reason=refund.reason,
        breakdown=refund.breakdown,
        created_at=refund.created_at,
    )


def new_provider_refund_id() -> str:
    return "ref_" + uuid.uuid4().hex[:26]


def refund_order_amount(
    db: Session,
    order: Order,
    *,
    amount: Decimal,
    reason: str,
    sub_order_id: uuid.UUID | None = None,
    breakdown: dict | None = None,
) -> Refund:
    """Refund `amount` of an order's successful payment through the
    provider layer and record it in the refunds ledger.

    - Card/UPI (Hyperswitch or local test provider): the provider's
      refund action runs; only a 'succeeded' outcome counts toward
      order.refunded_amount (a 'processing' refund is recorded but not
      counted until confirmed — the demo providers settle instantly).
    - Demo 'test' payments: refunded instantly in-ledger.
    - COD: no online money exists, so the refund is recorded as
      'pending_manual' — a payout the business must make by hand. It
      never counts toward refunded_amount (nothing was collected
      online), and payment_status is left untouched.

    The caller owns the surrounding transaction semantics for stock /
    commission; this function commits the refund + order updates.
    """
    amount = money(amount)
    if amount <= 0:
        raise bad_request("Refund amount must be positive", code="invalid_refund")

    payment = successful_payment(order)
    if payment is None:
        cod = next((p for p in order.payments if p.method == "cod"), None)
        if cod is not None:
            refund = Refund(
                order_id=order.id,
                payment_id=cod.id,
                sub_order_id=sub_order_id,
                amount=amount,
                status="pending_manual",
                provider="cod",
                reason=reason,
                breakdown=breakdown,
            )
            db.add(refund)
            db.commit()
            db.refresh(refund)
            return refund
        raise conflict(
            "This order has no successful payment to refund",
            code="nothing_to_refund",
        )

    already = money(order.refunded_amount or Decimal("0"))
    if already + amount > money(payment.amount):
        raise conflict(
            "Refund exceeds the amount actually paid on this order",
            code="refund_exceeds_payment",
        )

    refund = Refund(
        order_id=order.id,
        payment_id=payment.id,
        sub_order_id=sub_order_id,
        amount=amount,
        status="processing",
        provider=payment.provider or payment.method,
        reason=reason,
        breakdown=breakdown,
    )
    db.add(refund)
    db.flush()

    if payment.method == "test" or payment.provider == "test":
        refund.status = "succeeded"
        refund.provider = "test"
        refund.provider_refund_id = "test_" + uuid.uuid4().hex[:24]
    else:
        provider = get_provider()
        outcome = provider.refund(
            payment_id=payment.provider_payment_id or "",
            refund_id=new_provider_refund_id(),
            amount_paise=int((amount * Decimal("100")).to_integral_value()),
            reason=reason,
        )
        refund.status = outcome.status
        refund.provider = provider.name
        refund.provider_refund_id = outcome.provider_refund_id
        if outcome.error_message:
            refund.reason = f"{reason} — {outcome.error_message}"[:255]

    if refund.status == "succeeded":
        order.refunded_amount = money(already + amount)
        if order.refunded_amount >= money(payment.amount):
            order.payment_status = "refunded"
    db.commit()
    db.refresh(refund)
    return refund


def refresh_payment(db: Session, order: Order, payment: Payment) -> Payment:
    """Re-read an async (processing) payment's state from its provider.
    The local test provider stores its state in our own table, so for
    it there is nothing to refresh."""
    if payment.provider == "hyperswitch" and payment.provider_payment_id:
        outcome = get_provider().retrieve(payment.provider_payment_id)
        if outcome.provider_status != payment.provider_status:
            return _apply_outcome(
                db, order, payment, outcome,
                source="retrieve", record_processing_step=False,
            )
    return payment


def apply_webhook_event(db: Session, payload: dict, *, simulated: bool) -> dict:
    """Apply one Hyperswitch-shaped webhook event, idempotently.

    Returns a small dict describing what happened; the router turns it
    into a 200 response (Hyperswitch retries non-200s, and a duplicate
    or unmatchable event is not an error worth retrying forever).
    """
    from .base import map_provider_status

    event_id = payload.get("event_id")
    obj = (payload.get("content") or {}).get("object") or {}
    provider_payment_id = obj.get("payment_id")
    provider_status = obj.get("status")
    if not provider_payment_id or not provider_status:
        return {"status": "ignored", "reason": "malformed_event"}

    payment = db.scalar(
        select(Payment).where(Payment.provider_payment_id == provider_payment_id)
    )
    if payment is None:
        return {"status": "ignored", "reason": "unknown_payment"}

    history = payment.status_history or []
    if event_id and any(h.get("event_id") == event_id for h in history):
        return {"status": "already_processed", "event_id": event_id}

    internal = map_provider_status(str(provider_status))
    if payment.status in ("success", "failed") and internal != payment.status:
        # Terminal states are final for an attempt — a late or
        # out-of-order event must not resurrect or kill it.
        append_history(
            payment,
            status=payment.status,
            provider_status=str(provider_status),
            source="webhook",
            event_id=event_id,
            test_mode=simulated,
            note="ignored_terminal_state",
        )
        db.commit()
        return {"status": "ignored", "reason": "payment_already_final"}

    payment.provider_status = str(provider_status)
    payment.status = internal
    if internal == "success":
        payment.paid_at = utcnow()
        payment.provider_ref = payment.provider_payment_id
        order = db.get(Order, payment.order_id)
        if order is not None:
            order.payment_status = "paid"
    append_history(
        payment,
        status=internal,
        provider_status=str(provider_status),
        source="webhook",
        event_id=event_id,
        test_mode=simulated,
    )
    db.commit()
    return {"status": "processed", "payment_status": internal}
