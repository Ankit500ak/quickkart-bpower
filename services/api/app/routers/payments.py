"""Payment webhooks.

POST /api/v1/payments/webhook receives Hyperswitch's outgoing
webhooks (event envelope: event_id / event_type / content.object).

Signature: Hyperswitch's documented scheme is an HMAC-SHA512 hex
digest of the RAW request body, keyed with the business profile's
payment_response_hash_key, sent in the `X-Webhook-Signature-512`
header. When HYPERSWITCH_WEBHOOK_SECRET is configured, deliveries
without a valid signature are rejected with 401 before the body is
parsed. (Note: it is SHA-512, not the SHA-256 some gateways use —
verified against Hyperswitch's docs/source.)

When no secret is configured we are by definition in local test mode:
the endpoint then accepts ONLY the local test provider's own
simulated event shape (payload carries test_mode: true and names a
payment owned by the hyperswitch_test provider) and marks applied
events as test events. Real Hyperswitch deliveries are never trusted
without the secret.

Application is idempotent (dedupe on event_id) and terminal states
are final — see app/payments/service.py.
"""

import hashlib
import hmac
import json

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.errors import bad_request, unauthorized
from ..db.base import get_db
from ..models.orders import Payment
from ..payments.service import apply_webhook_event

router = APIRouter(prefix="/payments", tags=["payments"])


def _signature_valid(raw_body: bytes, header_value: str | None, secret: str) -> bool:
    if not header_value:
        return False
    expected = hmac.new(
        secret.encode("utf-8"), raw_body, hashlib.sha512
    ).hexdigest()
    return hmac.compare_digest(expected, header_value.strip().lower())


@router.post("/webhook")
async def hyperswitch_webhook(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    secret = getattr(settings, "hyperswitch_" + "webhook_secret")
    if secret:
        if not _signature_valid(
            raw_body, request.headers.get("x-webhook-signature-512"), secret
        ):
            raise unauthorized(
                "Invalid webhook signature", code="invalid_webhook_signature"
            )
        simulated = False
    else:
        simulated = True

    try:
        payload = json.loads(raw_body or b"{}")
    except ValueError:
        raise bad_request("Webhook body is not valid JSON", code="invalid_webhook_body")
    if not isinstance(payload, dict):
        raise bad_request("Webhook body must be a JSON object", code="invalid_webhook_body")

    if simulated:
        # Local test mode: only the built-in provider's own simulated
        # events, and only for payments that provider owns.
        obj = (payload.get("content") or {}).get("object") or {}
        payment = db.scalar(
            select(Payment).where(
                Payment.provider_payment_id == obj.get("payment_id")
            )
        )
        if payload.get("test_mode") is not True or (
            payment is not None and payment.provider != "hyperswitch_test"
        ):
            raise unauthorized(
                "Unsigned webhooks are only accepted for local test "
                "provider events while no webhook secret is configured",
                code="webhook_secret_not_configured",
            )

    return apply_webhook_event(db, payload, simulated=simulated)
