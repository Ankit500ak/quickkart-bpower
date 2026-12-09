"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import { api, type AdminOverview } from "@/lib/api";
import { inr, timeAgo } from "@/lib/format";

function StatCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: boolean;
}) {
  return (
    <div
      className={`card p-5 ${accent ? "ring-2 ring-amber-400 dark:ring-amber-600" : ""}`}
    >
      <p className="text-xs font-bold tracking-wide text-neutral-400 uppercase">
        {label}
      </p>
      <p className="mt-1.5 text-3xl font-extrabold tracking-tight">{value}</p>
      {sub && <p className="mt-1 text-sm text-neutral-500">{sub}</p>}
    </div>
  );
}

export default function AdminOverviewPage() {
  const [data, setData] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .adminOverview()
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <AdminGate>
      {error && <p className="alert-error">{error}</p>}
      {!data && !error && <p className="text-neutral-500">Loading…</p>}
      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <StatCard label="Users" value={String(data.users)} />
            <StatCard
              label="Vendors"
              value={String(data.vendors_total)}
              sub={`${data.vendors_approved} approved`}
            />
            <StatCard
              label="Vendor approvals pending"
              value={String(data.vendors_pending)}
              sub={
                data.vendors_pending > 0
                  ? "Waiting in the approvals queue"
                  : "Queue is clear"
              }
              accent={data.vendors_pending > 0}
            />
            <StatCard label="Products" value={String(data.products)} />
            <StatCard
              label="Orders"
              value={String(data.orders)}
              sub={`Revenue ${inr(data.order_revenue)}`}
            />
            <StatCard
              label="Unsettled vendor payout"
              value={inr(data.unsettled_payout)}
              sub="Owed to vendors, not yet settled"
            />
            <StatCard
              label="Low-stock products"
              value={String(data.low_stock_products)}
              sub={
                data.low_stock_products > 0
                  ? "At or below their vendor's alert threshold"
                  : "Nothing running low"
              }
              accent={data.low_stock_products > 0}
            />
          </div>

          {data.vendors_pending > 0 && (
            <p className="mt-5 text-sm">
              <Link
                href="/admin/vendors"
                className="font-bold text-cart underline"
              >
                Review the pending vendor queue →
              </Link>
            </p>
          )}

          <h2 className="mt-10 text-xl font-extrabold tracking-tight">
            Recent price-fetch jobs
          </h2>
          <p className="mt-1 text-sm text-neutral-500">
            Every collector run is audited here — including blocked ones,
            which keep the last good snapshot serving.
          </p>
          {data.recent_fetch_jobs.length === 0 ? (
            <p className="mt-4 text-sm text-neutral-500">
              No fetch jobs recorded yet.
            </p>
          ) : (
            <div className="card mt-4 overflow-x-auto p-0">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                    <th className="px-4 py-3 font-bold">Platform</th>
                    <th className="px-4 py-3 font-bold">Status</th>
                    <th className="px-4 py-3 font-bold">Found</th>
                    <th className="px-4 py-3 font-bold">Matched</th>
                    <th className="px-4 py-3 font-bold">Finished</th>
                    <th className="px-4 py-3 font-bold">Note</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_fetch_jobs.map((j) => (
                    <tr
                      key={j.id}
                      className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                    >
                      <td className="px-4 py-3 font-semibold">{j.platform}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`pill ${
                            j.status === "done"
                              ? "pill-green"
                              : j.status === "failed"
                                ? "pill-red"
                                : "bg-neutral-100 text-neutral-600 dark:bg-neutral-800 dark:text-neutral-300"
                          }`}
                        >
                          {j.status}
                        </span>
                      </td>
                      <td className="px-4 py-3">{j.items_found}</td>
                      <td className="px-4 py-3">{j.items_matched}</td>
                      <td className="px-4 py-3 text-neutral-500">
                        {j.finished_at ? timeAgo(j.finished_at) : "—"}
                      </td>
                      <td className="max-w-72 truncate px-4 py-3 text-neutral-500">
                        {j.error ?? ""}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </AdminGate>
  );
}
