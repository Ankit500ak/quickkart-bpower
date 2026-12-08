"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { api, type Cart, type Order } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { inr } from "@/lib/format";

const inputCls =
  "w-full rounded-lg border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900";

type Method = "mock_card" | "mock_upi" | "cod";

export default function CheckoutPage() {
  const { user, loading } = useAuth();
  const [cart, setCart] = useState<Cart | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [method, setMethod] = useState<Method>("mock_card");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [address, setAddress] = useState({
    name: "",
    phone: "",
    line1: "",
    city: "",
    pincode: "",
  });

  useEffect(() => {
    if (user?.role === "customer") {
      api.getCart().then(setCart).catch(() => setCart({ items: [], total: 0 }));
    }
  }, [user]);

  async function placeOrder(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const placed = await api.checkout({ address, payment_method: method });
      setOrder(placed);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Checkout failed");
    } finally {
      setBusy(false);
    }
  }

  async function pay() {
    if (!order) return;
    setBusy(true);
    setError(null);
    try {
      setOrder(await api.payOrder(order.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Payment failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <main className="mx-auto max-w-2xl px-6 py-10">Loading…</main>;
  if (!user || user.role !== "customer") {
    return (
      <main className="mx-auto max-w-2xl px-6 py-10">
        <h1 className="text-3xl font-bold">Checkout</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="text-emerald-700 underline">
            log in as a customer
          </Link>{" "}
          to check out.
        </p>
      </main>
    );
  }

  /* ------------------------- success / pay step ------------------------- */
  if (order) {
    const payment = order.payments[0];
    const needsPay = payment && payment.status === "initiated";
    return (
      <main className="mx-auto max-w-2xl px-6 py-10">
        <h1 className="text-3xl font-bold">
          {order.payment_status === "paid" || !needsPay
            ? "Order placed 🎉"
            : "Order placed — payment pending"}
        </h1>
        <p className="mt-2 text-neutral-600 dark:text-neutral-400">
          Order total <strong>{inr(order.total_amount)}</strong>, split
          across {order.sub_orders.length} vendor(s):
        </p>
        <ul className="mt-4 space-y-3">
          {order.sub_orders.map((s) => (
            <li
              key={s.id}
              className="rounded-xl border border-neutral-200 p-4 dark:border-neutral-800"
            >
              <p className="font-medium">
                {s.vendor_store} — subtotal {inr(s.subtotal)}
              </p>
              <ul className="mt-1 text-sm text-neutral-500">
                {s.items.map((i) => (
                  <li key={i.product_id}>
                    {i.name} × {i.qty} — {inr(i.line_total)}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>

        {error && (
          <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
            {error}
          </p>
        )}

        {needsPay ? (
          <div className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/30">
            <p className="font-medium">Simulated payment</p>
            <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
              No real payment gateway is integrated and no money moves.
              This button flips the mock payment record to “success” so the
              order flow can be demonstrated end to end.
            </p>
            <button
              onClick={pay}
              disabled={busy}
              className="mt-3 rounded-lg bg-emerald-600 px-5 py-2.5 font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {busy ? "Processing…" : `Pay ${inr(order.total_amount)} (simulated)`}
            </button>
          </div>
        ) : (
          <p className="mt-6 font-medium text-emerald-700">
            {order.payment_status === "paid"
              ? "Payment recorded (simulated). "
              : "Cash on delivery selected. "}
            <Link href={`/orders/${order.id}`} className="underline">
              View order details
            </Link>
          </p>
        )}
      </main>
    );
  }

  /* ------------------------------ form step ----------------------------- */
  return (
    <main className="mx-auto max-w-2xl px-6 py-10">
      <h1 className="text-3xl font-bold">Checkout</h1>
      {cart && cart.items.length === 0 && (
        <p className="mt-4 text-neutral-500">
          Your cart is empty.{" "}
          <Link href="/marketplace" className="text-emerald-700 underline">
            Add something first
          </Link>
        </p>
      )}
      {cart && cart.items.length > 0 && (
        <p className="mt-2 text-neutral-600 dark:text-neutral-400">
          {cart.items.reduce((n, i) => n + i.qty, 0)} item(s) · total{" "}
          <strong>{inr(cart.total)}</strong> (final prices are read at
          checkout)
        </p>
      )}

      <form onSubmit={placeOrder} className="mt-6 space-y-4">
        {(
          [
            ["name", "Full name"],
            ["phone", "Phone"],
            ["line1", "Address line"],
            ["city", "City"],
            ["pincode", "PIN code"],
          ] as const
        ).map(([key, label]) => (
          <div key={key}>
            <label className="text-sm font-medium" htmlFor={key}>
              {label}
            </label>
            <input
              id={key}
              required
              value={address[key]}
              onChange={(e) =>
                setAddress((a) => ({ ...a, [key]: e.target.value }))
              }
              className={inputCls}
            />
          </div>
        ))}

        <fieldset>
          <legend className="text-sm font-medium">Payment method</legend>
          <div className="mt-2 space-y-2 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="method"
                checked={method === "mock_card"}
                onChange={() => setMethod("mock_card")}
              />
              Card — <span className="text-neutral-500">simulated, no real gateway</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="method"
                checked={method === "mock_upi"}
                onChange={() => setMethod("mock_upi")}
              />
              UPI — <span className="text-neutral-500">simulated, no real gateway</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="method"
                checked={method === "cod"}
                onChange={() => setMethod("cod")}
              />
              Cash on delivery
            </label>
          </div>
        </fieldset>

        {error && (
          <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={busy || !cart || cart.items.length === 0}
          className="w-full rounded-lg bg-emerald-600 px-5 py-2.5 font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          {busy ? "Placing order…" : "Place order"}
        </button>
      </form>
    </main>
  );
}
