"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import OrderDetail from "@/components/OrderDetail";
import { api, type AdminOrderDetail } from "@/lib/api";

export default function AdminOrderDetailPage() {
  const params = useParams<{ id: string }>();
  const [order, setOrder] = useState<AdminOrderDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .adminOrder(params.id)
      .then(setOrder)
      .catch((e: Error) => setError(e.message));
  }, [params.id]);

  async function cancel() {
    if (!order) return;
    if (
      !window.confirm(
        "Cancel this order as admin? Stock, commission and payment are reversed/refunded and the action is audit-logged."
      )
    )
      return;
    setBusy(true);
    setError(null);
    try {
      await api.adminCancelOrder(order.id, "Cancelled by admin");
      const fresh = await api.adminOrder(params.id);
      setOrder(fresh);
      setNotice("Order cancelled; reversals applied.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not cancel");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AdminGate>
      <p className="text-sm">
        <Link href="/admin/orders" className="font-bold text-cart underline">
          ← All orders
        </Link>
      </p>
      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}
      {!order && !error && (
        <p className="mt-4 text-sm text-neutral-500">Loading…</p>
      )}
      {order && (
        <div className="card mt-4 p-5">
          <p className="text-sm text-neutral-500">
            Customer:{" "}
            <span className="font-semibold text-neutral-700 dark:text-neutral-200">
              {order.customer_name}
            </span>{" "}
            ({order.customer_email}) · order{" "}
            <code className="text-xs">{order.id}</code>
          </p>
          <div className="mt-3">
            <OrderDetail order={order} />
          </div>
          {order.sub_orders.some((s) =>
            ["placed", "confirmed"].includes(s.status)
          ) && (
            <button
              onClick={cancel}
              disabled={busy}
              className="mt-4 rounded-lg border border-red-300 px-4 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 disabled:opacity-60 dark:border-red-900 dark:hover:bg-red-950/40"
            >
              {busy ? "Cancelling…" : "Cancel order (admin)"}
            </button>
          )}
        </div>
      )}
    </AdminGate>
  );
}
