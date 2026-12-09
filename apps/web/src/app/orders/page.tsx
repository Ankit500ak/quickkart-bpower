"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import OrderDetail from "@/components/OrderDetail";
import { api, type Order } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { useCart } from "@/lib/cart";

export default function OrdersPage() {
  const { user, loading } = useRequireRole();
  const { applyCart } = useCart();
  const router = useRouter();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function reorder(order: Order) {
    setBusyId(order.id);
    setError(null);
    setNotice(null);
    try {
      const result = await api.reorder(order.id);
      applyCart(result.cart);
      const skipped = result.skipped
        .map((s) => `${s.name} (${s.reason})`)
        .join(", ");
      setNotice(
        `Added ${result.added.length} item(s) to your cart at today's prices.` +
          (skipped ? ` Skipped: ${skipped}.` : "")
      );
      router.push("/cart");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reorder");
    } finally {
      setBusyId(null);
    }
  }

  useEffect(() => {
    if (user?.role === "customer") {
      api
        .orders()
        .then(setOrders)
        .catch((e: Error) => setError(e.message));
    }
  }, [user]);

  if (loading) return <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "customer") {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Your orders</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
            log in as a customer
          </Link>{" "}
          to see your order history.
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Your orders</h1>
      {error && (
        <p className="alert-error mt-4">{error}</p>
      )}
      {notice && <p className="alert-success mt-4">{notice}</p>}
      {orders === null ? (
        <p className="mt-6 text-neutral-500">Loading orders…</p>
      ) : orders.length === 0 ? (
        <p className="mt-6 text-neutral-500">
          No orders yet.{" "}
          <Link href="/marketplace" className="font-bold text-cart underline">
            Shop the marketplace
          </Link>
        </p>
      ) : (
        <ul className="mt-6 space-y-5">
          {orders.map((o) => (
            <li key={o.id} className="card p-5">
              <OrderDetail order={o} />
              <div className="mt-3 flex flex-wrap items-center gap-4">
                <Link
                  href={`/orders/${o.id}`}
                  className="inline-block text-sm font-medium font-bold text-cart underline"
                >
                  Open order
                </Link>
                <button
                  onClick={() => reorder(o)}
                  disabled={busyId === o.id}
                  className="text-sm font-bold text-cart underline disabled:opacity-60"
                >
                  {busyId === o.id ? "Adding…" : "Order again"}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
