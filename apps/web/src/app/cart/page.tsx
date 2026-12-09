"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import ProductTile from "@/components/ProductTile";
import { PackageIcon, StoreIcon } from "@/components/icons";
import { api, type Cart } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { useCart } from "@/lib/cart";
import { inr } from "@/lib/format";

export default function CartPage() {
  const { user, loading } = useRequireRole();
  const { applyCart } = useCart();
  const [cart, setCart] = useState<Cart | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .getCart()
      .then((c) => {
        setCart(c);
        applyCart(c);
      })
      .catch((e: Error) => setError(e.message));
  }, [applyCart]);

  useEffect(() => {
    if (user?.role === "customer") load();
  }, [user, load]);

  async function changeQty(itemId: string, qty: number) {
    setBusyId(itemId);
    setError(null);
    try {
      const next =
        qty <= 0
          ? await api.removeCartItem(itemId)
          : await api.updateCartItem(itemId, qty);
      setCart(next);
      applyCart(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not update cart");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "customer") {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <h1 className="text-2xl font-extrabold tracking-tight">Your cart</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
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
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-extrabold tracking-tight">Your cart</h1>
      {error && <p className="alert-error mt-4">{error}</p>}
      {cart.items.length === 0 ? (
        <div className="card mt-6 rounded-3xl p-10 text-center">
          <PackageIcon className="mx-auto h-10 w-10 text-neutral-300" />
          <p className="mt-3 font-semibold text-neutral-700 dark:text-neutral-200">
            Your cart is empty
          </p>
          <p className="mt-1 text-sm text-neutral-500">
            Add something tasty from the marketplace.
          </p>
          <Link href="/marketplace" className="btn-cart mt-5">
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
                  imageUrl={item.image_url}
                  size="sm"
                />
                <div className="min-w-44 flex-1">
                  <p className="font-medium">
                    {item.name}{" "}
                    <span className="text-sm font-normal text-neutral-400">
                      {item.quantity_label}
                    </span>
                  </p>
                  {item.vendor_store && (
                    <p className="mt-0.5 flex items-center gap-1 text-sm text-neutral-500">
                      <StoreIcon className="h-3.5 w-3.5 text-neutral-400" />
                      Sold by{" "}
                      <span className="font-medium text-neutral-600 dark:text-neutral-300">
                        {item.vendor_store}
                      </span>
                    </p>
                  )}
                  <p className="text-sm text-neutral-500">
                    {inr(item.unit_price)} each
                  </p>
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, 0)}
                    className="mt-1 text-sm font-medium text-red-600 hover:underline disabled:opacity-50"
                  >
                    Remove
                  </button>
                </div>
                <div className="stepper">
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, item.qty - 1)}
                    aria-label="Decrease quantity"
                  >
                    −
                  </button>
                  <span className="min-w-6 text-center text-sm font-extrabold">
                    {item.qty}
                  </span>
                  <button
                    disabled={busyId === item.id}
                    onClick={() => changeQty(item.id, item.qty + 1)}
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
          <aside className="card p-5 lg:sticky lg:top-36">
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
              <div className="flex justify-between">
                <dt className="text-neutral-500">Items total</dt>
                <dd className="font-medium">{inr(cart.total)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-neutral-500">Delivery fee</dt>
                <dd className="font-medium">
                  {Number(cart.delivery_fee) > 0 ? (
                    inr(cart.delivery_fee)
                  ) : (
                    <span className="font-semibold text-cart-deep dark:text-emerald-400">
                      FREE
                    </span>
                  )}
                </dd>
              </div>
              {Number(cart.delivery_fee) > 0 && (
                <p className="text-xs text-neutral-400">
                  Free delivery on orders of ₹149 or more.
                </p>
              )}
              <div className="flex justify-between border-t border-neutral-100 pt-3 text-base dark:border-neutral-800">
                <dt className="font-semibold">To pay</dt>
                <dd className="font-bold">{inr(cart.payable_total)}</dd>
              </div>
            </dl>
            <p className="mt-2 text-xs text-neutral-400">
              Prices are read live from the catalog at checkout; the order
              splits per vendor automatically.
            </p>
            <Link href="/checkout" className="btn-cart mt-4 w-full">
              Proceed to checkout
            </Link>
          </aside>
        </div>
      )}
    </main>
  );
}
