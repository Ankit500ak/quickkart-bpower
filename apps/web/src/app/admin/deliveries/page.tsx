"use client";

import { useCallback, useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import {
  api,
  ApiRequestError,
  type CodSummaryRow,
  type Delivery,
  type DeliveryPartner,
} from "@/lib/api";
import { inr, timeAgo } from "@/lib/format";

export default function AdminDeliveriesPage() {
  const [deliveries, setDeliveries] = useState<Delivery[] | null>(null);
  const [partners, setPartners] = useState<DeliveryPartner[]>([]);
  const [cod, setCod] = useState<CodSummaryRow[]>([]);
  const [choice, setChoice] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([
      api.adminDeliveries(),
      api.adminDeliveryPartners(),
      api.adminCodSummary(),
    ])
      .then(([d, p, c]) => {
        setDeliveries(d);
        setPartners(p);
        setCod(c);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function assign(d: Delivery) {
    const partnerId = choice[d.id];
    if (!partnerId) return;
    setBusyId(d.id);
    setError(null);
    setNotice(null);
    try {
      await api.adminAssignDelivery(d.id, partnerId);
      setNotice("Delivery assigned.");
      load();
    } catch (e) {
      setError(
        e instanceof ApiRequestError
          ? e.message
          : e instanceof Error
            ? e.message
            : "Could not assign"
      );
    } finally {
      setBusyId(null);
    }
  }

  async function remit(d: Delivery) {
    setBusyId(d.id);
    setError(null);
    setNotice(null);
    try {
      await api.adminCodRemit(d.id);
      setNotice("COD cash marked remitted.");
      load();
    } catch (e) {
      setError(
        e instanceof ApiRequestError
          ? e.message
          : e instanceof Error
            ? e.message
            : "Could not remit"
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <AdminGate>
      {error && <p className="alert-error">{error}</p>}
      {notice && <p className="alert-success">{notice}</p>}

      <h2 className="text-xl font-extrabold tracking-tight">
        Delivery partners
      </h2>
      <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {partners.map((p) => (
          <div key={p.id} className="card p-4">
            <p className="font-semibold">{p.name}</p>
            <p className="text-sm text-neutral-500">{p.email}</p>
            <p className="mt-2 text-sm">
              Active deliveries: <strong>{p.active_deliveries}</strong>
            </p>
            <p className="text-sm">
              COD cash held:{" "}
              <strong>{inr(p.cod_pending)}</strong>
            </p>
          </div>
        ))}
        {partners.length === 0 && (
          <p className="text-sm text-neutral-500">No partners yet.</p>
        )}
      </div>

      <h2 className="mt-10 text-xl font-extrabold tracking-tight">
        COD cash held by partners
      </h2>
      {cod.length === 0 ? (
        <p className="mt-3 text-sm text-neutral-500">
          No partner is holding unremitted COD cash.
        </p>
      ) : (
        <div className="card mt-3 overflow-x-auto p-0">
          <table className="w-full min-w-[400px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Partner</th>
                <th className="px-4 py-3 font-bold">Deliveries</th>
                <th className="px-4 py-3 font-bold">Cash held</th>
              </tr>
            </thead>
            <tbody>
              {cod.map((r) => (
                <tr
                  key={r.partner_id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 min-w-40 bg-white px-4 py-3 font-semibold whitespace-nowrap dark:bg-neutral-900">{r.partner_name}</td>
                  <td className="px-4 py-3">{r.deliveries}</td>
                  <td className="px-4 py-3 font-semibold whitespace-nowrap">
                    {inr(r.cod_pending)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h2 className="mt-10 text-xl font-extrabold tracking-tight">
        All deliveries
      </h2>
      {deliveries === null ? (
        <p className="mt-3 text-neutral-500">Loading…</p>
      ) : deliveries.length === 0 ? (
        <p className="mt-3 text-neutral-500">No deliveries yet.</p>
      ) : (
        <div className="mt-3 space-y-3">
          {deliveries.map((d) => (
            <section key={d.id} className="card p-4">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
                <span className="font-semibold">{d.vendor_store}</span>
                <span className="text-neutral-500">
                  → {d.customer_name}
                  {d.customer_city ? ` (${d.customer_city})` : ""}
                </span>
                <span className="pill pill-blue">{d.status}</span>
                <span className="text-neutral-500">
                  partner: {d.partner_name ?? "—"}
                </span>
                <span className="text-neutral-500">
                  ETA{" "}
                  {new Date(d.estimated_delivery_at).toLocaleTimeString(
                    "en-IN",
                    { hour: "numeric", minute: "2-digit" }
                  )}
                </span>
                {Number(d.cod_amount) > 0 && (
                  <span className="text-neutral-500">
                    COD {inr(d.cod_amount)}
                    {d.cod_collected
                      ? d.cod_remitted_at
                        ? " · remitted"
                        : " · collected, held"
                      : " · not collected"}
                  </span>
                )}
                <span className="ml-auto text-xs text-neutral-400">
                  {timeAgo(d.estimated_delivery_at)}
                </span>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                {d.status === "awaiting_assignment" && (
                  <>
                    <select
                      value={choice[d.id] ?? ""}
                      onChange={(e) =>
                        setChoice((c) => ({ ...c, [d.id]: e.target.value }))
                      }
                      className="input w-52 px-2 py-1.5"
                    >
                      <option value="">Assign a partner…</option>
                      {partners.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={() => assign(d)}
                      disabled={busyId === d.id || !choice[d.id]}
                      className="rounded-md bg-cart px-3 py-1.5 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60"
                    >
                      Assign
                    </button>
                  </>
                )}
                {d.cod_collected && !d.cod_remitted_at && (
                  <button
                    onClick={() => remit(d)}
                    disabled={busyId === d.id}
                    className="rounded-md border border-neutral-300 px-3 py-1.5 text-sm font-semibold transition hover:bg-neutral-50 disabled:opacity-60 dark:border-neutral-700 dark:hover:bg-neutral-800"
                  >
                    Mark COD remitted
                  </button>
                )}
              </div>
            </section>
          ))}
        </div>
      )}
    </AdminGate>
  );
}
