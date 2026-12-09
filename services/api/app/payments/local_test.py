"""Built-in local test provider — the default when no Hyperswitch
API key is configured.

It implements the exact same interface, status vocabulary and state
transitions as the Hyperswitch client (initiated → processing →
succeeded/failed) so the whole checkout, retry and webhook flow can be
demonstrated and tested with zero external accounts. It NEVER moves
real money, and every API response it touches is labelled
``test_mode: true``.

Deterministic test instruments (also shown in the checkout UI):

    Card 4242 4242 4242 4242   → succeeded
    Card 4000 0000 0000 0002   → failed (card_declined)
    Card 4000 0000 0000 0101   → stays 'processing' — the async case;
                                 resolve it by sending the simulated
                                 webhook (see make_webhook_event) or
                                 leave it pending
    Any other card number      → failed (invalid test instrument)
    UPI id ending in @ok       → succeeded
    UPI id ending in @fail     → failed (payment_failed)
    Any other UPI id           → failed (invalid test instrument)
"""

from .base import PaymentOutcome, RefundOutcome

_SUCCESS_CARD = "4242424242424242"
_DECLINE_CARD = "4000000000000002"
_PROCESSING_CARD = "4000000000000101"


class LocalTestProvider:
    name = "hyperswitch_test"
    test_mode = True

    def _card_outcome(self, card_number: str | None) -> PaymentOutcome:
        digits = (card_number or "").replace(" ", "")
        if digits == _SUCCESS_CARD:
            return PaymentOutcome(provider_status="succeeded", status="success")
        if digits == _DECLINE_CARD:
            return PaymentOutcome(
                provider_status="failed",
                status="failed",
                error_code="card_declined",
                error_message="The test card was declined (card_declined).",
            )
        if digits == _PROCESSING_CARD:
            return PaymentOutcome(provider_status="processing", status="processing")
        return PaymentOutcome(
            provider_status="failed",
            status="failed",
            error_code="invalid_test_instrument",
            error_message=(
                "Test mode: use card 4242 4242 4242 4242 (success), "
                "4000 0000 0000 0002 (decline) or 4000 0000 0000 0101 "
                "(stays processing)."
            ),
        )

    def _upi_outcome(self, upi_id: str | None) -> PaymentOutcome:
        vpa = (upi_id or "").strip().lower()
        if vpa.endswith("@ok"):
            return PaymentOutcome(provider_status="succeeded", status="success")
        if vpa.endswith("@fail"):
            return PaymentOutcome(
                provider_status="failed",
                status="failed",
                error_code="payment_failed",
                error_message="The test UPI payment failed (payment_failed).",
            )
        return PaymentOutcome(
            provider_status="failed",
            status="failed",
            error_code="invalid_test_instrument",
            error_message=(
                "Test mode: use a UPI id ending in @ok (success) or "
                "@fail (failure)."
            ),
        )

    # -- interface ----------------------------------------------------

    def create_and_confirm(
        self,
        *,
        payment_id: str,
        amount_paise: int,
        currency: str,
        method: str,
        card_number: str | None,
        upi_id: str | None,
        customer_name: str | None,
        metadata: dict,
    ) -> PaymentOutcome:
        # Deterministic and synchronous: the confirm resolves to the
        # final state immediately, but the service layer still records
        # the initiated → processing → final history, exactly as the
        # real provider's transitions are recorded.
        if method == "card":
            return self._card_outcome(card_number)
        return self._upi_outcome(upi_id)

    def retrieve(self, payment_id: str) -> PaymentOutcome:
        # The local provider keeps no server-side state of its own —
        # the payments table IS its state. Retrieval is handled by the
        # service layer reading the stored row; reaching this method
        # means there is nothing new to report.
        return PaymentOutcome(provider_status="processing", status="processing")

    def refund(
        self,
        *,
        payment_id: str,
        refund_id: str,
        amount_paise: int,
        reason: str | None,
    ) -> RefundOutcome:
        # Deterministic: test refunds settle immediately, like a
        # sandbox refund that succeeds synchronously.
        return RefundOutcome(
            provider_status="succeeded",
            status="succeeded",
            provider_refund_id=f"test_{refund_id}",
        )


def make_webhook_event(payment_id: str, provider_status: str, event_id: str) -> dict:
    """A webhook payload in the local provider's own simulated shape —
    the same envelope Hyperswitch sends (event_id / event_type /
    content.object) plus a ``test_mode`` marker. The webhook endpoint
    accepts this shape only while no webhook secret is configured, and
    only for payments owned by this provider."""
    event_type = {
        "succeeded": "payment_succeeded",
        "failed": "payment_failed",
    }.get(provider_status, "payment_processing")
    return {
        "event_id": event_id,
        "event_type": event_type,
        "test_mode": True,
        "content": {
            "type": "payment_details",
            "object": {"payment_id": payment_id, "status": provider_status},
        },
    }
