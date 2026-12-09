import type { PriceOut } from "@/lib/api";
import { inr, timeAgo } from "@/lib/format";

/** Brand dot per platform, so rows scan quickly. */
const PLATFORM_DOT: Record<string, string> = {
  Blinkit: "bg-yellow-400",
  Zepto: "bg-violet-500",
  QuickKart: "bg-emerald-500",
};

/**
 * Per-platform price-tag rows for one product. The lowest IN-STOCK
 * price is the "Best Deal" — tinted green with a filled pill;
 * out-of-stock rows are shown but never highlighted (the API computes
 * is_lowest with the same rule).
 */
export default function PriceRows({ prices }: { prices: PriceOut[] }) {
  if (prices.length === 0) {
    return <p className="text-sm text-neutral-500">No prices recorded yet.</p>;
  }
  return (
    <>
    <ul className="space-y-1.5">
      {prices.map((p) => (
        <li
          key={p.platform}
          className={`flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl px-3 py-2.5 ${
            p.is_lowest
              ? "bg-cart-soft ring-1 ring-cart/50 dark:bg-emerald-950/40 dark:ring-emerald-800"
              : "bg-neutral-50 ring-1 ring-neutral-100 dark:bg-neutral-800/40 dark:ring-neutral-800"
          } ${!p.in_stock ? "opacity-70" : ""}`}
        >
          <span className="pill bg-white text-neutral-700 shadow-sm dark:bg-neutral-900 dark:text-neutral-200">
            <span
              aria-hidden
              className={`h-2 w-2 shrink-0 rounded-full ${PLATFORM_DOT[p.platform] ?? "bg-neutral-400"}`}
            />
            {p.platform}
          </span>
          <span
            className={`text-lg font-extrabold ${p.is_lowest ? "text-cart-deep dark:text-emerald-400" : "text-neutral-800 dark:text-neutral-100"}`}
          >
            {inr(p.price)}
          </span>
          {p.mrp && Number(p.mrp) > Number(p.price) && (
            <span className="text-sm text-neutral-400 line-through">
              {inr(p.mrp)}
            </span>
          )}
          {p.discount_pct && Number(p.discount_pct) > 0 && (
            <span className="pill pill-green">
              {Number(p.discount_pct).toFixed(0)}% off
            </span>
          )}
          {p.is_lowest && (
            <span className="pill bg-cart text-white shadow-sm">
              Best Deal
            </span>
          )}
          {p.in_stock ? (
            <span className="text-xs font-medium text-neutral-500">
              In stock
            </span>
          ) : (
            <span className="pill pill-red">Out of stock</span>
          )}
          {p.delivery_eta_minutes != null && (
            <span className="text-xs font-medium text-neutral-500">
              Delivery in ~{p.delivery_eta_minutes} min
            </span>
          )}
          <span className="ml-auto flex items-center gap-2 text-xs text-neutral-400">
            updated {timeAgo(p.fetched_at)}
            {p.source === "live" ? (
              <span className="pill bg-emerald-600 text-white shadow-sm">
                LIVE
              </span>
            ) : (
              <span className="pill bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                SNAPSHOT
              </span>
            )}
            {p.source_url && (
              <a
                href={p.source_url}
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-cart-deep hover:underline dark:text-emerald-400"
              >
                Source ↗
              </a>
            )}
          </span>
        </li>
      ))}
    </ul>
    <p className="mt-2 text-[11px] text-neutral-400">
      LIVE = captured from the platform by the latest collector run ·
      SNAPSHOT = last recorded price for that platform (see
      docs/DATA_SOURCES.md).
    </p>
    </>
  );
}
