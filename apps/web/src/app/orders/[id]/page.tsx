"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import OrderDetail from "@/components/OrderDetail";
import PaymentPanel from "@/components/PaymentPanel";
import { api, type Order } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";

export default function OrderDetailPage() {
  const params = useParams<{ id: string }>();
  const { user, loading } = useRequireRole();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link href="/orders" className="text-sm font-medium font-bold text-cart">
        ← Back to orders
      </Link>
      <h1 className="mt-3 text-3xl font-bold tracking-tight">Order detail</h1>
      <div className="card mt-5 p-5">
        <OrderDetail order={order} />
      </div>
      {error && <p className="alert-error mt-4">{error}</p>}
      {/* Renders the pay/retry/status panel for card, UPI and the
          demo-only test method; renders nothing for COD or when no
          payment exists. Shows the payment summary once paid. */}
      <PaymentPanel order={order} onUpdated={setOrder} />
    </main>
  );
}
