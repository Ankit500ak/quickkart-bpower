"use client";

import { useCallback, useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import { api, type Commission, type Settlements } from "@/lib/api";
import { inr } from "@/lib/format";

export default function AdminSettlementsPage() {
  const [data, setData] = useState<Settlements | null>(null);
  const [commissions, setCommissions] = useState<Commission[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .adminSettlements()
      .then(setData)
      .catch((e: Error) => setError(e.message));
    api
      .adminCommissions()
      .then(setCommissions)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function settle(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await api.adminSettleCommission(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Settle failed");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <AdminGate>
      {error && <p className="alert-error">{error}</p>}

      <h2 className="text-xl font-extrabold tracking-tight">
        Per-vendor settlements
      </h2>
      <p className="mt-1 text-sm text-neutral-500">
        Built from the commissions ledger written at order time — gross =
        commission + payout for every row, and the totals reconcile with
        the orders.
      </p>
      {data === null && !error && (
        <p className="mt-4 text-neutral-500">Loading…</p>
      )}
      {data && (
        <div className="card mt-4 overflow-x-auto p-0">
          <table className="w-full min-w-[620px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Vendor</th>
                <th className="px-4 py-3 font-bold">Sub-orders</th>
                <th className="px-4 py-3 font-bold">Gross</th>
                <th className="px-4 py-3 font-bold">Commission</th>
                <th className="px-4 py-3 font-bold">Payout</th>
                <th className="px-4 py-3 font-bold">Settled</th>
                <th className="px-4 py-3 font-bold">Pending</th>
              </tr>
            </thead>
            <tbody>
              {data.vendors.map((v) => (
                <tr
                  key={v.vendor_id}
                  className="border-b border-neutral-100 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 min-w-40 bg-white px-4 py-3 font-semibold whitespace-nowrap dark:bg-neutral-900">{v.store_name}</td>
                  <td className="px-4 py-3">{v.sub_orders}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{inr(v.gross)}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{inr(v.commission)}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{inr(v.payout)}</td>
                  <td className="px-4 py-3 text-neutral-500 whitespace-nowrap">
                    {inr(v.settled_payout)}
                  </td>
                  <td className="px-4 py-3 font-semibold whitespace-nowrap">
                    {inr(v.pending_payout)}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="bg-neutral-50 font-bold dark:bg-neutral-800/50">
                <td className="sticky left-0 z-10 bg-neutral-50 px-4 py-3 dark:bg-neutral-800">Totals</td>
                <td className="px-4 py-3">—</td>
                <td className="px-4 py-3 whitespace-nowrap">{inr(data.totals.gross)}</td>
                <td className="px-4 py-3 whitespace-nowrap">{inr(data.totals.commission)}</td>
                <td className="px-4 py-3 whitespace-nowrap">{inr(data.totals.payout)}</td>
                <td className="px-4 py-3 whitespace-nowrap">{inr(data.totals.settled_payout)}</td>
                <td className="px-4 py-3 whitespace-nowrap">{inr(data.totals.pending_payout)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      )}

      <h2 className="mt-10 text-xl font-extrabold tracking-tight">
        Commission ledger
      </h2>
      {commissions === null && !error && (
        <p className="mt-4 text-neutral-500">Loading…</p>
      )}
      {commissions !== null && commissions.length === 0 && (
        <p className="mt-4 text-sm text-neutral-500">
          No commissions recorded yet — place an order to create one.
        </p>
      )}
      {commissions !== null && commissions.length > 0 && (
        <div className="card mt-4 overflow-x-auto p-0">
          <table className="w-full min-w-[580px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Vendor</th>
                <th className="px-4 py-3 font-bold">Gross</th>
                <th className="px-4 py-3 font-bold">Rate</th>
                <th className="px-4 py-3 font-bold">Commission</th>
                <th className="px-4 py-3 font-bold">Payout</th>
                <th className="px-4 py-3 font-bold">Status</th>
                <th className="px-4 py-3 font-bold">Action</th>
              </tr>
            </thead>
            <tbody>
              {commissions.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 min-w-40 bg-white px-4 py-3 font-semibold whitespace-nowrap dark:bg-neutral-900">{c.store_name}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{inr(c.gross_amount)}</td>
                  <td className="px-4 py-3">
                    {Number(c.rate_applied).toFixed(0)}%
                  </td>
                  <td className="px-4 py-3">{inr(c.commission_amount)}</td>
                  <td className="px-4 py-3">{inr(c.payout_amount)}</td>
                  <td className="px-4 py-3">
                    {c.settled ? (
                      <span className="pill pill-green">settled</span>
                    ) : (
                      <span className="pill bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                        pending
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {!c.settled && (
                      <button
                        disabled={busyId === c.id}
                        onClick={() => settle(c.id)}
                        className="btn-primary min-h-10 px-3 py-1.5 text-sm whitespace-nowrap sm:min-h-0"
                      >
                        Mark settled
                      </button>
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
