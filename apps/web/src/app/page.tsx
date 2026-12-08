import Link from "next/link";
import BestPriceBoard from "@/components/BestPriceBoard";

export default function Home() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
      <div className="card overflow-hidden">
        <div className="border-l-4 border-emerald-500 px-6 py-8 sm:px-10 sm:py-10">
          <p className="text-sm font-semibold tracking-wide text-emerald-600 uppercase">
            QuickKart Compare
          </p>
          <h1 className="mt-3 max-w-3xl text-4xl font-bold leading-tight tracking-tight">
            Compare quick-commerce prices. Buy from local vendors.
          </h1>
          <p className="mt-4 max-w-3xl text-lg text-neutral-600 dark:text-neutral-400">
            One catalog powering both a Blinkit / Zepto price comparison and a
            multi-vendor marketplace. Search a product to see per-platform
            prices with the lowest highlighted — or shop the marketplace and
            check out from multiple vendors in a single order that splits
            automatically per vendor.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/compare" className="btn-primary">
              Compare prices
            </Link>
            <Link href="/marketplace" className="btn-outline">
              Marketplace
            </Link>
          </div>
        </div>
      </div>

      <div className="mt-10 max-w-3xl">
        <BestPriceBoard limit={6} />
      </div>

      <p className="mt-10 max-w-3xl text-sm text-neutral-500">
        Demo accounts (password <code>demo1234</code>):{" "}
        <code>customer@demo.in</code>, <code>vendor@demo.in</code>,{" "}
        <code>vendor2@demo.in</code>, <code>admin@demo.in</code>. Prices are
        labelled snapshots with fetch times — see the repo README&apos;s
        data honesty note.
      </p>
    </main>
  );
}
