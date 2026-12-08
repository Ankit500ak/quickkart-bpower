"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import OrderDetail from "@/components/OrderDetail";
import { api, type Order } from "@/lib/api";
import { inr } from "@/lib/format";

export default function OrderDetailPage() {
  const params = useParams<{ id: string }>();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .order(params.id)
      .then(setOrder)
      .catch((e: Error) => setError(e.message));
  }, [params.id]);

  useEffect(load, [load]);

  async function pay() {
    setBusy(true);
    setError(null);
    try {
      setOrder(await api.payOrder(params.id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Payment failed");
    } finally {
      setBusy(false);
    }
  }

  if (error && !order) {
    return (
      <main className="mx-auto max-w-3xl px-6 py-10">
        <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
        <Link href="/orders" className="mt-4 inline-block text-emerald-700">
          ← Back to orders
        </Link>
      </main>
    );
  }
  if (!order) {
    return <main className="mx-auto max-w-3xl px-6 py-10">Loading…</main>;
  }

  const needsPay = order.payments.some((p) => p.status === "initiated");

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <Link href="/orders" className="text-sm text-emerald-700">
        ← Back to orders
      </Link>
      <h1 className="mt-3 text-3xl font-bold">Order detail</h1>
      <div className="mt-5 rounded-xl border border-neutral-200 p-5 dark:border-neutral-800">
        <OrderDetail order={order} />
      </div>
      {error && (
        <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
      )}
      {needsPay && (
        <div className="mt-5 rounded-xl border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/30">
          <p className="font-medium">Payment pending — simulated gateway</p>
          <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
            No real money moves; this confirms the mock payment record.
          </p>
          <button
            onClick={pay}
            disabled={busy}
            className="mt-3 rounded-lg bg-emerald-600 px-5 py-2.5 font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {busy ? "Processing…" : `Pay ${inr(order.total_amount)} (simulated)`}
          </button>
        </div>
      )}
    </main>
  );
}
