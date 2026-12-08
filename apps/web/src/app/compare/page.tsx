"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import BestPriceBoard from "@/components/BestPriceBoard";
import PriceRows from "@/components/PriceRows";
import {
  api,
  type Category,
  type CompareProduct,
  type CompareParams,
} from "@/lib/api";

const PLATFORMS = ["Blinkit", "Zepto", "QuickKart"];
const inputCls =
  "rounded-lg border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900";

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
    <main className="mx-auto max-w-6xl px-6 py-10">
      <h1 className="text-3xl font-bold">Compare quick-commerce prices</h1>
      <p className="mt-2 text-neutral-600 dark:text-neutral-400">
        One product, every platform. The lowest in-stock price is
        highlighted, and every price shows when it was fetched. Prices are
        stored snapshots (seeded for this demo) — not a live scrape; see
        the README&apos;s data honesty note.
      </p>

      <div className="mt-6 flex flex-wrap gap-3">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search products — try “Amul Milk”"
          className={`${inputCls} min-w-64 flex-1`}
        />
        <select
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
        <select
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
        <select
          value={sort}
          onChange={(e) => setSort(e.target.value as typeof sort)}
          className={inputCls}
          aria-label="Sort results"
        >
          <option value="name">Sort: name</option>
          <option value="price_asc">Sort: lowest price first</option>
          <option value="price_desc">Sort: highest price first</option>
        </select>
      </div>

      {error && (
        <p className="mt-6 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          Could not load prices: {error}
        </p>
      )}

      {results === null ? (
        <p className="mt-8 text-neutral-500">Loading prices…</p>
      ) : results.length === 0 ? (
        <p className="mt-8 text-neutral-500">
          No products match. Try a different search or filter.
        </p>
      ) : (
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {results.map((r) => (
            <article
              key={r.product_id}
              className="rounded-xl border border-neutral-200 p-5 dark:border-neutral-800"
            >
              <div className="flex items-baseline justify-between gap-3">
                <h2 className="text-lg font-semibold">
                  <Link
                    href={`/compare/${r.product_id}`}
                    className="hover:text-emerald-700"
                  >
                    {r.name}
                  </Link>
                </h2>
                <span className="text-sm text-neutral-400">
                  {r.quantity_label}
                </span>
              </div>
              <p className="text-sm text-neutral-500">
                {[r.brand, r.category].filter(Boolean).join(" · ")}
              </p>
              <div className="mt-3">
                <PriceRows prices={r.prices} />
              </div>
            </article>
          ))}
        </div>
      )}

      {q === "" && (
        <div className="mt-14">
          <BestPriceBoard limit={8} />
        </div>
      )}
    </main>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<main className="mx-auto max-w-6xl px-6 py-10">Loading…</main>}>
      <CompareInner />
    </Suspense>
  );
}
