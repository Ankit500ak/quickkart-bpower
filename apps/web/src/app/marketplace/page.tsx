"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AddToCartButton from "@/components/AddToCartButton";
import ProductTile from "@/components/ProductTile";
import { api, type Category, type Product } from "@/lib/api";
import { inr } from "@/lib/format";

const inputCls = "input";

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
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Marketplace</h1>
      <p className="mt-2 max-w-3xl text-neutral-600 dark:text-neutral-400">
        Products sold by approved local vendors on QuickKart. One checkout
        can span several vendors — the order splits per vendor
        automatically, with commission settled per vendor.
      </p>

      <div className="card mt-6 flex flex-wrap items-end gap-3 p-4">
        <div className="min-w-64 flex-1">
          <label className="label" htmlFor="market-search">
            Search products
          </label>
          <input
            id="market-search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search the marketplace"
            className={`${inputCls} w-full`}
          />
        </div>
        <div>
          <label className="label" htmlFor="market-category">
            Category
          </label>
          <select
            id="market-category"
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
          <label className="label" htmlFor="market-sort">
            Sort
          </label>
          <select
            id="market-sort"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className={inputCls}
            aria-label="Sort products"
          >
            <option value="name">Name</option>
            <option value="price_asc">Price low → high</option>
            <option value="price_desc">Price high → low</option>
          </select>
        </div>
      </div>

      {error && (
        <p className="alert-error mt-6">Could not load products: {error}</p>
      )}

      {products === null ? (
        <p className="mt-8 text-neutral-500">Loading products…</p>
      ) : products.length === 0 ? (
        <div className="card mt-8 p-8 text-center text-neutral-500">
          No products match.
        </div>
      ) : (
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {products.map((p) => {
            const discount =
              p.mrp && p.price && Number(p.mrp) > Number(p.price)
                ? Math.round((1 - Number(p.price) / Number(p.mrp)) * 100)
                : 0;
            return (
              <article
                key={p.id}
                className="card flex flex-col overflow-hidden transition hover:shadow-md"
              >
                <div className="relative p-4 pb-0">
                  <ProductTile name={p.name} quantityLabel={p.quantity_label} />
                  {discount > 0 && (
                    <span className="pill bg-emerald-600 text-white absolute top-6 left-6 shadow-sm">
                      {discount}% off
                    </span>
                  )}
                  {!p.in_stock && (
                    <span className="pill pill-red absolute top-6 right-6 shadow-sm">
                      Out of stock
                    </span>
                  )}
                </div>
                <div className="flex flex-1 flex-col p-5">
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
                  <p className="mt-2">
                    <span className="pill pill-neutral">Sold by {p.vendor_store}</span>
                  </p>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="text-xl font-bold">{inr(p.price)}</span>
                    {p.mrp && Number(p.mrp) > Number(p.price ?? 0) && (
                      <span className="text-sm text-neutral-400 line-through">
                        {inr(p.mrp)}
                      </span>
                    )}
                    <span
                      className={`ml-auto text-sm font-medium ${p.in_stock ? "text-emerald-600" : "text-red-600"}`}
                    >
                      {p.in_stock ? "In stock" : "Out of stock"}
                    </span>
                  </div>
                  <div className="mt-4 flex-1" />
                  <AddToCartButton productId={p.id} disabled={!p.in_stock} />
                </div>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
}
