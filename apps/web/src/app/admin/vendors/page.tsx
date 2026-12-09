"use client";

import { useCallback, useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import { api, type AdminVendor } from "@/lib/api";

const FILTERS = ["pending", "approved", "rejected", "all"] as const;
type Filter = (typeof FILTERS)[number];

const STATUS_PILL: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  approved: "pill-green",
  rejected: "pill-red",
};

export default function AdminVendorsPage() {
  const [filter, setFilter] = useState<Filter>("pending");
  const [vendors, setVendors] = useState<AdminVendor[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .adminVendors(filter === "all" ? undefined : filter)
      .then(setVendors)
      .catch((e: Error) => setError(e.message));
  }, [filter]);

  useEffect(load, [load]);

  async function act(id: string, action: "approve" | "reject") {
    setBusyId(id);
    setError(null);
    try {
      if (action === "approve") await api.adminApproveVendor(id);
      else await api.adminRejectVendor(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <AdminGate>
      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-lg px-3 py-1.5 text-sm font-semibold capitalize ${
              filter === f
                ? "bg-cart text-white shadow-sm"
                : "bg-neutral-100 text-neutral-600 hover:bg-neutral-200 dark:bg-neutral-800 dark:text-neutral-300"
            }`}
          >
            {f}
          </button>
        ))}
        <span className="ml-2 text-sm text-neutral-500">
          Approving a vendor makes its products visible and sellable across
          compare and the marketplace — enforced by the API, not just here.
        </span>
      </div>

      {error && <p className="alert-error mt-4">{error}</p>}
      {vendors === null && !error && (
        <p className="mt-6 text-neutral-500">Loading…</p>
      )}
      {vendors !== null && vendors.length === 0 && (
        <p className="mt-6 text-neutral-500">
          No {filter === "all" ? "" : filter} vendors.
        </p>
      )}
      {vendors !== null && vendors.length > 0 && (
        <div className="card mt-5 overflow-x-auto p-0">
          <table className="w-full min-w-[620px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Store</th>
                <th className="px-4 py-3 font-bold">Owner</th>
                <th className="px-4 py-3 font-bold">Status</th>
                <th className="px-4 py-3 font-bold">Commission</th>
                <th className="hidden px-4 py-3 font-bold md:table-cell">Products</th>
                <th className="px-4 py-3 font-bold">Action</th>
              </tr>
            </thead>
            <tbody>
              {vendors.map((v) => (
                <tr
                  key={v.id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 min-w-44 bg-white px-4 py-3 dark:bg-neutral-900">
                    <p className="font-semibold">{v.store_name}</p>
                    {v.description && (
                      <p className="max-w-60 truncate text-xs text-neutral-400">
                        {v.description}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <p>{v.owner_name}</p>
                    <p className="text-xs text-neutral-400">{v.owner_email}</p>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`pill ${STATUS_PILL[v.status] ?? ""}`}>
                      {v.status}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {Number(v.commission_rate).toFixed(0)}%
                  </td>
                  <td className="hidden px-4 py-3 md:table-cell">{v.product_count}</td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {v.status === "pending" ? (
                      <span className="flex gap-2">
                        <button
                          disabled={busyId === v.id}
                          onClick={() => act(v.id, "approve")}
                          className="btn-primary min-h-10 px-3 py-1.5 text-sm sm:min-h-0"
                        >
                          Approve
                        </button>
                        <button
                          disabled={busyId === v.id}
                          onClick={() => act(v.id, "reject")}
                          className="inline-flex min-h-10 items-center justify-center rounded-lg bg-red-50 px-3 py-1.5 text-sm font-semibold text-red-700 ring-1 ring-red-200 hover:bg-red-100 disabled:opacity-50 sm:min-h-0 dark:bg-red-950/40 dark:text-red-300 dark:ring-red-900"
                        >
                          Reject
                        </button>
                      </span>
                    ) : (
                      <span className="text-xs text-neutral-400">—</span>
                    )}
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
