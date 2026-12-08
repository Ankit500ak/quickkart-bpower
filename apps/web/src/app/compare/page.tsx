"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import BestPriceBoard from "@/components/BestPriceBoard";
import PriceRows from "@/components/PriceRows";
import ProductTile from "@/components/ProductTile";
import {
  api,
  type Category,
  type CompareProduct,
  type CompareParams,
} from "@/lib/api";
import { inr } from "@/lib/format";

const PLATFORMS = ["Blinkit", "Zepto", "QuickKart"];
const inputCls = "input";

function CompareInner() {
  const searchParams = useSearchParams();
  const [q, setQ] = useState(searchParams.get("q") ?? "");
  const [platform, setPlatform] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState<NonNullable<CompareParams["sort"]>>("name");
  const [categories, setCategories] = useState<Category[]>([]);
  const [results, setResults] = useState<CompareProduct[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.categories().then(setCategories).catch(() => setCategories([]));
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .compareSearch({
        q,
        platform: platform || undefined,
        category: category || undefined,
        sort,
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
  }, [q, platform, category, sort]);

  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">
        Compare quick-commerce prices
      </h1>
      <p className="mt-2 max-w-3xl text-neutral-600 dark:text-neutral-400">
        One product, every platform. The lowest in-stock price is
        highlighted, and every price shows when it was fetched. Prices are
        stored snapshots (seeded for this demo) — not a live scrape; see
        the README&apos;s data honesty note.
      </p>

      <div className="card mt-6 flex flex-wrap items-end gap-3 p-4">
        <div className="min-w-64 flex-1">
          <label className="label" htmlFor="compare-search">
            Search products
          </label>
          <input
            id="compare-search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Try “Amul Milk”"
            className={`${inputCls} w-full`}
          />
        </div>
        <div>
          <label className="label" htmlFor="compare-platform">
            Platform
          </label>
          <select
            id="compare-platform"
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            className={inputCls}
            aria-label="Filter by platform"
          >
            <option value="">All platforms</option>
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="compare-category">
            Category
          </label>
          <select
            id="compare-category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className={inputCls}
            aria-label="Filter by category"
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="compare-sort">
            Sort
          </label>
          <select
            id="compare-sort"
            value={sort}
            onChange={(e) => setSort(e.target.value as typeof sort)}
            className={inputCls}
            aria-label="Sort results"
          >
            <option value="name">Name</option>
            <option value="price_asc">Lowest price first</option>
            <option value="price_desc">Highest price first</option>
          </select>
        </div>
      </div>

      {error && (
        <p className="alert-error mt-6">Could not load prices: {error}</p>
      )}

      {results === null ? (
        <p className="mt-8 text-neutral-500">Loading prices…</p>
      ) : results.length === 0 ? (
        <div className="card mt-8 p-8 text-center text-neutral-500">
          No products match. Try a different search or filter.
        </div>
      ) : (
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {results.map((r) => (
            <article key={r.product_id} className="card p-5">
              <div className="flex items-start gap-4">
                <ProductTile
                  name={r.name}
                  quantityLabel={r.quantity_label}
                  size="sm"
                />
                <div className="min-w-0">
                  <h2 className="text-lg font-semibold">
                    <Link
                      href={`/compare/${r.product_id}`}
                      className="hover:text-emerald-700"
                    >
                      {r.name}
                    </Link>
                  </h2>
                  <p className="text-sm text-neutral-500">
                    {[r.brand, r.quantity_label, r.category]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                  {r.lowest_price !== null && (
                    <p className="mt-1 text-sm">
                      Best:{" "}
                      <span className="font-bold text-emerald-700 dark:text-emerald-400">
                        {inr(r.lowest_price)}
                      </span>
                    </p>
                  )}
                </div>
              </div>
              <div className="mt-3 border-t border-neutral-100 pt-2 dark:border-neutral-800">
                <PriceRows prices={r.prices} />
              </div>
            </article>
          ))}
        </div>
      )}

      {q === "" && (
        <div className="mt-12 max-w-3xl">
          <BestPriceBoard limit={8} />
        </div>
      )}
    </main>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">Loading…</main>}>
      <CompareInner />
    </Suspense>
  );
}
