"use client";

import { useState } from "react";
import { api, type Order, type Payment } from "@/lib/api";
import { inr } from "@/lib/format";

/**
 * The payment step for an order, driven by the API's payment layer
 * (see docs/PAYMENTS.md):
 *
 * - card / upi → paid through Hyperswitch when a key is configured,
 *   otherwise through the built-in local test provider. The API marks
 *   those payments test_mode and this panel says so, loudly.
 * - test → the demo-accounts-only instant payment (the server gates
 *   it; this panel is only rendered for it when an order used it).
 * - cod → renders nothing; the parent pages show the COD note.
 *
 * A failed attempt keeps the order payable — the form below is the
 * retry. A processing payment can be refreshed (its final state
 * normally arrives by webhook).
 */
export default function PaymentPanel({
  order,
  onUpdated,
}: {
  order: Order;
  onUpdated: (order: Order) => void;
}) {
  const payment: Payment | undefined =
    order.payments[order.payments.length - 1];
  const [cardNumber, setCardNumber] = useState("");
  const [upiId, setUpiId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!payment || payment.method === "cod") return null;

  const method = payment.method;
  const isTestMethod = method === "test";
  const paid = payment.status === "success" || order.payment_status === "paid";

  /* ------------------------------ paid ------------------------------ */
  if (paid) {
    return (
      <div className="mt-6 rounded-2xl border border-emerald-300 bg-emerald-50 p-5 dark:border-emerald-800 dark:bg-emerald-950/30">
        <p className="flex flex-wrap items-center gap-2 font-semibold">
          Payment successful
          {isTestMethod ? (
            <span className="pill bg-violet-500 text-white">DEMO TEST</span>
          ) : payment.test_mode ? (
            <span className="pill bg-amber-500 text-white">TEST MODE</span>
          ) : null}
        </p>
        <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
          {inr(payment.amount)} paid
          {payment.instrument_label ? ` with ${payment.instrument_label}` : ""}
          {payment.provider ? ` via ${providerLabel(payment)}` : ""}.
          {payment.provider_payment_id && (
            <>
              {" "}
              Payment ID{" "}
              <span className="font-mono text-xs">
                {payment.provider_payment_id}
              </span>
              .
            </>
          )}
          {payment.test_mode &&
            " No real money moved — this ran in test mode."}
        </p>
      </div>
    );
  }

  /* --------------------------- pay / retry --------------------------- */
  async function pay() {
    setBusy(true);
    setError(null);
    try {
      const instrument = isTestMethod
        ? undefined
        : method === "upi"
          ? { upi_id: upiId }
          : { card_number: cardNumber };
      const updated = await api.payOrder(order.id, instrument);
      const latest = updated.payments[updated.payments.length - 1];
      if (latest && latest.status === "failed") {
        setError(
          latest.error_message ??
            "The payment failed. Check the details and try again."
        );
      }
      onUpdated(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Payment failed");
    } finally {
      setBusy(false);
    }
  }

  async function refresh() {
    setBusy(true);
    setError(null);
    try {
      const st = await api.paymentStatus(order.id);
      if (st.payment && st.payment.status !== "processing") {
        onUpdated(await api.order(order.id));
      } else {
        setError("Still processing — the final status arrives by webhook.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not refresh status");
    } finally {
      setBusy(false);
    }
  }

  const processing = payment.status === "processing";

  return (
    <div className="mt-6 rounded-2xl border border-amber-300 bg-amber-50 p-5 dark:border-amber-800 dark:bg-amber-950/30">
      <p className="flex flex-wrap items-center gap-2 font-semibold">
        {isTestMethod
          ? "Test payment (demo only)"
          : method === "upi"
            ? "Pay by UPI — via Hyperswitch"
            : "Pay by card — via Hyperswitch"}
        {isTestMethod ? (
          <span className="pill bg-violet-500 text-white">DEMO ONLY</span>
        ) : payment.test_mode ? (
          <span className="pill bg-amber-500 text-white">TEST MODE</span>
        ) : null}
      </p>
      <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
        {isTestMethod ? (
          <>
            Demo accounts only: this instantly marks the payment
            successful, like the old mock flow. No real money moves.
          </>
        ) : payment.test_mode ? (
          <>
            Test mode — no real money moves; payments run through
            Hyperswitch&rsquo;s flow on the built-in local test provider.
          </>
        ) : (
          <>
            Processed by Hyperswitch, the open-source payment
            orchestrator, through its configured connector.
          </>
        )}
      </p>

      {payment.status === "failed" && payment.error_message && (
        <p className="alert-error mt-3">
          Last attempt failed: {payment.error_message} You can retry
          below — the order is still payable.
        </p>
      )}
      {error && <p className="alert-error mt-3">{error}</p>}

      {processing ? (
        <div className="mt-3">
          <p className="text-sm text-neutral-600 dark:text-neutral-400">
            This payment is still processing. Its final status normally
            arrives by webhook.
          </p>
          <button onClick={refresh} disabled={busy} className="btn-primary mt-3">
            {busy ? "Checking…" : "Refresh status"}
          </button>
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          {!isTestMethod &&
            (method === "upi" ? (
              <div>
                <label className="label" htmlFor="upi-id">
                  UPI ID
                </label>
                <input
                  id="upi-id"
                  value={upiId}
                  onChange={(e) => setUpiId(e.target.value)}
                  placeholder="yourname@ok"
                  className="input w-full"
                  autoComplete="off"
                />
                {payment.test_mode && (
                  <p className="mt-1 text-xs text-neutral-500">
                    Test IDs: anything ending in <strong>@ok</strong>{" "}
                    succeeds, <strong>@fail</strong> fails.
                  </p>
                )}
              </div>
            ) : (
              <div>
                <label className="label" htmlFor="card-number">
                  Card number
                </label>
                <input
                  id="card-number"
                  value={cardNumber}
                  onChange={(e) => setCardNumber(e.target.value)}
                  placeholder="4242 4242 4242 4242"
                  inputMode="numeric"
                  className="input w-full"
                  autoComplete="off"
                />
                {payment.test_mode && (
                  <p className="mt-1 text-xs text-neutral-500">
                    Test cards: <strong>4242 4242 4242 4242</strong>{" "}
                    succeeds · <strong>4000 0000 0000 0002</strong>{" "}
                    declines · <strong>4000 0000 0000 0101</strong> stays
                    processing.
                  </p>
                )}
              </div>
            ))}
          <button onClick={pay} disabled={busy} className="btn-primary">
            {busy
              ? "Processing…"
              : payment.status === "failed"
                ? `Retry payment of ${inr(payment.amount)}`
                : `Pay ${inr(payment.amount)}`}
          </button>
        </div>
      )}
    </div>
  );
}

function providerLabel(payment: Payment): string {
  switch (payment.provider) {
    case "hyperswitch":
      return "Hyperswitch";
    case "hyperswitch_test":
      return "Hyperswitch (local test provider)";
    case "test":
      return "the demo test method";
    default:
      return payment.provider ?? "the payment layer";
  }
}
