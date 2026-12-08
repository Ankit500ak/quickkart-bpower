"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import ProductTile from "@/components/ProductTile";
import { api, type Cart } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { inr } from "@/lib/format";

export default function CartPage() {
  const { user, loading } = useAuth();
  const [cart, setCart] = useState<Cart | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .getCart()
      .then(setCart)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user?.role === "customer") load();
  }, [user, load]);

  async function changeQty(itemId: string, qty: number) {
    setBusyId(itemId);
    setError(null);
    try {
      if (qty <= 0) setCart(await api.removeCartItem(itemId));
      else setCart(await api.updateCartItem(itemId, qty));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not update cart");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user || user.role !== "customer") {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Your cart</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-medium text-emerald-700 underline">
            log in as a customer
          </Link>{" "}
          to use the cart (demo: <code>customer@demo.in</code> /{" "}
          <code>demo1234</code>).
        </p>
      </main>
    );
  }
  if (cart === null) {
    return <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">Loading cart…</main>;
  }

  const itemCount = cart.items.reduce((n, i) => n + i.qty, 0);

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Your cart</h1>
      {error && <p className="alert-error mt-4">{error}</p>}
      {cart.items.length === 0 ? (
        <div className="card mt-6 p-8 text-center text-neutral-500">
          Your cart is empty.{" "}
          <Link href="/marketplace" className="font-medium text-emerald-700 underline">
            Browse the marketplace
          </Link>
        </div>
      ) : (
        <div className="mt-6 grid items-start gap-6 lg:grid-cols-3">
          <ul className="card divide-y divide-neutral-100 lg:col-span-2 dark:divide-neutral-800">
            {cart.items.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4"
              >
                <ProductTile
                  name={item.name}
                  quantityLabel={item.quantity_label}
                  size="sm"
                />
                <div className="min-w-44 flex-1">
                  <p className="font-medium">
                    {item.name}{" "}
                    <span className="text-sm font-normal text-neutral-400">
                      {item.quantity_label}
                    </span>
                  </p>
                  <p className="text-sm text-neutral-500">
                    {item.vendor_store} · {inr(item.unit_price)} each
                  </p>
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, 0)}
                    className="mt-1 text-sm font-medium text-red-600 hover:underline disabled:opacity-50"
                  >
                    Remove
                  </button>
                </div>
                <div className="flex items-center gap-1 rounded-lg border border-neutral-200 p-1 dark:border-neutral-700">
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, item.qty - 1)}
                    className="h-7 w-7 rounded-md font-bold transition hover:bg-neutral-100 disabled:opacity-50 dark:hover:bg-neutral-800"
                    aria-label="Decrease quantity"
                  >
                    −
                  </button>
                  <span className="w-8 text-center font-semibold">{item.qty}</span>
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, item.qty + 1)}
                    className="h-7 w-7 rounded-md font-bold transition hover:bg-neutral-100 disabled:opacity-50 dark:hover:bg-neutral-800"
                    aria-label="Increase quantity"
                  >
                    +
                  </button>
                </div>
                <span className="w-24 text-right font-bold">
                  {inr(item.line_total)}
                </span>
              </li>
            ))}
          </ul>
          <aside className="card p-5 lg:sticky lg:top-24">
            <h2 className="text-lg font-semibold">Order summary</h2>
            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between">
                <dt className="text-neutral-500">Items</dt>
                <dd className="font-medium">{itemCount}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-neutral-500">Vendors</dt>
                <dd className="font-medium">
                  {new Set(cart.items.map((i) => i.vendor_store)).size}
                </dd>
              </div>
              <div className="flex justify-between border-t border-neutral-100 pt-3 text-base dark:border-neutral-800">
                <dt className="font-semibold">Total</dt>
                <dd className="font-bold">{inr(cart.total)}</dd>
              </div>
            </dl>
            <p className="mt-2 text-xs text-neutral-400">
              Prices are read live from the catalog at checkout; the order
              splits per vendor automatically.
            </p>
            <Link href="/checkout" className="btn-primary mt-4 w-full">
              Proceed to checkout
            </Link>
          </aside>
        </div>
      )}
    </main>
  );
}
