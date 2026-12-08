"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import OrderDetail from "@/components/OrderDetail";
import { api, type Order } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function OrdersPage() {
  const { user, loading } = useAuth();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.role === "customer") {
      api
        .orders()
        .then(setOrders)
        .catch((e: Error) => setError(e.message));
    }
  }, [user]);

  if (loading) return <main className="mx-auto max-w-4xl px-6 py-10">Loading…</main>;
  if (!user || user.role !== "customer") {
    return (
      <main className="mx-auto max-w-4xl px-6 py-10">
        <h1 className="text-3xl font-bold">Your orders</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="text-emerald-700 underline">
            log in as a customer
          </Link>{" "}
          to see your order history.
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-3xl font-bold">Your orders</h1>
      {error && (
        <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
      )}
      {orders === null ? (
        <p className="mt-6 text-neutral-500">Loading orders…</p>
      ) : orders.length === 0 ? (
        <p className="mt-6 text-neutral-500">
          No orders yet.{" "}
          <Link href="/marketplace" className="text-emerald-700 underline">
            Shop the marketplace
          </Link>
        </p>
      ) : (
        <ul className="mt-6 space-y-5">
          {orders.map((o) => (
            <li
              key={o.id}
              className="rounded-xl border border-neutral-200 p-5 dark:border-neutral-800"
            >
              <OrderDetail order={o} />
              <Link
                href={`/orders/${o.id}`}
                className="mt-3 inline-block text-sm text-emerald-700 underline"
              >
                Open order
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
