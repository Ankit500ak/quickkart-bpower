"use client";

import { useSearchParams } from "next/navigation";
import {
  Suspense,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import CategoryRail from "@/components/CategoryRail";
import ProductCard from "@/components/ProductCard";
import RecommendedSection from "@/components/RecommendedSection";
import { SearchIcon } from "@/components/icons";
import { api, type Product } from "@/lib/api";

const PAGE_SIZE = 8;

function MarketplaceInner() {
  const searchParams = useSearchParams();
  const paramCategory = searchParams.get("category") ?? "";
  const [search, setSearch] = useState("");
  // The category follows the URL param (category rail links land here);
  // a local rail click overrides it until the param changes again.
  const [catState, setCatState] = useState({
    param: paramCategory,
    value: paramCategory,
  });
  const category =
    catState.param === paramCategory ? catState.value : paramCategory;
  const setCategory = (slug: string) =>
    setCatState({ param: paramCategory, value: slug });
  const [sort, setSort] = useState("name");

  /* ---------------- infinite scroll state ----------------
   * The grid pages through GET /api/v1/products (page/page_size).
   * An IntersectionObserver sentinel with a 600px rootMargin PRELOADS
   * the next page before the user reaches the bottom; pages append
   * with dedupe by product id. Changing search/category/sort resets
   * the whole scroll state. All setState happens inside promise
   * handlers (the codebase's fetch pattern). */
  const [products, setProducts] = useState<Product[]>([]);
  const [initialLoading, setInitialLoading] = useState(true);
  const [total, setTotal] = useState(0);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pageRef = useRef(0);
  const loadingRef = useRef(false);
  const doneRef = useRef(false);
  const keyRef = useRef("");
  const filtersRef = useRef({ search, category, sort });
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    filtersRef.current = { search, category, sort };
  }, [search, category, sort]);

  // NOTE: no synchronous setState in this helper — every state update
  // happens inside the promise handlers (the codebase fetch pattern,
  // and what the react-hooks set-state-in-effect rule requires).
  const fetchPage = useCallback(
    (page: number, f: { search: string; category: string; sort: string }) => {
      if (loadingRef.current) return;
      loadingRef.current = true;
      const key = keyRef.current;
      api
        .products({
          search: f.search,
          category: f.category || undefined,
          sort: f.sort,
          page,
          page_size: PAGE_SIZE,
        })
        .then((r) => {
          if (keyRef.current !== key) return; // filters changed mid-flight
          pageRef.current = page;
          setTotal(r.count);
          setProducts((prev) => {
            const base = page === 1 ? [] : prev;
            const seen = new Set(base.map((p) => p.id));
            return [...base, ...r.results.filter((p) => !seen.has(p.id))];
          });
          doneRef.current =
            page * PAGE_SIZE >= r.count || r.results.length === 0;
          setError(null);
          setInitialLoading(false);
        })
        .catch((e: Error) => {
          if (keyRef.current !== key) return;
          if (page === 1) {
            setProducts([]);
            setError(e.message);
            setInitialLoading(false);
          }
        })
        .finally(() => {
          if (keyRef.current === key) loadingRef.current = false;
          setLoadingMore(false);
        });
    },
    []
  );

  // Reset + first page whenever the filters change.
  useEffect(() => {
    keyRef.current = `${search}|${category}|${sort}`;
    pageRef.current = 0;
    doneRef.current = false;
    loadingRef.current = false;
    fetchPage(1, { search, category, sort });
  }, [search, category, sort, fetchPage]);

  // Preload sentinel: 600px rootMargin starts the next fetch early.
  useEffect(() => {
    const el = sentinelRef.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting) && !doneRef.current) {
          setLoadingMore(true);
          fetchPage(pageRef.current + 1, filtersRef.current);
        }
      },
      { rootMargin: "600px" }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [fetchPage]);

  const exhausted =
    products.length > 0 && !loadingMore && total > 0 &&
    products.length >= total;

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <h1 className="section-title">Marketplace</h1>
      <p className="mt-1 max-w-3xl text-sm text-neutral-500">
        Products sold by approved local vendors on QuickKart. One checkout
        can span several vendors — the order splits per vendor
        automatically, with commission settled per vendor.
      </p>

      <RecommendedSection className="mt-8" limit={5} />

      <div className="mt-10">
        <CategoryRail active={category} onSelect={setCategory} />
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <div className="relative min-w-60 flex-1">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-3.5 h-4.5 w-4.5 -translate-y-1/2 text-neutral-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search the marketplace"
            className="input w-full rounded-full py-2.5 pl-10"
            aria-label="Search products"
          />
        </div>
        <select
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className="input rounded-full"
          aria-label="Sort products"
        >
          <option value="name">Sort: Name</option>
          <option value="price_asc">Price low → high</option>
          <option value="price_desc">Price high → low</option>
        </select>
      </div>

      {error && (
        <p className="alert-error mt-6">Could not load products: {error}</p>
      )}

      {initialLoading ? (
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => (
            <div
              key={i}
              className="h-64 animate-pulse rounded-2xl bg-neutral-200/70 dark:bg-neutral-800"
            />
          ))}
        </div>
      ) : products.length === 0 ? (
        <div className="card mt-6 rounded-3xl p-10 text-center">
          <p className="text-base font-semibold text-neutral-700 dark:text-neutral-200">
            Nothing matches that search
          </p>
          <p className="mt-1 text-sm text-neutral-500">
            Try a different product name or category.
          </p>
          <button
            type="button"
            onClick={() => {
              setSearch("");
              setCategory("");
            }}
            className="btn-outline mt-4"
          >
            Clear search &amp; filters
          </button>
        </div>
      ) : (
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}

      {loadingMore && (
        <div
          className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5"
          aria-label="Loading more products"
        >
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-64 animate-pulse rounded-2xl bg-neutral-200/70 dark:bg-neutral-800"
            />
          ))}
        </div>
      )}

      {exhausted && (
        <p className="mt-8 text-center text-sm text-neutral-400">
          You&apos;ve seen all {total} products
        </p>
      )}

      {/* Scroll sentinel — the observer preloads the next page as this
          approaches the viewport (600px rootMargin). */}
      <div ref={sentinelRef} aria-hidden className="h-1" />
    </main>
  );
}

export default function MarketplacePage() {
  return (
    <Suspense
      fallback={
        <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">Loading…</main>
      }
    >
      <MarketplaceInner />
    </Suspense>
  );
}
