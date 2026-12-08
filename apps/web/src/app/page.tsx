import Link from "next/link";
import BestPriceBoard from "@/components/BestPriceBoard";

export default function Home() {
  return (
    <main className="mx-auto max-w-6xl px-6 py-14">
      <p className="text-sm font-medium uppercase tracking-wide text-emerald-600">
        QuickKart Compare
      </p>
      <h1 className="mt-3 max-w-3xl text-4xl font-bold leading-tight">
        Compare quick-commerce prices. Buy from local vendors.
      </h1>
      <p className="mt-4 max-w-3xl text-lg text-neutral-600 dark:text-neutral-400">
        One catalog powering both a Blinkit / Zepto price comparison and a
        multi-vendor marketplace. Search a product to see per-platform
        prices with the lowest highlighted — or shop the marketplace and
        check out from multiple vendors in a single order that splits
        automatically per vendor.
      </p>
      <div className="mt-8 flex gap-4">
        <Link
          href="/compare"
          className="rounded-lg bg-emerald-600 px-5 py-2.5 font-medium text-white hover:bg-emerald-700"
        >
          Compare prices
        </Link>
        <Link
          href="/marketplace"
          className="rounded-lg border border-neutral-300 px-5 py-2.5 font-medium hover:bg-neutral-100 dark:border-neutral-700 dark:hover:bg-neutral-800"
        >
          Marketplace
        </Link>
      </div>

      <div className="mt-14 max-w-3xl">
        <BestPriceBoard limit={6} />
      </div>

      <p className="mt-12 max-w-3xl text-sm text-neutral-500">
        Demo accounts (password <code>demo1234</code>):{" "}
        <code>customer@demo.in</code>, <code>vendor@demo.in</code>,{" "}
        <code>vendor2@demo.in</code>, <code>admin@demo.in</code>. Prices are
        labelled snapshots with fetch times — see the repo README&apos;s
        data honesty note.
      </p>
    </main>
  );
}
