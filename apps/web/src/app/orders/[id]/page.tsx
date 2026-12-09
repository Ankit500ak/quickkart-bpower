"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import OrderDetail from "@/components/OrderDetail";
import PaymentPanel from "@/components/PaymentPanel";
import { api, ApiRequestError, type Order } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { useCart } from "@/lib/cart";

const TERMINAL = new Set(["delivered", "cancelled", "partially_cancelled"]);

function cancellable(status: string) {
  return status === "placed" || status === "confirmed";
}

export default function OrderDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, loading } = useRequireRole();
  const { applyCart } = useCart();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = useCallback(() => {
    return api
      .order(params.id)
      .then((o) => {
        setOrder(o);
        return o;
      })
      .catch((e: Error) => {
        setError(e.message);
        return null;
      });
  }, [params.id]);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    load().then((o) => {
      if (cancelled || !o || user.role !== "customer") return;
      // Poll every 15s while the order is still moving; stop for good
      // at a terminal state so a finished order costs no requests.
      if (!TERMINAL.has(o.status)) {
        timer.current = setInterval(() => {
          api
            .order(params.id)
            .then((next) => {
              setOrder(next);
              if (TERMINAL.has(next.status) && timer.current) {
                clearInterval(timer.current);
                timer.current = null;
              }
            })
            .catch(() => {});
        }, 15000);
      }
    });
    return () => {
      cancelled = true;
      if (timer.current) clearInterval(timer.current);
    };
  }, [user, load, params.id]);

  async function cancelOrder() {
    if (!order) return;
    if (
      !window.confirm("Cancel this whole order? Paid amounts are refunded.")
    )
      return;
    setBusy("order");
    setError(null);
    try {
      setOrder(await api.cancelOrder(order.id));
      setNotice("Order cancelled. Refund details are shown below.");
    } catch (e) {
      setError(
        e instanceof ApiRequestError
          ? e.message
          : e instanceof Error
            ? e.message
            : "Could not cancel"
      );
    } finally {
      setBusy(null);
    }
  }

  async function cancelSub(subId: string, store: string) {
    if (!order) return;
    if (
      !window.confirm(
        `Cancel just the ${store} part of this order? That part is refunded; the rest still delivers.`
      )
    )
      return;
    setBusy(subId);
    setError(null);
    try {
      setOrder(await api.cancelSubOrder(order.id, subId));
      setNotice(`${store} part cancelled and refunded.`);
    } catch (e) {
      setError(
        e instanceof ApiRequestError
          ? e.message
          : e instanceof Error
            ? e.message
            : "Could not cancel"
      );
    } finally {
      setBusy(null);
    }
  }

  async function reorder() {
    if (!order) return;
    setBusy("reorder");
    setError(null);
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
      setBusy(null);
    }
  }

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
        <Link
          href="/orders"
          className="mt-4 inline-block font-medium font-bold text-cart"
        >
          ← Back to orders
        </Link>
      </main>
    );
  }
  if (!order) {
    return <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">Loading…</main>;
  }

  const isCustomer = user.role === "customer";
  const anyCancellable = order.sub_orders.some((s) => cancellable(s.status));

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link href="/orders" className="text-sm font-medium font-bold text-cart">
        ← Back to orders
      </Link>
      <h1 className="mt-3 text-3xl font-bold tracking-tight">Order detail</h1>
      {notice && <p className="alert-success mt-4">{notice}</p>}
      <div className="card mt-5 p-5">
        <OrderDetail order={order} />
      </div>
      {error && <p className="alert-error mt-4">{error}</p>}
      {/* Renders the pay/retry/status panel for card, UPI and the
          demo-only test method; renders nothing for COD or when no
          payment exists. Shows the payment summary once paid. */}
      <PaymentPanel order={order} onUpdated={setOrder} />

      {isCustomer && (
        <>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              onClick={reorder}
              disabled={busy !== null}
              className="rounded-lg bg-cart px-4 py-2 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60"
            >
              {busy === "reorder" ? "Adding…" : "Order again"}
            </button>
            {anyCancellable && (
              <button
                onClick={cancelOrder}
                disabled={busy !== null}
                className="rounded-lg border border-red-300 px-4 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 disabled:opacity-60 dark:border-red-900 dark:hover:bg-red-950/40"
              >
                {busy === "order" ? "Cancelling…" : "Cancel whole order"}
              </button>
            )}
          </div>

          {order.sub_orders.length > 1 &&
            order.sub_orders.some((s) => cancellable(s.status)) && (
              <div className="card mt-4 p-5">
                <h2 className="font-semibold">Cancel one vendor’s part</h2>
                <p className="mt-1 text-sm text-neutral-500">
                  A part can be cancelled until it ships. Only that part is
                  refunded; the delivery fee is refunded when the whole
                  order is cancelled.
                </p>
                <ul className="mt-3 space-y-2">
                  {order.sub_orders
                    .filter((s) => cancellable(s.status))
                    .map((s) => (
                      <li
                        key={s.id}
                        className="flex items-center justify-between gap-3 text-sm"
                      >
                        <span>
                          {s.vendor_store} · {s.status}
                        </span>
                        <button
                          onClick={() => cancelSub(s.id, s.vendor_store)}
                          disabled={busy !== null}
                          className="rounded-md border border-red-300 px-3 py-1.5 font-semibold text-red-600 transition hover:bg-red-50 disabled:opacity-60 dark:border-red-900 dark:hover:bg-red-950/40"
                        >
                          {busy === s.id ? "Cancelling…" : "Cancel this part"}
                        </button>
                      </li>
                    ))}
                </ul>
              </div>
            )}

          {!TERMINAL.has(order.status) && (
            <p className="mt-3 text-xs text-neutral-400">
              This page refreshes automatically every 15 seconds while the
              order is on its way.
            </p>
          )}
        </>
      )}
    </main>
  );
}
