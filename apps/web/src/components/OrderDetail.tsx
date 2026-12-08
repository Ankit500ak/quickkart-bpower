import type { Order } from "@/lib/api";
import { inr } from "@/lib/format";

/** Shared order rendering: per-vendor split, items with frozen prices,
 * payment state. Used by the history list and the detail page. */
export default function OrderDetail({ order }: { order: Order }) {
  const addr = order.address_snapshot;
  return (
    <div>
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <p className="font-semibold">Total {inr(order.total_amount)}</p>
        <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs font-medium dark:bg-neutral-800">
          order: {order.status}
        </span>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            order.payment_status === "paid"
              ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
              : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
          }`}
        >
          payment: {order.payment_status}
          {order.payments[0] ? ` (${order.payments[0].method.replace("_", " ")})` : ""}
        </span>
        <span className="text-sm text-neutral-400">
          {new Date(order.placed_at).toLocaleString("en-IN")}
        </span>
      </div>

      {addr && (
        <p className="mt-2 text-sm text-neutral-500">
          Deliver to: {addr.name}, {addr.line1}, {addr.city} — {addr.pincode}{" "}
          ({addr.phone})
        </p>
      )}

      <ul className="mt-3 space-y-3">
        {order.sub_orders.map((s) => (
          <li
            key={s.id}
            className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800"
          >
            <p className="text-sm font-medium">
              {s.vendor_store} · subtotal {inr(s.subtotal)} · status {s.status}
            </p>
            <ul className="mt-1 text-sm text-neutral-500">
              {s.items.map((i) => (
                <li key={i.product_id}>
                  {i.name} ({i.quantity_label}) × {i.qty} @ {inr(i.unit_price)}{" "}
                  = {inr(i.line_total)}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-neutral-400">
        Item prices are frozen at purchase time; later price changes do not
        affect this order.
      </p>
    </div>
  );
}
