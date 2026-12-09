import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy Policy — QuickKart" };

export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Privacy Policy</h1>
      <p className="mt-2 text-sm text-neutral-500">
        Last updated: December 2026 · QuickKart is a demonstration
        storefront built for an assignment; this policy describes how the
        demo handles the data it collects.
      </p>
      <div className="prose-sm mt-6 space-y-5 leading-relaxed text-neutral-700 dark:text-neutral-300">
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            What we collect
          </h2>
          <p>
            Account details (name, email, phone), delivery addresses you
            save or use at checkout, order and payment-attempt records,
            and — for vendors — store details including GSTIN/FSSAI
            identifiers you choose to provide. Card and UPI instruments
            are passed to the payment provider and are never stored on
            our servers; only a display-safe label (e.g. “Visa ••••
            4242”) is kept.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            How we use it
          </h2>
          <p>
            To run the marketplace: splitting orders per vendor,
            computing commissions, arranging delivery (your name, phone
            and address are shared with the assigned delivery partner
            for your order only), processing refunds, and keeping an
            audit trail of administrative actions. We do not sell
            personal data, and the demo sends no marketing email.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Demo accounts
          </h2>
          <p>
            The seeded demo accounts are public by design (their
            password is published with the submission) and exist only
            for evaluation. Anything you do while signed in as a demo
            account is visible to anyone else evaluating the build.
            Don’t enter real personal data into the demo.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Your choices
          </h2>
          <p>
            You can edit or delete saved addresses at any time from your
            address book, and ask for your account data to be removed by
            contacting the address below. Session tokens are stored in
            your browser’s local storage; logging out removes them.
          </p>
        </section>
        <section>
          <h2 className="text-lg font-semibold text-neutral-900 dark:text-neutral-50">
            Contact
          </h2>
          <p>
            Privacy questions: privacy@quickkart.demo (demonstration
            address for this assignment build).
          </p>
        </section>
      </div>
    </main>
  );
}
