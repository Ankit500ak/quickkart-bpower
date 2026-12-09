"""Real Hyperswitch API client.

Hyperswitch (https://hyperswitch.io, Juspay, Apache-2.0) is a payment
ORCHESTRATOR: this client calls its unified payments API and
Hyperswitch routes the payment to whichever connector (Razorpay,
Stripe, ...) is configured in the Hyperswitch dashboard. Hyperswitch
itself does not hold or move money — the connector does.

API shape (v1, sandbox base https://sandbox.hyperswitch.io):
- Auth: the merchant's secret API key in the `api-key` header. The
  key is merchant-scoped, so the merchant is implicit; the configured
  merchant id is additionally echoed in payment metadata for
  dashboard-side reconciliation.
- Create + confirm: POST /payments {payment_id, amount (smallest
  unit), currency, confirm: true, payment_method, payment_method_data,
  return_url, metadata} → response carries the same payment_id and a
  `status` in Hyperswitch's vocabulary.
- Retrieve: GET /payments/{payment_id}.
- Webhooks arrive signed (HMAC-SHA512, header
  X-Webhook-Signature-512) — verification lives in
  app/routers/payments.py, status application in
  app/payments/service.py.

The demo checkout collects only a card number or a UPI id, so for the
fields a real Hyperswitch confirm also needs (expiry, CVC, holder
name) the client sends the sandbox test values below unless the caller
supplies real ones. That is acceptable for sandbox testing only — a
production checkout must collect the real fields (and would normally
use Hyperswitch's SDK so raw card data never touches this server).
"""

import httpx

from .base import PaymentOutcome, RefundOutcome, map_provider_status, map_refund_status

# Sandbox-only stand-ins for instrument fields the demo UI does not
# collect. Documented in docs/PAYMENTS.md go-live steps.
_TEST_EXP_MONTH = "12"
_TEST_EXP_YEAR = "2030"
_TEST_CVC = "123"


class HyperswitchClient:
    name = "hyperswitch"
    test_mode = False  # talks to the real (sandbox) Hyperswitch API

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        merchant_id: str | None = None,
        return_url: str | None = None,
        timeout: float = 20.0,
    ):
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._merchant_id = merchant_id
        self._return_url = return_url
        self._timeout = timeout

    # -- plumbing -----------------------------------------------------

    def _request(self, method: str, path: str, json: dict | None = None) -> dict:
        headers = {"api-key": self._api_key, "Content-Type": "application/json"}
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.request(
                    method, f"{self._base_url}{path}", headers=headers, json=json
                )
        except httpx.HTTPError as exc:
            return {
                "status": "failed",
                "error": {
                    "code": "hyperswitch_unreachable",
                    "message": f"Could not reach Hyperswitch: {exc}",
                },
            }
        try:
            body = resp.json()
        except ValueError:
            body = {}
        if resp.status_code >= 400 and "status" not in body:
            err = body.get("error") or {}
            body = {
                "status": "failed",
                "error": {
                    "code": err.get("code", f"http_{resp.status_code}"),
                    "message": err.get(
                        "message", f"Hyperswitch returned HTTP {resp.status_code}"
                    ),
                },
            }
        return body

    @staticmethod
    def _outcome(body: dict) -> PaymentOutcome:
        provider_status = str(body.get("status", "failed"))
        error = body.get("error") or {}
        return PaymentOutcome(
            provider_status=provider_status,
            status=map_provider_status(provider_status),
            error_code=error.get("code"),
            error_message=error.get("message"),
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
        if method == "card":
            payment_method_data = {
                "card": {
                    "card_number": (card_number or "").replace(" ", ""),
                    "card_exp_month": _TEST_EXP_MONTH,
                    "card_exp_year": _TEST_EXP_YEAR,
                    "card_holder_name": customer_name or "QuickKart Customer",
                    "card_cvc": _TEST_CVC,
                }
            }
            payment_method = "card"
        else:  # upi
            payment_method_data = {"upi": {"vpa_id": upi_id or ""}}
            payment_method = "upi"

        meta = dict(metadata)
        if self._merchant_id:
            meta.setdefault("merchant_id", self._merchant_id)
        body = {
            "payment_id": payment_id,
            "amount": amount_paise,
            "currency": currency,
            "confirm": True,
            "payment_method": payment_method,
            "payment_method_data": payment_method_data,
            "metadata": meta,
        }
        if self._return_url:
            body["return_url"] = self._return_url
        return self._outcome(self._request("POST", "/payments", json=body))

    def retrieve(self, payment_id: str) -> PaymentOutcome:
        return self._outcome(self._request("GET", f"/payments/{payment_id}"))

    def refund(
        self,
        *,
        payment_id: str,
        refund_id: str,
        amount_paise: int,
        reason: str | None,
    ) -> RefundOutcome:
        # Hyperswitch refunds: POST /refunds {payment_id, refund_id,
        # amount (smallest unit), reason, metadata}. The response
        # carries refund_id + a refund-vocabulary status.
        body = {
            "payment_id": payment_id,
            "refund_id": refund_id,
            "amount": amount_paise,
            "reason": reason or "customer_request",
            "refund_type": "instant",
            "metadata": {"source": "quickkart"},
        }
        resp = self._request("POST", "/refunds", json=body)
        provider_status = str(resp.get("status", "failed"))
        error = resp.get("error") or {}
        return RefundOutcome(
            provider_status=provider_status,
            status=map_refund_status(provider_status),
            provider_refund_id=resp.get("refund_id") or refund_id,
            error_code=error.get("code"),
            error_message=error.get("message"),
        )
