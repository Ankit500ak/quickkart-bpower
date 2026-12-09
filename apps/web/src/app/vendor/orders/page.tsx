"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiRequestError,
  type VendorSubOrder,
} from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { inr, timeAgo } from "@/lib/format";

/** Next states the vendor may pick for a sub-order in each state —
 * mirrors the API's transition table (the API is the real enforcer). */
const NEXT_STATES: Record<string, string[]> = {
  placed: ["confirmed", "cancelled"],
  confirmed: ["shipped", "cancelled"],
  shipped: ["delivered"],
  delivered: [],
  cancelled: [],
};

const STATUS_PILL: Record<string, string> = {
  placed: "pill-amber",
  confirmed: "pill-green",
  shipped: "pill-green",
  delivered: "pill-green",
  cancelled: "pill-red",
};

export default function VendorOrdersPage() {
  const { user, loading } = useRequireRole();
  const [orders, setOrders] = useState<VendorSubOrder[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [choices, setChoices] = useState<Record<string, string>>({});

  const load = useCallback(() => {
    api
      .vendorOrders()
      .then((rows) => {
        setOrders(rows);
        setChoices(
          Object.fromEntries(
            rows.map((r) => [r.id, NEXT_STATES[r.status]?.[0] ?? ""])
          )
        );
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user?.role !== "vendor") return;
    load();
    // New-order polling: refresh the board every 20s so a fresh
    // checkout shows up without a manual reload.
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [user, load]);

  async function updateStatus(sub: VendorSubOrder) {
    const target = choices[sub.id];
    if (!target) return;
    setBusyId(sub.id);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.vendorUpdateSubOrderStatus(sub.id, target);
      setNotice(`Order updated to “${updated.status}”.`);
      load();
    } catch (e) {
      setError(
        e instanceof ApiRequestError
          ? `${e.message} (HTTP ${e.status})`
          : e instanceof Error
            ? e.message
            : "Something went wrong"
      );
    } finally {
      setBusyId(null);
    }
  }

  if (loading)
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">Loading…</main>
    );
  if (!user) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "vendor") {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Vendor orders</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
            log in as a vendor
          </Link>{" "}
          (demo: <code>vendor@demo.in</code> / <code>demo1234</code>).
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-3xl font-bold tracking-tight">Your orders</h1>
        <Link
          href="/vendor/products"
          className="text-sm font-bold text-cart underline"
        >
          ← Back to products
        </Link>
      </div>
      <p className="mt-2 text-sm text-neutral-500">
        Every checkout that includes your products appears here as your
        sub-order — your items, your amounts. Other vendors&apos; slices of
        the same order are never shown: the API enforces that (a
        cross-vendor request returns HTTP 403).
      </p>

      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}

      {orders !== null && orders.some((o) => o.status === "placed") && (
        <div className="alert-success mt-4 flex flex-wrap items-center gap-2">
          <span className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-60" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-600" />
          </span>
          <strong>
            {orders.filter((o) => o.status === "placed").length} new
            order(s)
          </strong>
          <span>
            waiting to be confirmed — this page refreshes automatically
            every 20 seconds.
          </span>
        </div>
      )}

      {orders === null ? (
        <p className="mt-6 text-neutral-500">Loading orders…</p>
      ) : orders.length === 0 ? (
        <p className="mt-6 text-neutral-500">
          No orders for your products yet.
        </p>
      ) : (
        <div className="mt-6 space-y-4">
          {orders.map((sub) => (
            <section key={sub.id} className="card p-5">
              <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
                <div>
                  <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
                    Customer
                  </p>
                  <p className="font-semibold">{sub.customer_name}</p>
                  <p className="text-xs text-neutral-400">
                    {sub.customer_city ? `${sub.customer_city} · ` : ""}
                    {timeAgo(sub.placed_at)}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
                    Subtotal
                  </p>
                  <p className="font-semibold">{inr(sub.subtotal)}</p>
                </div>
                <div>
                  <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
                    Commission ({Number(sub.commission_rate)}%)
                  </p>
                  <p className="font-semibold">
                    −{inr(sub.commission_amount)}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
                    Your payout
                  </p>
                  <p className="font-semibold text-cart-deep dark:text-emerald-400">
                    {inr(sub.vendor_payout)}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
                    Payment
                  </p>
                  <p className="font-semibold">{sub.payment_status}</p>
                </div>
                <span
                  className={`pill ml-auto ${STATUS_PILL[sub.status] ?? ""}`}
                >
                  {sub.status}
                </span>
              </div>

              <ul className="mt-4 divide-y divide-neutral-100 text-sm dark:divide-neutral-800">
                {sub.items.map((item) => (
                  <li
                    key={item.product_id}
                    className="flex items-center gap-3 py-2"
                  >
                    <span className="font-medium">{item.name}</span>
                    <span className="text-xs text-neutral-400">
                      {item.quantity_label}
                    </span>
                    <span className="ml-auto text-neutral-500">
                      {item.qty} × {inr(item.unit_price)}
                    </span>
                    <span className="w-20 text-right font-semibold">
                      {inr(item.line_total)}
                    </span>
                  </li>
                ))}
              </ul>

              {NEXT_STATES[sub.status]?.length > 0 && (
                <div className="mt-4 flex items-center gap-2">
                  <label className="text-sm text-neutral-500" htmlFor={`st-${sub.id}`}>
                    Move to
                  </label>
                  <select
                    id={`st-${sub.id}`}
                    value={choices[sub.id] ?? ""}
                    onChange={(e) =>
                      setChoices((c) => ({ ...c, [sub.id]: e.target.value }))
                    }
                    className="input w-44 px-2 py-1.5"
                  >
                    {NEXT_STATES[sub.status].map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                  <button
                    onClick={() => updateStatus(sub)}
                    disabled={busyId === sub.id}
                    className="inline-flex min-h-10 items-center justify-center rounded-md bg-cart px-3 py-1.5 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60 sm:min-h-0"
                  >
                    {busyId === sub.id ? "Saving…" : "Update status"}
                  </button>
                </div>
              )}
            </section>
          ))}
        </div>
      )}
    </main>
  );
}
