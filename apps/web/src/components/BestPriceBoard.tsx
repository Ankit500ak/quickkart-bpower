"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import ProductTile from "@/components/ProductTile";
import { api, type CompareProduct } from "@/lib/api";
import { inr } from "@/lib/format";

const PLATFORM_DOT: Record<string, string> = {
  Blinkit: "bg-yellow-400",
  Zepto: "bg-violet-500",
  QuickKart: "bg-emerald-500",
};

/**
 * "Best deals right now" — deal cards from /compare/lowest. Each card
 * shows the cheapest platform for a product and the saving against the
 * priciest platform, both computed from the same snapshot rows the
 * compare page shows (nothing invented, fetch times live on the
 * product's compare page).
 */
export default function BestPriceBoard({ limit = 6 }: { limit?: number }) {
  const [rows, setRows] = useState<CompareProduct[] | null>(null);

  useEffect(() => {
    api
      .compareLowest()
      .then((r) => setRows(r.results.slice(0, limit)))
      .catch(() => setRows([]));
  }, [limit]);

  return (
    <section>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 className="section-title">Best deals right now</h2>
          <p className="mt-1 text-sm text-neutral-500">
            Lowest available price per product across Blinkit, Zepto and
            QuickKart — snapshot data, fetch times on each product page.
          </p>
        </div>
        <Link
          href="/compare"
          className="text-sm font-bold text-cart hover:text-cart-deep"
        >
          See all comparisons →
        </Link>
      </div>

      {rows === null ? (
        <div className="mt-5 grid grid-cols-2 gap-4 md:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className="h-44 animate-pulse rounded-2xl bg-neutral-200/70 dark:bg-neutral-800"
            />
          ))}
        </div>
      ) : rows.length === 0 ? (
        <p className="mt-5 text-sm text-neutral-500">
          No priced products yet.
        </p>
      ) : (
        <div className="mt-5 grid grid-cols-2 gap-4 md:grid-cols-3">
          {rows.map((r) => {
            const best = r.prices.find((p) => p.is_lowest);
            const inStock = r.prices.filter((p) => p.in_stock);
            const priciest =
              inStock.length > 1
                ? inStock.reduce((a, b) =>
                    Number(b.price) > Number(a.price) ? b : a
                  )
                : null;
            const saving =
              priciest && best && Number(priciest.price) > Number(best.price)
                ? Number(priciest.price) - Number(best.price)
                : 0;
            return (
              <Link
                key={r.product_id}
                href={`/compare/${r.product_id}`}
                className="group flex flex-col rounded-2xl border border-neutral-200 bg-white p-3 shadow-[0_1px_2px_rgba(0,0,0,0.04)] transition hover:shadow-[0_12px_36px_rgba(0,0,0,0.10)] dark:border-neutral-800 dark:bg-neutral-900"
              >
                <div className="rounded-xl bg-[#faf8f1] p-2 dark:bg-neutral-800/60">
                  <ProductTile
                    name={r.name}
                    quantityLabel={r.quantity_label}
                    imageUrl={r.image_url}
                    categorySlug={r.category_slug}
                    size="card"
                  />
                </div>
                <h3 className="mt-3 line-clamp-2 min-h-10 text-[15px] leading-snug font-medium text-neutral-800 dark:text-neutral-100">
                  {r.name}
                </h3>
                <p className="text-xs text-neutral-500">{r.quantity_label}</p>
                <div className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 pt-3">
                  <span className="text-lg font-extrabold text-cart-deep dark:text-emerald-400">
                    {inr(r.lowest_price)}
                  </span>
                  {best && (
                    <span className="pill bg-neutral-100 text-neutral-600 dark:bg-neutral-800 dark:text-neutral-300">
                      <span
                        aria-hidden
                        className={`h-2 w-2 rounded-full ${PLATFORM_DOT[best.platform] ?? "bg-neutral-400"}`}
                      />
                      {best.platform}
                    </span>
                  )}
                  {saving > 0 && priciest && (
                    <span className="text-xs font-semibold text-cart">
                      Save {inr(saving)} vs {priciest.platform}
                    </span>
                  )}
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </section>
  );
}
