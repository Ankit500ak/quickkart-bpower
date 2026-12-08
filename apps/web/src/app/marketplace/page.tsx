"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import CategoryRail from "@/components/CategoryRail";
import ProductCard from "@/components/ProductCard";
import { SearchIcon } from "@/components/icons";
import { api, type Product } from "@/lib/api";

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
  const [products, setProducts] = useState<Product[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .products({ search, category: category || undefined, sort })
      .then((r) => {
        if (!cancelled) {
          setProducts(r.results);
          setError(null);
        }
      })
      .catch((e: Error) => {
        if (!cancelled) {
          setProducts([]);
          setError(e.message);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [search, category, sort]);

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <h1 className="section-title">Marketplace</h1>
      <p className="mt-1 max-w-3xl text-sm text-neutral-500">
        Products sold by approved local vendors on QuickKart. One checkout
        can span several vendors — the order splits per vendor
        automatically, with commission settled per vendor.
      </p>

      <div className="mt-6">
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

      {products === null ? (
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
