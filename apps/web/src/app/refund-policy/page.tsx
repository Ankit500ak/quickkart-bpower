import type { Metadata } from "next";

export const metadata: Metadata = { title: "Refund Policy — QuickKart" };

export default function RefundPolicyPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Refund Policy</h1>
      <p className="mt-2 text-sm text-neutral-500">
        Last updated: December 2026 · How refunds work on QuickKart,
        exactly as implemented in this build.
      </p>
      <div className="prose-sm mt-6 space-y-5 leading-relaxed text-neutral-700 dark:text-neutral-300">
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            When you can cancel
          </h2>
          <p>
            Any part of an order can be cancelled while it is{" "}
            <em>placed</em> or <em>confirmed</em> — before it ships.
            You can cancel the whole order or just one vendor’s part of
            a multi-vendor order. Once a part has shipped it can no
            longer be cancelled from the app.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            What you get back
          </h2>
          <p>
            You are refunded exactly what you paid for the cancelled
            part: that vendor’s subtotal. The delivery fee is refunded
            only when the whole order is cancelled (the fee bought a
            delivery that will now never happen); if another vendor’s
            part is still being delivered, the fee stands. Every refund
            is listed on your order page with its amount and status.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            How and when
          </h2>
          <p>
            Card and UPI orders are refunded to the original payment
            method through the payment provider; in this demo the
            provider is in test mode, so refunds settle instantly and
            are labelled as test transactions (a live deployment
            typically settles in 3–5 business days). Cash-on-delivery
            orders were never charged online, so a COD cancellation is
            recorded as a <em>pending manual refund</em> — our team
            pays it out to you directly, and the record stays visible
            on the order until it is settled.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            What happens behind the scenes
          </h2>
          <p>
            A cancellation also restores the item stock and reverses
            the vendor’s commission and payout for the cancelled part,
            so a cancelled order never pays out. If a commission had
            already been settled, the reversal is recorded as a
            clawback in the platform’s audit log.
          </p>
        </section>
      </div>
    </main>
  );
}
