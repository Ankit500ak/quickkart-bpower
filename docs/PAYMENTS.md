# Payments — the Hyperswitch payment layer

QuickKart's card/UPI payments run through a small provider layer
(`services/api/app/payments/`) built around **Hyperswitch** — Juspay's
open-source (Apache-2.0) payment **orchestrator**.

## What Hyperswitch is (and is not)

Hyperswitch exposes one unified payments API and **routes** each
payment to an underlying connector — Razorpay, Stripe, Adyen, … —
configured in its dashboard. It is an orchestration layer, **not a
money mover**: funds are captured by the connector, under that
connector's merchant account and KYC. Swapping or adding a processor
is a dashboard change, not a code change — that is the point of
integrating the orchestrator instead of one gateway's proprietary API.

## Design

```
checkout ──► payments row (one per ATTEMPT, status initiated)
POST /orders/{id}/pay ──► app/payments/service.py
                              │
                    get_provider()  (settings/env driven)
                       ┌──────┴────────────────┐
              HYPERSWITCH_API_KEY set?   not set (default)
                       │                       │
              HyperswitchClient        LocalTestProvider
              POST {base}/payments     deterministic test
              GET  {base}/payments/id  instruments, same states
                       │                       │
                       └──────┬────────────────┘
                 outcome mapped → payments row + status_history
                 success ⇒ order.payment_status = 'paid'
POST /payments/webhook ──► async final states (idempotent)
GET  /orders/{id}/payment ──► latest attempt, provider, test_mode
```

- **Attempts, not flips.** A failed attempt stays on the order as a
  `failed` row; a retry creates a new attempt row. The order is
  `paid` exactly when one attempt reaches `success`.
- **Card data is never stored.** The full card number exists only in
  the pay request and the provider call. The row keeps a display
  label (`Visa •••• 4242`, `UPI name@ok`) — last4/VPA only.
- **Honest labelling.** Every payment response carries `provider` and
  `test_mode`. The UI badges test-mode payments **TEST MODE**; nothing
  in the demo claims a real payment happened.

## Status mapping

Internal statuses: `initiated → processing → success | failed`.

| Hyperswitch status        | Internal     | Notes                                  |
|---------------------------|--------------|----------------------------------------|
| `succeeded`               | `success`    | order marked paid                      |
| `failed`                  | `failed`     | attempt over; retry = new attempt      |
| `cancelled`               | `failed`     |                                        |
| `processing`              | `processing` | final state arrives via webhook        |
| `requires_confirmation`   | `processing` |                                        |
| `requires_customer_action`| `processing` | e.g. 3-D Secure redirect               |
| `requires_merchant_action`| `processing` |                                        |
| `requires_payment_method` | `failed`     | at confirm time no usable instrument was supplied, so the attempt is over |
| anything else             | `processing` | unknown states never mark an order paid |

## Providers

