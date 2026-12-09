"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { CheckIcon } from "@/components/icons";
import PaymentPanel from "@/components/PaymentPanel";
import {
  api,
  type AddressBookEntry,
  type Cart,
  type Order,
} from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { useCart } from "@/lib/cart";
import { inr } from "@/lib/format";

const inputCls = "input w-full";

// The 'test' payment method is gated server-side to the seeded demo
// accounts (@demo.in). The option is only rendered for those accounts
// so other users never see a method they cannot use.
const DEMO_EMAILS = new Set([
  "admin@demo.in",
  "customer@demo.in",
  "vendor@demo.in",
  "vendor2@demo.in",
  "vendor3@demo.in",
]);

// Guest/return-visit draft: the form persists to localStorage as the
// user types, so a half-filled (or previously placed) address comes
// back prefilled. Logged-in users additionally get their account's
// saved details from the server, which take precedence.
const DRAFT_KEY = "qk_checkout_draft";

type Method = "card" | "upi" | "cod" | "test";

export default function CheckoutPage() {
  const { user, loading } = useRequireRole();
  const { refresh: refreshCart } = useCart();
  const [cart, setCart] = useState<Cart | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [method, setMethod] = useState<Method>("card");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [address, setAddress] = useState({
    name: "",
    phone: "",
    line1: "",
    city: "",
    pincode: "",
  });

  const dirtyRef = useRef(false);
  const [prefilled, setPrefilled] = useState(false);
  const [savedAddresses, setSavedAddresses] = useState<AddressBookEntry[]>([]);
  // Which saved address to deliver to; "new" = the inline form below.
  const [selectedAddressId, setSelectedAddressId] = useState<string>("new");

  useEffect(() => {
    if (user?.role === "customer") {
      api
        .getCart()
        .then(setCart)
        .catch(() => setCart({ items: [], total: 0, delivery_fee: 0, payable_total: 0 }));
      api
        .addresses()
        .then((rows) => {
          setSavedAddresses(rows);
          const def = rows.find((r) => r.is_default) ?? rows[0];
          if (def) setSelectedAddressId(def.id);
        })
        .catch(() => {});
      // Prefill: the account's saved details (from the last completed
      // checkout) win; the local draft is the fallback.
      api
        .checkoutDetails()
        .then((saved) => {
          if (saved) {
            setAddress(saved);
            setPrefilled(true);
            return;
          }
          throw new Error("no saved details");
        })
        .catch(() => {
          try {
            const draft = window.localStorage.getItem(DRAFT_KEY);
            if (draft) {
              setAddress((a) => ({ ...a, ...JSON.parse(draft) }));
              setPrefilled(true);
            }
          } catch {
            /* a corrupt draft is ignored — the form starts blank */
          }
        });
    }
  }, [user]);

  // Persist the draft as the user types (never for a pristine form, so
  // an untouched visit can't wipe a saved draft with empty fields).
  useEffect(() => {
    if (!dirtyRef.current) return;
    try {
      window.localStorage.setItem(DRAFT_KEY, JSON.stringify(address));
    } catch {
      /* storage unavailable — prefill simply won't happen next time */
    }
  }, [address]);

  async function placeOrder(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const placed =
        selectedAddressId !== "new"
          ? await api.checkout({
              address_id: selectedAddressId,
              payment_method: method,
            })
          : await api.checkout({ address, payment_method: method });
      setOrder(placed);
      // The server saved these details to the account; mirror them in
      // the local draft too so the form stays prefilled everywhere.
      try {
        window.localStorage.setItem(DRAFT_KEY, JSON.stringify(address));
      } catch {
        /* ignore — the server copy is authoritative for this account */
      }
      // The server cleared the cart — mirror that in the header button.
      void refreshCart();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Checkout failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "customer") {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Checkout</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-medium font-bold text-cart underline">
            log in as a customer
          </Link>{" "}
          to check out.
        </p>
      </main>
    );
  }

  /* ------------------------- success / pay step ------------------------- */
  if (order) {
    const payment = order.payments[order.payments.length - 1];
    const needsPay =
      payment && payment.method !== "cod" && payment.status !== "success";
    return (
      <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
        <div className="flex items-center gap-4">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-cart text-white shadow-md">
            <CheckIcon className="h-6 w-6" />
          </span>
          <div>
            <h1 className="text-3xl font-bold tracking-tight">
              {order.payment_status === "paid" || !needsPay
                ? "Order placed"
                : "Order placed — payment pending"}
            </h1>
            <p className="mt-1 text-neutral-600 dark:text-neutral-400">
              Order total <strong>{inr(order.total_amount)}</strong> (items{" "}
              {inr(
                order.sub_orders.reduce((n, s) => n + Number(s.subtotal), 0)
              )}{" "}
              + delivery{" "}
              {Number(order.delivery_fee) > 0
                ? inr(order.delivery_fee)
                : "FREE"}
              ), split across {order.sub_orders.length} vendor(s):
              {order.estimated_delivery_at && (
                <>
                  {" "}
                  arriving by about{" "}
                  <strong>
                    {new Date(order.estimated_delivery_at).toLocaleTimeString(
                      "en-IN",
                      { hour: "numeric", minute: "2-digit" }
                    )}
                  </strong>
                  .
                </>
              )}
            </p>
          </div>
        </div>
        <ul className="mt-6 space-y-3">
          {order.sub_orders.map((s) => (
            <li key={s.id} className="card p-4">
              <p className="flex flex-wrap items-baseline justify-between gap-2 font-medium">
                <span>{s.vendor_store}</span>
                <span className="font-bold">{inr(s.subtotal)}</span>
              </p>
              <ul className="mt-2 space-y-1 border-t border-neutral-100 pt-2 text-sm text-neutral-500 dark:border-neutral-800">
                {s.items.map((i) => (
                  <li key={i.product_id} className="flex justify-between gap-3">
                    <span>
                      {i.name} × {i.qty}
                    </span>
                    <span>{inr(i.line_total)}</span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>

        {error && <p className="alert-error mt-4">{error}</p>}

        <PaymentPanel order={order} onUpdated={setOrder} />

        {payment && payment.method === "cod" && (
          <p className="alert-success mt-6">
            Cash on delivery selected — pay in cash when your order
            arrives.{" "}
            <Link href={`/orders/${order.id}`} className="font-medium underline">
              View order details
            </Link>
          </p>
        )}
        {order.payment_status === "paid" && (
          <p className="mt-4 text-sm">
            <Link href={`/orders/${order.id}`} className="font-medium underline">
              View order details
            </Link>
          </p>
        )}
      </main>
    );
  }

  /* ------------------------------ form step ----------------------------- */
  return (
    <main className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Checkout</h1>
      {cart && cart.items.length === 0 && (
        <p className="mt-4 text-neutral-500">
          Your cart is empty.{" "}
          <Link href="/marketplace" className="font-medium font-bold text-cart underline">
            Add something first
          </Link>
        </p>
      )}
      {cart && cart.items.length > 0 && (
        <p className="mt-2 text-neutral-600 dark:text-neutral-400">
          {cart.items.reduce((n, i) => n + i.qty, 0)} item(s) · items{" "}
          <strong>{inr(cart.total)}</strong> · delivery{" "}
          <strong>
            {Number(cart.delivery_fee) > 0 ? inr(cart.delivery_fee) : "FREE"}
          </strong>{" "}
          · to pay <strong>{inr(cart.payable_total)}</strong> (final prices
          are read at checkout)
        </p>
      )}

      {prefilled && (
        <p className="alert-success mt-4">
          Delivery details prefilled from your last order — edit anything
          that changed and place the order; the edited details are saved
          for next time.
        </p>
      )}

      <form onSubmit={placeOrder} className="card mt-6 space-y-4 p-5 sm:p-6">
        {savedAddresses.length > 0 && (
          <fieldset>
            <legend className="label">Deliver to</legend>
            <div className="space-y-2">
              {savedAddresses.map((a) => (
                <label
                  key={a.id}
                  className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition ${
                    selectedAddressId === a.id
                      ? "border-cart bg-cart-soft ring-1 ring-cart dark:bg-emerald-950/30"
                      : "border-neutral-200 hover:border-neutral-300 dark:border-neutral-700"
                  }`}
                >
                  <input
                    type="radio"
                    name="saved-address"
                    checked={selectedAddressId === a.id}
                    onChange={() => setSelectedAddressId(a.id)}
                    className="mt-0.5 h-4 w-4 accent-cart"
                  />
                  <span className="text-sm">
                    <span className="font-semibold">{a.label}</span>
                    {a.is_default && (
                      <span className="pill pill-green ml-2">Default</span>
                    )}
                    <span className="mt-0.5 block text-neutral-500">
                      {a.name}, {a.line1}, {a.city} — {a.pincode} ({a.phone})
                    </span>
                  </span>
                </label>
              ))}
              <label
                className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3.5 transition ${
                  selectedAddressId === "new"
                    ? "border-cart bg-cart-soft ring-1 ring-cart dark:bg-emerald-950/30"
                    : "border-neutral-200 hover:border-neutral-300 dark:border-neutral-700"
                }`}
              >
                <input
                  type="radio"
                  name="saved-address"
                  checked={selectedAddressId === "new"}
                  onChange={() => setSelectedAddressId("new")}
                  className="h-4 w-4 accent-cart"
                />
                <span className="text-sm font-medium">
                  Use a new address
                </span>
              </label>
            </div>
          </fieldset>
        )}

        {selectedAddressId === "new" &&
          (
            [
              ["name", "Full name"],
              ["phone", "Phone"],
              ["line1", "Address line"],
              ["city", "City"],
              ["pincode", "PIN code"],
            ] as const
          ).map(([key, label]) => (
            <div key={key}>
              <label className="label" htmlFor={key}>
                {label}
              </label>
              <input
                id={key}
                required
                value={address[key]}
                onChange={(e) => {
                  dirtyRef.current = true;
                  setAddress((a) => ({ ...a, [key]: e.target.value }));
                }}
                className={inputCls}
              />
            </div>
          ))}

        <fieldset>
          <legend className="label">Payment method</legend>
          <div className="space-y-2">
            {(
              [
                ["card", "Card", "via Hyperswitch", "HYPERSWITCH"],
                ["upi", "UPI", "via Hyperswitch", "HYPERSWITCH"],
                ["cod", "Cash on delivery", "pay in cash when it arrives", null],
                // Demo accounts only — the server rejects this method
                // for anyone else, and it is not rendered for them.
                ...(DEMO_EMAILS.has(user.email.toLowerCase())
                  ? [
                      [
                        "test",
                        "Test payment",
                        "instant success, demo accounts only",
                        "DEMO ONLY",
                      ] as const,
                    ]
                  : []),
              ] as const
            ).map(([value, title, note, pill]) => (
              <label
                key={value}
                className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition ${
                  method === value
                    ? "border-cart bg-cart-soft ring-1 ring-cart dark:bg-emerald-950/30"
                    : "border-neutral-200 hover:border-neutral-300 dark:border-neutral-700"
                }`}
              >
                <input
                  type="radio"
                  name="method"
                  checked={method === value}
                  onChange={() => setMethod(value)}
                  className="mt-0.5 h-4 w-4 shrink-0 accent-cart"
                />
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    <span className="font-medium">{title}</span>
                    {pill && (
                      <span
                        className={`pill text-white ${
                          value === "test" ? "bg-violet-500" : "bg-sky-600"
                        }`}
                      >
                        {pill}
                      </span>
                    )}
                  </span>
                  <span className="block text-sm text-neutral-500">
                    {note}
                  </span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        {error && <p className="alert-error">{error}</p>}
        <button
          type="submit"
          disabled={busy || !cart || cart.items.length === 0}
          className="btn-cart w-full"
        >
          {busy ? "Placing order…" : "Place order"}
        </button>
      </form>
    </main>
  );
}
