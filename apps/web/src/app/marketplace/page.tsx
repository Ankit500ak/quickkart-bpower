"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AddToCartButton from "@/components/AddToCartButton";
import { api, type Category, type Product } from "@/lib/api";
import { inr } from "@/lib/format";

const inputCls =
  "rounded-lg border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900";

export default function MarketplacePage() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState("name");
  const [categories, setCategories] = useState<Category[]>([]);
  const [products, setProducts] = useState<Product[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.categories().then(setCategories).catch(() => setCategories([]));
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .products({
        search,
        category: category || undefined,
        sort,
      })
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
    <main className="mx-auto max-w-6xl px-6 py-10">
      <h1 className="text-3xl font-bold">Marketplace</h1>
      <p className="mt-2 text-neutral-600 dark:text-neutral-400">
        Products sold by approved local vendors on QuickKart. One checkout
        can span several vendors — the order splits per vendor
        automatically, with commission settled per vendor.
      </p>

      <div className="mt-6 flex flex-wrap gap-3">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search the marketplace"
          className={`${inputCls} min-w-64 flex-1`}
        />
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
          onChange={(e) => setSort(e.target.value)}
          className={inputCls}
          aria-label="Sort products"
        >
          <option value="name">Sort: name</option>
          <option value="price_asc">Sort: price low → high</option>
          <option value="price_desc">Sort: price high → low</option>
        </select>
      </div>

      {error && (
        <p className="mt-6 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          Could not load products: {error}
        </p>
      )}

      {products === null ? (
        <p className="mt-8 text-neutral-500">Loading products…</p>
      ) : products.length === 0 ? (
        <p className="mt-8 text-neutral-500">No products match.</p>
      ) : (
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {products.map((p) => (
            <article
              key={p.id}
              className="flex flex-col rounded-xl border border-neutral-200 p-5 dark:border-neutral-800"
            >
              <h2 className="text-lg font-semibold">
                <Link
                  href={`/marketplace/${p.id}`}
                  className="hover:text-emerald-700"
                >
                  {p.name}
                </Link>
              </h2>
              <p className="text-sm text-neutral-500">
                {[p.brand, p.quantity_label, p.category]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              <p className="mt-1 text-sm text-neutral-500">
                Sold by {p.vendor_store}
              </p>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="text-xl font-bold">{inr(p.price)}</span>
                {p.mrp && Number(p.mrp) > Number(p.price ?? 0) && (
                  <span className="text-sm text-neutral-400 line-through">
                    {inr(p.mrp)}
                  </span>
                )}
                <span
                  className={`ml-auto text-sm ${p.in_stock ? "text-neutral-500" : "font-medium text-red-600"}`}
                >
                  {p.in_stock ? "In stock" : "Out of stock"}
                </span>
              </div>
              <div className="mt-4">
                <AddToCartButton productId={p.id} disabled={!p.in_stock} />
              </div>
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
