"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, ApiRequestError, type Delivery } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";
import { inr } from "@/lib/format";

const STATUS_LABEL: Record<string, string> = {
  awaiting_assignment: "Waiting for a partner",
  assigned: "Assigned to you",
  picked_up: "Picked up",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

function DeliveryCard({
  d,
  busy,
  onAction,
  showAccept,
}: {
  d: Delivery;
  busy: boolean;
  onAction: (d: Delivery, action: string) => void;
  showAccept?: boolean;
}) {
  const addr = d.address_snapshot;
  const isCod = Number(d.cod_amount) > 0;
  return (
    <section className="card p-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div>
          <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
            Pickup
          </p>
          <p className="font-semibold">{d.vendor_store}</p>
        </div>
        <div>
          <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
            Deliver to
          </p>
          <p className="font-semibold">
            {d.customer_name}
            {d.customer_city ? ` · ${d.customer_city}` : ""}
          </p>
          {addr && (
            <p className="text-xs text-neutral-400">
              {addr.line1}, {addr.city} — {addr.pincode} ({addr.phone})
            </p>
          )}
        </div>
        <div>
          <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
            ETA
          </p>
          <p className="font-semibold">
            {new Date(d.estimated_delivery_at).toLocaleTimeString("en-IN", {
              hour: "numeric",
              minute: "2-digit",
            })}
          </p>
        </div>
        {isCod && (
          <div>
            <p className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
              Collect cash
            </p>
            <p className="font-semibold text-amber-600 dark:text-amber-400">
              {inr(d.cod_amount)}
              {d.cod_collected ? " · collected" : ""}
            </p>
          </div>
        )}
        <span className="pill pill-blue ml-auto">
          {STATUS_LABEL[d.status] ?? d.status}
        </span>
      </div>

      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-neutral-500">
        {d.items.map((i, idx) => (
          <li key={idx}>
            {i.name} × {i.qty}
          </li>
        ))}
      </ul>

      <div className="mt-4 flex flex-wrap gap-2">
        {showAccept && (
          <button
            onClick={() => onAction(d, "accept")}
            disabled={busy}
            className="rounded-lg bg-cart px-4 py-2 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60"
          >
            Accept delivery
          </button>
        )}
        {d.status === "assigned" && (
          <button
            onClick={() => onAction(d, "pickup")}
            disabled={busy}
            className="rounded-lg bg-cart px-4 py-2 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60"
          >
            Mark picked up
          </button>
        )}
        {d.status === "picked_up" && (
          <button
            onClick={() => onAction(d, "out")}
            disabled={busy}
            className="rounded-lg bg-cart px-4 py-2 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60"
          >
            Out for delivery
          </button>
        )}
        {d.status === "out_for_delivery" && (
          <button
            onClick={() => onAction(d, "delivered")}
            disabled={busy}
            className="rounded-lg bg-cart px-4 py-2 text-sm font-semibold text-white transition hover:bg-cart-deep disabled:opacity-60"
          >
            {isCod && !d.cod_collected
              ? `Delivered — cash ${inr(d.cod_amount)} collected`
              : "Mark delivered"}
          </button>
        )}
      </div>
    </section>
  );
}

export default function DeliveryDashboardPage() {
  const { user, loading } = useRequireRole();
  const [available, setAvailable] = useState<Delivery[] | null>(null);
  const [mine, setMine] = useState<Delivery[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([api.deliveryAvailable(), api.deliveryMine()])
      .then(([a, m]) => {
        setAvailable(a);
        setMine(m);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user?.role === "delivery") load();
  }, [user, load]);

  async function act(d: Delivery, action: string) {
    setBusyId(d.id);
    setError(null);
    setNotice(null);
    try {
      if (action === "accept") await api.deliveryAccept(d.id);
      else if (action === "pickup") await api.deliveryPickup(d.id);
      else if (action === "out") await api.deliveryOutForDelivery(d.id);
      else if (action === "delivered")
        await api.deliveryDelivered(d.id, Number(d.cod_amount) > 0);
      setNotice("Delivery updated.");
      load();
    } catch (e) {
      setError(
        e instanceof ApiRequestError
          ? e.message
          : e instanceof Error
            ? e.message
            : "Something went wrong"
      );
    } finally {
      setBusyId(null);
    }
  }

  if (loading)
    return <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "delivery") {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">
          Delivery dashboard
        </h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
            log in as a delivery partner
          </Link>{" "}
          (demo: <code>rider@demo.in</code> / <code>demo1234</code>).
        </p>
      </main>
    );
  }

  const active = (mine ?? []).filter(
    (d) => !["delivered", "cancelled"].includes(d.status)
  );
  const done = (mine ?? []).filter((d) => d.status === "delivered");
  const codPending = (mine ?? [])
    .filter((d) => d.cod_collected && !d.cod_remitted_at)
    .reduce((n, d) => n + Number(d.cod_amount), 0);

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">
        Delivery dashboard
      </h1>
      <p className="mt-2 text-sm text-neutral-500">
        Accept deliveries from the pool (or wait for an admin to assign
        you one), then move each one along: picked up → out for delivery
        → delivered. For cash-on-delivery orders, the delivered button
        also records that you collected the cash.
      </p>
      {codPending > 0 && (
        <p className="alert-warn mt-4">
          You are holding <strong>{inr(codPending)}</strong> in collected
          COD cash that has not been remitted to the platform yet.
        </p>
      )}
      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}

      <h2 className="mt-8 text-xl font-extrabold tracking-tight">
        Available near you
      </h2>
      {available === null ? (
        <p className="mt-3 text-neutral-500">Loading…</p>
      ) : available.length === 0 ? (
        <p className="mt-3 text-neutral-500">
          No unassigned deliveries right now.
        </p>
      ) : (
        <div className="mt-3 space-y-4">
          {available.map((d) => (
            <DeliveryCard
              key={d.id}
              d={d}
              busy={busyId === d.id}
              onAction={act}
              showAccept
            />
          ))}
        </div>
      )}

      <h2 className="mt-10 text-xl font-extrabold tracking-tight">
        Your deliveries
      </h2>
      {mine === null ? (
        <p className="mt-3 text-neutral-500">Loading…</p>
      ) : active.length === 0 && done.length === 0 ? (
        <p className="mt-3 text-neutral-500">
          Nothing assigned to you yet — accept one from the pool above.
        </p>
      ) : (
        <div className="mt-3 space-y-4">
          {active.map((d) => (
            <DeliveryCard
              key={d.id}
              d={d}
              busy={busyId === d.id}
              onAction={act}
            />
          ))}
          {done.map((d) => (
            <DeliveryCard
              key={d.id}
              d={d}
              busy={busyId === d.id}
              onAction={act}
            />
          ))}
        </div>
      )}
    </main>
  );
}
