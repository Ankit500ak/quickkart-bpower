import type { Order } from "@/lib/api";
import { inr } from "@/lib/format";

function statusPill(status: string) {
  const s = status.toLowerCase();
  if (["paid", "success", "delivered", "completed"].includes(s))
    return "pill pill-green";
  if (["pending", "initiated", "placed"].includes(s)) return "pill pill-amber";
  if (["failed", "cancelled", "rejected"].includes(s)) return "pill pill-red";
  return "pill pill-blue";
}

const DELIVERY_STEPS = [
  ["awaiting_assignment", "Partner being assigned"],
  ["assigned", "Partner assigned"],
  ["picked_up", "Picked up"],
  ["out_for_delivery", "Out for delivery"],
  ["delivered", "Delivered"],
] as const;

/** The last-mile chain for one sub-order: where the parcel is, who
 * is bringing it, and the ETA promised at placement. */
function DeliveryTracker({
  delivery,
}: {
  delivery: NonNullable<Order["sub_orders"][number]["delivery"]>;
}) {
  if (delivery.status === "cancelled") {
    return (
      <p className="mt-2 text-xs font-medium text-red-600">
        Delivery cancelled with this part of the order.
      </p>
    );
  }
  const current = DELIVERY_STEPS.findIndex(([key]) => key === delivery.status);
  return (
    <div className="mt-3 border-t border-neutral-200/70 pt-3 dark:border-neutral-700/60">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {DELIVERY_STEPS.map(([key, label], i) => (
          <span key={key} className="flex items-center gap-2">
            <span
              className={`flex items-center gap-1.5 text-xs font-medium ${
                i <= current
                  ? "text-cart-deep dark:text-emerald-400"
                  : "text-neutral-400"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  i <= current ? "bg-cart" : "bg-neutral-300 dark:bg-neutral-600"
                }`}
              />
              {label}
            </span>
            {i < DELIVERY_STEPS.length - 1 && (
              <span className="h-px w-4 bg-neutral-300 dark:bg-neutral-600" />
            )}
          </span>
        ))}
      </div>
      <p className="mt-1.5 text-xs text-neutral-500">
        {delivery.partner_name
          ? `Delivery partner: ${delivery.partner_name} · `
          : "Finding a delivery partner · "}
        Arriving by{" "}
        {new Date(delivery.estimated_delivery_at).toLocaleTimeString("en-IN", {
          hour: "numeric",
          minute: "2-digit",
        })}{" "}
        (~{delivery.eta_minutes} min from placement)
      </p>
    </div>
  );
}

/** Shared order rendering: per-vendor split, items with frozen prices,
 * payment state. Used by the history list and the detail page. */
