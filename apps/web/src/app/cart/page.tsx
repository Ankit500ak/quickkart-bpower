"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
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

  if (loading) return <main className="mx-auto max-w-4xl px-6 py-10">Loading…</main>;
  if (!user || user.role !== "customer") {
    return (
      <main className="mx-auto max-w-4xl px-6 py-10">
        <h1 className="text-3xl font-bold">Your cart</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="text-emerald-700 underline">
            log in as a customer
          </Link>{" "}
          to use the cart (demo: <code>customer@demo.in</code> /{" "}
          <code>demo1234</code>).
        </p>
      </main>
    );
  }
  if (cart === null) {
    return <main className="mx-auto max-w-4xl px-6 py-10">Loading cart…</main>;
  }

  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-3xl font-bold">Your cart</h1>
      {error && (
        <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
      )}
      {cart.items.length === 0 ? (
        <p className="mt-6 text-neutral-500">
          Your cart is empty.{" "}
          <Link href="/marketplace" className="text-emerald-700 underline">
            Browse the marketplace
          </Link>
        </p>
      ) : (
        <>
          <ul className="mt-6 divide-y divide-neutral-100 rounded-xl border border-neutral-200 dark:divide-neutral-800 dark:border-neutral-800">
            {cart.items.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4"
              >
                <div className="min-w-48 flex-1">
                  <p className="font-medium">
                    {item.name}{" "}
                    <span className="text-sm text-neutral-400">
                      {item.quantity_label}
                    </span>
                  </p>
                  <p className="text-sm text-neutral-500">
                    {item.vendor_store} · {inr(item.unit_price)} each
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, item.qty - 1)}
                    className="h-8 w-8 rounded-md border border-neutral-300 font-bold disabled:opacity-50 dark:border-neutral-700"
                    aria-label="Decrease quantity"
                  >
                    −
                  </button>
                  <span className="w-8 text-center font-medium">{item.qty}</span>
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, item.qty + 1)}
                    className="h-8 w-8 rounded-md border border-neutral-300 font-bold disabled:opacity-50 dark:border-neutral-700"
                    aria-label="Increase quantity"
                  >
                    +
                  </button>
                </div>
                <span className="w-24 text-right font-semibold">
                  {inr(item.line_total)}
                </span>
                <button
                  disabled={busyId === item.id}
                  onClick={() => changeQty(item.id, 0)}
                  className="text-sm text-red-600 hover:underline disabled:opacity-50"
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
            <p className="text-lg">
              Total{" "}
              <span className="font-bold">{inr(cart.total)}</span>
              <span className="ml-2 text-sm text-neutral-500">
                (prices read live from the catalog at checkout)
              </span>
            </p>
            <Link
              href="/checkout"
              className="rounded-lg bg-emerald-600 px-5 py-2.5 font-medium text-white hover:bg-emerald-700"
            >
              Proceed to checkout
            </Link>
          </div>
        </>
      )}
    </main>
  );
}
