"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import BestPriceBoard from "@/components/BestPriceBoard";
import CategoryRail from "@/components/CategoryRail";
import PriceRows from "@/components/PriceRows";
import ProductTile from "@/components/ProductTile";
import { SearchIcon } from "@/components/icons";
import {
  api,
  type CompareProduct,
  type CompareParams,
} from "@/lib/api";
import { inr } from "@/lib/format";

const PLATFORMS = ["Blinkit", "Zepto", "QuickKart"];

function CompareInner() {
  const searchParams = useSearchParams();
  const paramQ = searchParams.get("q");
  const paramCategory = searchParams.get("category");
  // Search text and category follow the URL (the header search bar and
  // category links drive this page); local edits override the param
  // until the param itself changes again.
  const [qState, setQState] = useState({ param: paramQ, value: paramQ ?? "" });
  const q = qState.param === paramQ ? qState.value : (paramQ ?? "");
  const setQ = (v: string) => setQState({ param: paramQ, value: v });
  const [catState, setCatState] = useState({
    param: paramCategory,
    value: paramCategory ?? "",
  });
  const category =
    catState.param === paramCategory
      ? catState.value
      : (paramCategory ?? "");
  const setCategory = (slug: string) =>
    setCatState({ param: paramCategory, value: slug });
  const [platform, setPlatform] = useState("");
  const [sort, setSort] = useState<NonNullable<CompareParams["sort"]>>("name");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [results, setResults] = useState<CompareProduct[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .compareSearch({
        q,
        platform: platform || undefined,
        category: category || undefined,
        sort,
        min_price: minPrice || undefined,
        max_price: maxPrice || undefined,
      })
      .then((r) => {
        if (!cancelled) {
          setResults(r.results);
          setError(null);
        }
      })
      .catch((e: Error) => {
        if (!cancelled) {
          setResults([]);
          setError(e.message);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [q, platform, category, sort, minPrice, maxPrice]);

  const platformPill = (p: string) =>
    `rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition ${
      platform === p
        ? "bg-cart text-white shadow-sm"
        : "bg-white text-neutral-600 ring-1 ring-neutral-200 hover:ring-cart/50 dark:bg-neutral-900 dark:text-neutral-300 dark:ring-neutral-700"
    }`;

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <h1 className="section-title">Compare quick-commerce prices</h1>
      <p className="mt-1 max-w-3xl text-sm text-neutral-500">
        One product, every platform. The best in-stock deal is highlighted,
        and every price shows when it was fetched. Prices are stored
        snapshots (seeded for this demo) — not a live scrape; see the
        README&apos;s data honesty note.
      </p>

      <div className="mt-6">
        <CategoryRail active={category} onSelect={setCategory} />
      </div>

      {/* Sticky deals toolbar, tucked under the site header. */}
      <div className="z-30 mt-5 rounded-2xl border border-neutral-200 bg-[#f6f7f4]/95 p-3 shadow-sm backdrop-blur lg:sticky lg:top-[124px] dark:border-neutral-800 dark:bg-neutral-900/95">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-56 flex-1">
            <SearchIcon className="pointer-events-none absolute top-1/2 left-3.5 h-4.5 w-4.5 -translate-y-1/2 text-neutral-400" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Try “Amul Milk”"
              className="input w-full rounded-full bg-white py-2.5 pl-10"
              aria-label="Search products to compare"
            />
          </div>
          <div
            className="flex flex-wrap items-center gap-1.5"
            role="group"
            aria-label="Filter by platform"
          >
            <button
              type="button"
              onClick={() => setPlatform("")}
              className={platformPill("")}
              aria-pressed={platform === ""}
            >
              All platforms
            </button>
            {PLATFORMS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPlatform(p)}
                className={platformPill(p)}
                aria-pressed={platform === p}
              >
                {p}
              </button>
            ))}
          </div>
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value as typeof sort)}
            className="input rounded-full"
            aria-label="Sort results"
          >
            <option value="name">Sort: Name</option>
            <option value="price_asc">Lowest price first</option>
            <option value="price_desc">Highest price first</option>
          </select>
          <div
            className="flex items-center gap-1.5"
            role="group"
            aria-label="Filter by price range"
          >
            <span className="text-[13px] font-semibold text-neutral-500">
              ₹
            </span>
            <input
              type="number"
              min="0"
              value={minPrice}
              onChange={(e) => setMinPrice(e.target.value)}
              placeholder="Min"
              className="input w-24 rounded-full bg-white py-2"
              aria-label="Minimum best price"
            />
            <span className="text-neutral-400">–</span>
            <input
              type="number"
              min="0"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="Max"
              className="input w-24 rounded-full bg-white py-2"
              aria-label="Maximum best price"
            />
          </div>
        </div>
      </div>

      {error && (
        <p className="alert-error mt-6">Could not load prices: {error}</p>
      )}

      {results === null ? (
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-52 animate-pulse rounded-2xl bg-neutral-200/70 dark:bg-neutral-800"
            />
          ))}
        </div>
      ) : results.length === 0 ? (
        <div className="card mt-6 rounded-3xl p-10 text-center">
          <p className="text-base font-semibold text-neutral-700 dark:text-neutral-200">
            No products match
          </p>
          <p className="mt-1 text-sm text-neutral-500">
            Try a different search or clear the platform filter.
          </p>
          <button
            type="button"
            onClick={() => {
              setQ("");
              setPlatform("");
              setCategory("");
              setMinPrice("");
              setMaxPrice("");
            }}
            className="btn-outline mt-4"
          >
            Clear search &amp; filters
          </button>
        </div>
      ) : (
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {results.map((r) => (
            <article
              key={r.product_id}
              className="rounded-2xl border border-neutral-200 bg-white p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] transition hover:shadow-[0_12px_36px_rgba(0,0,0,0.08)] dark:border-neutral-800 dark:bg-neutral-900"
            >
              <div className="flex items-start gap-3.5">
                <ProductTile
                  name={r.name}
                  quantityLabel={r.quantity_label}
                  imageUrl={r.image_url}
                  categorySlug={r.category_slug}
                  size="sm"
                />
                <div className="min-w-0 flex-1">
                  <h2 className="line-clamp-2 leading-snug font-semibold text-neutral-800 dark:text-neutral-100">
                    <Link
                      href={`/compare/${r.product_id}`}
                      className="hover:text-cart-deep"
                    >
                      {r.name}
                    </Link>
                  </h2>
                  <p className="mt-0.5 text-xs text-neutral-500">
                    {[r.brand, r.quantity_label, r.category]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
                {r.lowest_price !== null && (
                  <div className="shrink-0 text-right">
                    <p className="text-[11px] font-semibold tracking-wide text-neutral-400 uppercase">
                      Best
                    </p>
                    <p className="text-xl leading-none font-extrabold text-cart-deep dark:text-emerald-400">
                      {inr(r.lowest_price)}
                    </p>
                  </div>
                )}
              </div>
              <div className="mt-3.5">
                <PriceRows prices={r.prices} />
              </div>
            </article>
          ))}
        </div>
      )}

      {q === "" && platform === "" && (
        <div className="mt-12">
          <BestPriceBoard limit={6} />
        </div>
      )}
    </main>
  );
}

export default function ComparePage() {
  return (
    <Suspense
      fallback={
        <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">Loading…</main>
      }
    >
      <CompareInner />
    </Suspense>
  );
}