export default function OrderDetail({ order }: { order: Order }) {
  const addr = order.address_snapshot;
  // The latest attempt is the payment that describes the order now;
  // earlier failed attempts stay in the record (see PaymentPanel).
  const payment = order.payments[order.payments.length - 1];
  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <p className="text-lg font-bold">Total {inr(order.total_amount)}</p>
        <span className={statusPill(order.status)}>order: {order.status}</span>
        <span className={statusPill(order.payment_status)}>
          payment: {order.payment_status}
          {payment ? ` (${payment.method.replace("_", " ")})` : ""}
        </span>
        {payment && payment.method === "test" ? (
          <span className="pill bg-violet-500 text-white">DEMO TEST</span>
        ) : payment && payment.test_mode ? (
          <span className="pill bg-amber-500 text-white">TEST MODE</span>
        ) : null}
        <span className="ml-auto text-sm text-neutral-400">
          {new Date(order.placed_at).toLocaleString("en-IN")}
        </span>
      </div>

      {addr && (
        <p className="mt-2 text-sm text-neutral-500">
          Deliver to: {addr.name}, {addr.line1}, {addr.city} — {addr.pincode}{" "}
          ({addr.phone})
        </p>
      )}

      <dl className="mt-3 max-w-sm space-y-1 text-sm">
        <div className="flex justify-between">
          <dt className="text-neutral-500">Items</dt>
          <dd className="font-medium">
            {inr(
              order.sub_orders.reduce((n, s) => n + Number(s.subtotal), 0)
            )}
          </dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-neutral-500">Delivery fee</dt>
          <dd className="font-medium">
            {Number(order.delivery_fee) > 0 ? (
              inr(order.delivery_fee)
            ) : (
              <span className="font-semibold text-cart-deep dark:text-emerald-400">
                FREE
              </span>
            )}
          </dd>
        </div>
        {Number(order.refunded_amount) > 0 && (
          <div className="flex justify-between">
            <dt className="text-neutral-500">Refunded</dt>
            <dd className="font-medium text-cart-deep dark:text-emerald-400">
              −{inr(order.refunded_amount)}
            </dd>
          </div>
        )}
        {order.estimated_delivery_at && order.status !== "cancelled" && (
          <div className="flex justify-between">
            <dt className="text-neutral-500">Estimated delivery</dt>
            <dd className="font-medium">
              {new Date(order.estimated_delivery_at).toLocaleString("en-IN", {
                day: "numeric",
                month: "short",
                hour: "numeric",
                minute: "2-digit",
              })}
            </dd>
          </div>
        )}
      </dl>

      {order.refunds && order.refunds.length > 0 && (
        <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 dark:border-emerald-900 dark:bg-emerald-950/30">
          <p className="text-sm font-semibold">Refunds</p>
          <ul className="mt-1.5 space-y-1 text-sm text-neutral-600 dark:text-neutral-300">
            {order.refunds.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-x-2">
                <span className="font-medium">{inr(r.amount)}</span>
                <span className={statusPill(r.status === "succeeded" ? "success" : r.status)}>
                  {r.status === "pending_manual"
                    ? "pending — manual payout (COD)"
                    : r.status}
                </span>
                <span className="text-xs text-neutral-400">
                  via {r.provider}
                  {r.reason ? ` · ${r.reason}` : ""}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {payment && payment.provider_payment_id && (
        <p className="mt-1 text-xs text-neutral-400">
          Payment ID{" "}
          <span className="font-mono">{payment.provider_payment_id}</span>
          {payment.instrument_label ? ` · ${payment.instrument_label}` : ""}
          {payment.provider ? ` · via ${payment.provider}` : ""}
          {` · attempt status: ${payment.status}`}
        </p>
      )}

      <ul className="mt-4 space-y-3">
        {order.sub_orders.map((s) => (
          <li
            key={s.id}
            className="rounded-xl border border-neutral-200 bg-neutral-50/50 p-4 dark:border-neutral-800 dark:bg-neutral-800/30"
          >
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="font-semibold">{s.vendor_store}</span>
              <span className={statusPill(s.status)}>{s.status}</span>
              <span className="ml-auto text-sm font-semibold">
                subtotal {inr(s.subtotal)}
              </span>
            </p>
            <ul className="mt-2 space-y-1 border-t border-neutral-200/70 pt-2 text-sm text-neutral-600 dark:border-neutral-700/60 dark:text-neutral-400">
              {s.items.map((i) => (
                <li key={i.product_id} className="flex justify-between gap-3">
                  <span>
                    {i.name} ({i.quantity_label}) × {i.qty} @{" "}
                    {inr(i.unit_price)}
                  </span>
                  <span className="font-medium">{inr(i.line_total)}</span>
                </li>
              ))}
            </ul>
            {s.commission_rate !== undefined &&
              s.commission_amount !== undefined &&
              s.vendor_payout !== undefined && (
                <p className="mt-2 flex flex-wrap justify-between gap-2 border-t border-neutral-200/70 pt-2 text-xs text-neutral-400 dark:border-neutral-700/60">
                  <span>
                    commission {Number(s.commission_rate)}% ={" "}
                    {inr(s.commission_amount)}
                  </span>
                  <span>vendor payout {inr(s.vendor_payout)}</span>
                </p>
              )}
            {s.delivery && <DeliveryTracker delivery={s.delivery} />}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-neutral-400">
        Item prices are frozen at purchase time; later price changes do not
        affect this order.
      </p>
    </div>
  );
}
