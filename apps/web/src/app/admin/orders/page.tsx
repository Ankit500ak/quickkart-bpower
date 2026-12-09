"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import { api, type AdminOrderSummary } from "@/lib/api";
import { inr } from "@/lib/format";

const STATUSES = ["", "placed", "confirmed", "shipped", "delivered", "cancelled"];

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrderSummary[] | null>(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .adminOrders(status || undefined)
      .then((rows) => {
        if (!cancelled) {
          setOrders(rows);
          setError(null);
        }
      })
      .catch((e: Error) => {
        if (!cancelled) {
          setOrders([]);
          setError(e.message);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [status]);

  return (
    <AdminGate>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-extrabold tracking-tight">All orders</h2>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="input w-48 px-3 py-1.5"
          aria-label="Filter by order status"
        >
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s === "" ? "All statuses" : s}
            </option>
          ))}
        </select>
      </div>
      <p className="mt-1 text-sm text-neutral-500">
        Every customer order on the platform, across all vendors — the
        customer-facing history shows each customer only their own.
      </p>

      {error && <p className="alert-error mt-4">{error}</p>}
      {orders === null ? (
        <p className="mt-4 text-sm text-neutral-500">Loading…</p>
      ) : orders.length === 0 ? (
        <p className="mt-4 text-sm text-neutral-500">No orders yet.</p>
      ) : (
        <div className="card mt-4 overflow-x-auto p-0">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Customer</th>
                <th className="px-4 py-3 font-bold">Vendors</th>
                <th className="px-4 py-3 font-bold">Total</th>
                <th className="px-4 py-3 font-bold">Order status</th>
                <th className="px-4 py-3 font-bold">Payment</th>
                <th className="hidden px-4 py-3 font-bold md:table-cell">Placed</th>
                <th className="px-4 py-3 font-bold" />
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr
                  key={o.id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 min-w-44 bg-white px-4 py-3 dark:bg-neutral-900">
                    <span className="font-semibold">{o.customer_name}</span>
                    <span className="block text-xs text-neutral-400">
                      {o.customer_email}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {o.vendor_stores.join(", ")}
                    <span className="block text-xs text-neutral-400">
                      {o.sub_order_count} sub-order
                      {o.sub_order_count === 1 ? "" : "s"}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-semibold whitespace-nowrap">
                    {inr(o.total_amount)}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <span className="pill pill-amber">{o.status}</span>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">{o.payment_status}</td>
                  <td className="hidden px-4 py-3 text-neutral-500 md:table-cell">
                    {new Date(o.placed_at).toLocaleString("en-IN")}
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      href={`/admin/orders/${o.id}`}
                      className="font-bold text-cart underline"
                    >
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AdminGate>
  );
}
