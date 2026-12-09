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
