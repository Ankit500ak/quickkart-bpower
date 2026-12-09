"""Provider interface + the shared status vocabulary.

Internal payment statuses (payments.status):
    initiated → processing → success | failed

Providers speak their own vocabulary; ``map_provider_status`` is the
single place that translates Hyperswitch statuses into ours:

    Hyperswitch status          internal     notes
    --------------------------  -----------  --------------------------
    succeeded                   success
    failed                      failed
    cancelled                   failed
    processing                  processing
    requires_confirmation       processing
    requires_customer_action    processing   e.g. 3-D Secure redirect
    requires_merchant_action    processing
    requires_payment_method     failed       at confirm time the payer
                                             supplied no usable
                                             instrument, so the attempt
                                             is over (retry = new
                                             attempt)
    <anything else>             processing   unknown states never mark
                                             an order paid
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class PaymentOutcome:
    """The normalised result of one provider call."""

    provider_status: str  # provider vocabulary, verbatim
    status: str  # internal: success | failed | processing
    error_code: str | None = None
    error_message: str | None = None


@dataclass
class RefundOutcome:
    """The normalised result of one provider refund call."""

    provider_status: str  # provider vocabulary, verbatim
    status: str  # internal: succeeded | processing | failed
    provider_refund_id: str | None = None
    error_code: str | None = None
    error_message: str | None = None


def map_refund_status(provider_status: str) -> str:
    """Translate a provider refund status into ours. Refunds speak a
    slightly different vocabulary from payments (succeeded, not
    success); unknown states are 'processing', never 'succeeded' —
    a refund is only counted once the provider confirms it."""
    value = (provider_status or "").strip().lower()
    if value in ("succeeded", "success", "successful"):
        return "succeeded"
    if value in ("failed", "failure", "rejected", "cancelled"):
        return "failed"
    return "processing"


_STATUS_MAP = {
    "succeeded": "success",
    "failed": "failed",
    "cancelled": "failed",
    "processing": "processing",
    "requires_confirmation": "processing",
    "requires_customer_action": "processing",
    "requires_merchant_action": "processing",
    "requires_payment_method": "failed",
}


def map_provider_status(provider_status: str) -> str:
    return _STATUS_MAP.get(provider_status, "processing")


class PaymentProvider(Protocol):
    """What the order/payment service needs from a payment provider."""

    name: str  # 'hyperswitch' | 'hyperswitch_test'
    test_mode: bool

    def create_and_confirm(
        self,
        *,
        payment_id: str,
        amount_paise: int,
        currency: str,
        method: str,  # 'card' | 'upi'
        card_number: str | None,
        upi_id: str | None,
        customer_name: str | None,
        metadata: dict,
    ) -> PaymentOutcome:
        """Create a payment and confirm it with the given instrument
        in one call (Hyperswitch: POST /payments with confirm=true)."""
        ...

    def retrieve(self, payment_id: str) -> PaymentOutcome:
        """Fetch the provider's current state for a payment
        (Hyperswitch: GET /payments/{payment_id})."""
        ...

    def refund(
        self,
        *,
        payment_id: str,
        refund_id: str,
        amount_paise: int,
        reason: str | None,
    ) -> RefundOutcome:
        """Refund (part of) a succeeded payment
        (Hyperswitch: POST /refunds)."""
        ...
