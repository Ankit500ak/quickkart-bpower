import type { PriceOut } from "@/lib/api";
import { inr, timeAgo } from "@/lib/format";

/**
 * Per-platform price rows for one product. The lowest IN-STOCK price is
 * highlighted; out-of-stock rows are shown but never highlighted (the API
 * computes is_lowest with the same rule).
 */
export default function PriceRows({ prices }: { prices: PriceOut[] }) {
  if (prices.length === 0) {
    return <p className="text-sm text-neutral-500">No prices recorded yet.</p>;
  }
  return (
    <ul className="divide-y divide-neutral-100 dark:divide-neutral-800">
      {prices.map((p) => (
        <li
          key={p.platform}
          className={`flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2 px-2 -mx-2 rounded ${
            p.is_lowest
              ? "bg-emerald-50 ring-1 ring-emerald-200 dark:bg-emerald-950/40 dark:ring-emerald-900"
              : ""
          }`}
        >
          <span className="w-24 font-medium">{p.platform}</span>
          <span className="text-lg font-semibold">{inr(p.price)}</span>
          {p.mrp && Number(p.mrp) > Number(p.price) && (
            <span className="text-sm text-neutral-400 line-through">
              {inr(p.mrp)}
            </span>
          )}
          {p.discount_pct && Number(p.discount_pct) > 0 && (
            <span className="text-sm font-medium text-emerald-600">
              {Number(p.discount_pct).toFixed(0)}% off
            </span>
          )}
          {p.is_lowest && (
            <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-xs font-semibold text-white">
              Lowest price
            </span>
          )}
          <span
            className={`text-sm ${p.in_stock ? "text-neutral-500" : "font-medium text-red-600"}`}
          >
            {p.in_stock ? "In stock" : "Out of stock"}
          </span>
          <span className="ml-auto text-xs text-neutral-400">
            updated {timeAgo(p.fetched_at)} · source: {p.source}
          </span>
        </li>
      ))}
    </ul>
  );
}
