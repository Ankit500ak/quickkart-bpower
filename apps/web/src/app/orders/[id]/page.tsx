"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import OrderDetail from "@/components/OrderDetail";
import { api, type Order } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { inr } from "@/lib/format";

export default function OrderDetailPage() {
  const params = useParams<{ id: string }>();
  const { user, loading } = useRequireRole();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .order(params.id)
      .then(setOrder)
      .catch((e: Error) => setError(e.message));
  }, [params.id]);

  useEffect(() => {
    if (user) load();
  }, [user, load]);

  if (loading) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">Loading…</main>
    );
  }
  if (!user) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }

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
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <p className="alert-error">{error}</p>
        <Link href="/orders" className="mt-4 inline-block font-medium font-bold text-cart">
          ← Back to orders
        </Link>
      </main>
    );
  }
  if (!order) {
    return <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">Loading…</main>;
  }

  const needsPay = order.payments.some((p) => p.status === "initiated");

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link href="/orders" className="text-sm font-medium font-bold text-cart">
        ← Back to orders
      </Link>
      <h1 className="mt-3 text-3xl font-bold tracking-tight">Order detail</h1>
      <div className="card mt-5 p-5">
        <OrderDetail order={order} />
      </div>
      {error && (
        <p className="alert-error mt-4">{error}</p>
      )}
      {needsPay && (
        <div className="mt-5 rounded-2xl border border-amber-300 bg-amber-50 p-5 dark:border-amber-800 dark:bg-amber-950/30">
          <p className="flex flex-wrap items-center gap-2 font-semibold">
            Payment pending — simulated gateway
            <span className="pill bg-amber-500 text-white">SIMULATED</span>
          </p>
          <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
            No real money moves; this confirms the mock payment record.
          </p>
          <button
            onClick={pay}
            disabled={busy}
            className="btn-primary mt-3"
          >
            {busy ? "Processing…" : `Pay ${inr(order.total_amount)} (simulated)`}
          </button>
        </div>
      )}
    </main>
  );
}
