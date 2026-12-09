"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import OrderDetail from "@/components/OrderDetail";
import { api, type AdminOrderDetail } from "@/lib/api";

export default function AdminOrderDetailPage() {
  const params = useParams<{ id: string }>();
  const [order, setOrder] = useState<AdminOrderDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .adminOrder(params.id)
      .then(setOrder)
      .catch((e: Error) => setError(e.message));
  }, [params.id]);

  return (
    <AdminGate>
      <p className="text-sm">
        <Link href="/admin/orders" className="font-bold text-cart underline">
          ← All orders
        </Link>
      </p>
      {error && <p className="alert-error mt-4">{error}</p>}
      {!order && !error && (
        <p className="mt-4 text-sm text-neutral-500">Loading…</p>
      )}
      {order && (
        <div className="card mt-4 p-5">
          <p className="text-sm text-neutral-500">
            Customer:{" "}
            <span className="font-semibold text-neutral-700 dark:text-neutral-200">
              {order.customer_name}
            </span>{" "}
            ({order.customer_email}) · order{" "}
            <code className="text-xs">{order.id}</code>
          </p>
          <div className="mt-3">
            <OrderDetail order={order} />
          </div>
        </div>
      )}
    </AdminGate>
  );
}
