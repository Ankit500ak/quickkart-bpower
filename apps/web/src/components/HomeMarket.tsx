"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import ProductCard from "@/components/ProductCard";
import { api, type Product } from "@/lib/api";

/** Home-page marketplace section: the first products from the same
 * catalog the marketplace page sells, in the shared product-card grid. */
export default function HomeMarket() {
  const [products, setProducts] = useState<Product[] | null>(null);

  useEffect(() => {
    api
      .products({})
      .then((r) => setProducts(r.results.slice(0, 10)))
      .catch(() => setProducts([]));
  }, []);

  return (
    <section>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 className="section-title">Shop the marketplace</h2>
          <p className="mt-1 text-sm text-neutral-500">
            Sold by local vendors on QuickKart — one checkout can span
            several vendors and splits per vendor automatically.
          </p>
        </div>
        <Link
          href="/marketplace"
          className="text-sm font-bold text-cart hover:text-cart-deep"
        >
          View all products →
        </Link>
      </div>

      {products === null ? (
        <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {[0, 1, 2, 3, 4].map((i) => (
            <div
              key={i}
              className="h-64 animate-pulse rounded-2xl bg-neutral-200/70 dark:bg-neutral-800"
            />
          ))}
        </div>
      ) : products.length === 0 ? (
        <p className="mt-5 text-sm text-neutral-500">No products yet.</p>
      ) : (
        <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </section>
  );
}
