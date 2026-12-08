"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type CompareProduct } from "@/lib/api";
import { inr } from "@/lib/format";

/** Compact best-price board: cheapest products right now, from
 * /compare/lowest. Prices are stored snapshots — each row's product page
 * shows the fetch time per platform. */
export default function BestPriceBoard({ limit = 6 }: { limit?: number }) {
  const [rows, setRows] = useState<CompareProduct[] | null>(null);

  useEffect(() => {
    api
      .compareLowest()
      .then((r) => setRows(r.results.slice(0, limit)))
      .catch(() => setRows([]));
  }, [limit]);

  if (rows === null) {
    return <p className="text-sm text-neutral-500">Loading best prices…</p>;
  }
  if (rows.length === 0) return null;

  return (
    <section>
      <h2 className="text-xl font-semibold">Best-price board</h2>
      <p className="mt-1 text-sm text-neutral-500">
        Lowest available price per product across Blinkit, Zepto and
        QuickKart (snapshot data — see each product for fetch times).
      </p>
      <ul className="mt-4 divide-y divide-neutral-100 rounded-lg border border-neutral-200 dark:divide-neutral-800 dark:border-neutral-800">
        {rows.map((r) => {
          const best = r.prices.find((p) => p.is_lowest);
          return (
            <li key={r.product_id}>
              <Link
                href={`/compare/${r.product_id}`}
                className="flex flex-wrap items-baseline gap-x-3 px-4 py-3 hover:bg-neutral-50 dark:hover:bg-neutral-900"
              >
                <span className="font-medium">
                  {r.name}
                  <span className="ml-2 text-sm text-neutral-400">
                    {r.quantity_label}
                  </span>
                </span>
                <span className="ml-auto font-semibold text-emerald-700">
                  {inr(r.lowest_price)}
                </span>
                {best && (
                  <span className="text-sm text-neutral-500">
                    on {best.platform}
                  </span>
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