### HyperswitchClient (real)
Used automatically when `HYPERSWITCH_API_KEY` is set. Calls
`POST /payments` with `confirm: true`, our generated `payment_id`
(`pay_` + 26 hex chars, Hyperswitch's 30-char cap), amount in paise,
`currency: INR`, the instrument under `payment_method_data`, our
order id in `metadata`, and `GET /payments/{payment_id}` for
retrieval. Auth is the merchant secret key in the `api-key` header
(the key is merchant-scoped; the configured merchant id is echoed in
payment metadata for dashboard reconciliation).

The demo checkout collects only a card number / UPI id, so the
client fills the remaining confirm fields (expiry, CVC, holder name)
with sandbox test values. A production checkout must collect the real
fields — normally via Hyperswitch's SDK, so raw card data never
touches this server at all.

### LocalTestProvider (default, `hyperswitch_test`)
Deterministic, synchronous, zero external accounts. It implements the
same interface and status vocabulary; the service layer still records
the full `initiated → processing → final` history. Test instruments:

| Instrument                 | Result                                        |
|----------------------------|-----------------------------------------------|
| Card `4242 4242 4242 4242` | succeeds                                      |
| Card `4000 0000 0000 0002` | fails — `card_declined`                       |
| Card `4000 0000 0000 0101` | stays `processing` (the async case — resolve it via the webhook below) |
| Any other card             | fails — `invalid_test_instrument`             |
| UPI id ending `@ok`        | succeeds                                      |
| UPI id ending `@fail`      | fails — `payment_failed`                      |
| Any other UPI id           | fails — `invalid_test_instrument`             |

## The demo-only `test` payment method

Alongside card/UPI/COD, checkout offers **`test`** — "Test payment
(demo only)": the pre-Hyperswitch instant-success behaviour, kept so
the seeded demo accounts can run the whole flow without instruments.

Rules, enforced **server-side** (the UI merely mirrors them):

- Accepted only when the ordering user is one of the five seeded demo
  accounts (`admin@`, `customer@`, `vendor@`, `vendor2@`, `vendor3@`
  @demo.in — exact address set in `app/core/demo.py`). An exact set is
  used rather than the whole domain because registration is open: a
  freshly registered `@demo.in` address is **not** a demo account and
  is rejected like any other (the seeded addresses themselves can
  never be re-registered — the email column is unique and the seed
  runs at boot).
- Rejection is `403 test_payment_demo_only`, raised in the checkout
  service (so no API caller can bypass it) and re-checked at pay time.
- The checkout UI renders the option only for the demo accounts.

## COD

Unchanged: a COD order's payment row is created with provider `cod`
and can never be paid online — `POST /orders/{id}/pay` returns
`409 cod_not_payable_online`. Cash settles at the door.

## Webhooks

`POST /api/v1/payments/webhook` accepts Hyperswitch's outgoing
webhook envelope (`event_id`, `event_type`,
`content.object.{payment_id,status}`).

- **Signature.** Hyperswitch's documented scheme: hex **HMAC-SHA512**
  of the raw request body, keyed with the business profile's
  `payment_response_hash_key`, sent in the `X-Webhook-Signature-512`
  header. When `HYPERSWITCH_WEBHOOK_SECRET` is configured, a missing
  or invalid signature is a `401` and the body is never parsed.
  (SHA-512 is Hyperswitch's actual scheme — some other gateways use
  SHA-256; this follows Hyperswitch's docs/source.)
- **Idempotency.** Events are deduplicated on `event_id` (recorded in
  the payment's `status_history`); a replay returns
  `already_processed` with no further effect. Terminal states are
  final: a late event that disagrees with a `success`/`failed`
  attempt is recorded as ignored, never applied.
- **Test mode.** With no webhook secret configured, the endpoint
  accepts only the local provider's own simulated event shape
  (payload marked `test_mode: true`, naming a `hyperswitch_test`
  payment) and marks applied events as test events. Unsigned
  "real" deliveries are never trusted.

## Configuration

| Env var                      | Meaning                                             |
|------------------------------|-----------------------------------------------------|
| `HYPERSWITCH_API_KEY`        | Merchant secret key. Unset ⇒ local test provider.   |
| `HYPERSWITCH_MERCHANT_ID`    | Merchant id (dashboard reference / metadata).       |
| `HYPERSWITCH_BASE_URL`      | Default `https://sandbox.hyperswitch.io`.           |
| `HYPERSWITCH_WEBHOOK_SECRET` | The profile's `payment_response_hash_key`.        |

All four are declared in `services/api/.env.example` and in
`render.yaml` (secret ones as `sync: false`, so Render prompts for
values — no keys are committed).

## Go-live: real Hyperswitch sandbox payments

As deployed, the demo runs the local test provider — **no real (or
even sandbox) Hyperswitch payment has ever been made by it**. To
switch the live deployment to real Hyperswitch sandbox payments, a
human with the accounts must:

1. **Create a Hyperswitch account** (hosted sandbox at
   hyperswitch.io, or self-host the open-source stack) and a merchant
   account inside it.
2. **Create an API key** in the Hyperswitch dashboard
   (Developers → API Keys) — keep the secret key for step 5.
3. **Add a connector** (Connectors → Payment Processors): e.g.
   Razorpay with its **test-mode** `key_id`/`key_secret` from the
   Razorpay dashboard — or enable one of Hyperswitch's built-in test
   processors (`stripe_test`) for a connector-free sandbox run.
4. **Set the webhook**: in the business profile, set
   `payment_response_hash_key`, and register the webhook URL
   `https://quickkart-api-7eu4.onrender.com/api/v1/payments/webhook`
   for payment events.
5. **Configure Render**: on the `quickkart-api` service → Environment,
   set `HYPERSWITCH_API_KEY` (step 2), `HYPERSWITCH_MERCHANT_ID`,
   `HYPERSWITCH_WEBHOOK_SECRET` (step 4's hash key) and
   `HYPERSWITCH_BASE_URL=https://sandbox.hyperswitch.io`, then
   redeploy.
6. **Verify**: place an order, pay with the connector's test
   instruments (e.g. Razorpay's test cards). Responses now show
   `provider: "hyperswitch"` and `test_mode: false` — still sandbox
   money. Real funds additionally require the connector's live keys
   and completed business KYC with that connector; that step is
   entirely outside this codebase.

## Data model notes

`payments` gained additive, nullable columns — `provider`,
`provider_payment_id`, `provider_status`, `status_history` (JSON),
`instrument_label`, `error_message` — and widened CHECKs
(`method IN ('card','upi','cod','test')`, status adds `processing`).
`app/db/init_db.py` applies this to pre-existing databases
idempotently at boot (Postgres: add columns + replace the named
CHECKs; SQLite: add columns + a row-preserving table rebuild), so the
create-all bootstrap keeps working and existing rows survive.
