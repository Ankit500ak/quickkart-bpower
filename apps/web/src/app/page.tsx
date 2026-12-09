import Link from "next/link";
import BestPriceBoard from "@/components/BestPriceBoard";
import CategoryRail from "@/components/CategoryRail";
import HomeMarket from "@/components/HomeMarket";
import RecommendedSection from "@/components/RecommendedSection";

export default function Home() {
  return (
    <main className="mx-auto max-w-7xl px-4 pb-6 sm:px-6">
      {/* ---- Offer strip (honest copy: what the demo actually does) ---- */}
      <section className="relative mt-4 overflow-hidden rounded-3xl bg-gradient-to-br from-brand via-[#f9d976] to-[#fdf3c9] px-6 py-8 shadow-sm sm:px-10 sm:py-10">
        <div
          aria-hidden
          className="absolute -top-16 -right-10 h-56 w-56 rounded-full bg-cart/15"
        />
        <div
          aria-hidden
          className="absolute -right-4 -bottom-20 h-48 w-48 rounded-full bg-white/40"
        />
        <div className="relative max-w-2xl">
          <p className="text-xs font-extrabold tracking-widest text-cart-deep uppercase">
            Compare · Shop · Save
          </p>
          <h1 className="mt-2 text-3xl leading-tight font-black tracking-tight text-ink sm:text-4xl">
            Groceries at the best price, compared across 3 platforms.
          </h1>
          <p className="mt-3 max-w-xl text-[15px] leading-relaxed font-medium text-black/60">
            See Blinkit, Zepto and QuickKart prices side by side for every
            product — the best deal is highlighted, and every price carries
            its fetch time. Then buy from local vendors in one order that
            splits per vendor automatically.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/compare" className="btn-cart">
              Compare prices
            </Link>
            <Link
              href="/marketplace"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-white/90 px-5 py-3 text-sm font-bold text-ink shadow-md transition hover:bg-white"
            >
              Shop marketplace
            </Link>
          </div>
        </div>
      </section>

      {/* ---- Shop by category ---- */}
      <section className="mt-12">
        <h2 className="section-title">Shop by category</h2>
        <p className="section-sub">
          Dairy &amp; eggs, fruits &amp; vegetables, atta, masala, snacks
          and more — tap a category to shop it in the marketplace.
        </p>
        <div className="mt-5">
          <CategoryRail linkBase="/marketplace" />
        </div>
      </section>

      {/* ---- Recommended for you ---- */}
      <RecommendedSection className="mt-12" />

      {/* ---- Best deals ---- */}
      <div className="mt-12">
        <BestPriceBoard limit={6} />
      </div>

      {/* ---- Marketplace grid ---- */}
      <div className="mt-12">
        <HomeMarket />
      </div>

      <p className="mt-12 max-w-3xl text-xs leading-relaxed text-neutral-400">
        Demo accounts (password <code>demo1234</code>):{" "}
        <code>customer@demo.in</code>, <code>vendor@demo.in</code>,{" "}
        <code>vendor2@demo.in</code>, <code>rider@demo.in</code> (delivery
        partner), <code>admin@demo.in</code>. Prices are
        labelled snapshots with fetch times — see the repo README&apos;s
        data honesty note.
      </p>
    </main>
  );
}
