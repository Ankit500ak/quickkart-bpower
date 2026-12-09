import type { Metadata } from "next";

export const metadata: Metadata = { title: "Terms of Service — QuickKart" };

export default function TermsPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Terms of Service</h1>
      <p className="mt-2 text-sm text-neutral-500">
        Last updated: December 2026 · QuickKart is a demonstration
        storefront; these terms describe the demo service as built.
      </p>
      <div className="prose-sm mt-6 space-y-5 leading-relaxed text-neutral-700 dark:text-neutral-300">
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            The service
          </h2>
          <p>
            QuickKart compares grocery prices across platforms and runs
            a multi-vendor marketplace: one checkout is split into one
            sub-order per vendor, each fulfilled by that vendor and
            delivered by an assigned delivery partner. Prices labelled
            as snapshots are point-in-time data with a visible fetch
            time, not a live quote.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Orders, delivery and payment
          </h2>
          <p>
            An order is confirmed when it is placed; item prices are
            frozen at that moment. A delivery fee applies below the
            free-delivery threshold shown in the cart. The delivery time
            shown at placement is an estimate computed from the vendor’s
            location and your address — it is a promise we track
            against, not a guarantee. Card/UPI payments are processed
            through the configured payment provider (test mode in this
            demo — no real money moves); cash-on-delivery orders are
            paid in cash to the delivery partner.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Cancellations
          </h2>
          <p>
            You may cancel an order (or one vendor’s part of it) until
            that part ships. Cancellations restore stock, reverse the
            vendor commission, and refund what you paid for the
            cancelled part — see the Refund Policy for timelines.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Vendors and delivery partners
          </h2>
          <p>
            Vendors are approved by the platform before their products
            are visible, set their own prices and stock, and are
            responsible for the accuracy of their listings and their
            statutory identifiers (GSTIN/FSSAI) where provided.
            Delivery partners are independent operators who accept or
            are assigned deliveries and are responsible for cash
            collected on COD orders until it is remitted.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Demo disclaimer
          </h2>
          <p>
            This build is an assignment demonstration. Accounts,
            payments and deliveries are simulated end-to-end; nothing
            here is an offer to sell real goods.
          </p>
        </section>
      </div>
    </main>
  );
}
