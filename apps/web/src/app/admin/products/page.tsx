"use client";

import { useCallback, useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import {
  api,
  ApiRequestError,
  type AdminProduct,
} from "@/lib/api";
import { inr } from "@/lib/format";

const smallInputCls = "input w-24 px-2 py-1";

export default function AdminProductsPage() {
  const [products, setProducts] = useState<AdminProduct[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [rowEdits, setRowEdits] = useState<
    Record<string, { price: string; stock: string }>
  >({});

  const load = useCallback(() => {
    api
      .adminProducts()
      .then((rows) => {
        setProducts(rows);
        setRowEdits(
          Object.fromEntries(
            rows.map((p) => [
              p.id,
              {
                price: p.price !== null ? String(p.price) : "",
                stock: p.stock_qty !== null ? String(p.stock_qty) : "0",
              },
            ])
          )
        );
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  function showError(e: unknown) {
    setError(
      e instanceof ApiRequestError
        ? `${e.message} (HTTP ${e.status})`
        : e instanceof Error
          ? e.message
          : "Something went wrong"
    );
  }

  async function saveRow(product: AdminProduct) {
    const edit = rowEdits[product.id];
    if (!edit) return;
    setError(null);
    setNotice(null);
    try {
      await api.adminUpdateProduct(product.id, {
        price: Number(edit.price),
        stock_qty: Number(edit.stock),
      });
      setNotice(`Updated ${product.name}.`);
      load();
    } catch (e) {
      showError(e);
    }
  }

  async function toggleActive(product: AdminProduct) {
    setError(null);
    setNotice(null);
    try {
      await api.adminUpdateProduct(product.id, {
        is_active: !product.is_active,
      });
      setNotice(
        `${product.name} is now ${product.is_active ? "inactive" : "active"}.`
      );
      load();
    } catch (e) {
      showError(e);
    }
  }

  async function remove(product: AdminProduct) {
    if (!window.confirm(`Delete “${product.name}”? This cannot be undone.`))
      return;
    setError(null);
    setNotice(null);
    try {
      await api.adminDeleteProduct(product.id);
      setNotice(`Deleted ${product.name}.`);
      load();
    } catch (e) {
      showError(e);
    }
  }

  return (
    <AdminGate>
      <h2 className="text-xl font-extrabold tracking-tight">All products</h2>
      <p className="mt-1 text-sm text-neutral-500">
        Every product on the platform — including pending vendors&apos; and
        inactive ones the public catalog hides. Admin edits bypass the
        vendor ownership rule; vendors still see only their own.
      </p>

      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}

      {products === null ? (
        <p className="mt-4 text-sm text-neutral-500">Loading…</p>
      ) : (
        <div className="card mt-4 overflow-x-auto p-0">
          <table className="w-full min-w-[780px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Product</th>
                <th className="px-4 py-3 font-bold">Vendor</th>
                <th className="hidden px-4 py-3 font-bold lg:table-cell">Category</th>
                <th className="px-4 py-3 font-bold">Price (₹)</th>
                <th className="px-4 py-3 font-bold">Stock</th>
                <th className="px-4 py-3 font-bold">Status</th>
                <th className="px-4 py-3 font-bold">Actions</th>
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <tr
                  key={p.id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 min-w-48 bg-white px-4 py-3 dark:bg-neutral-900">
                    <span className="font-medium">{p.name}</span>
                    <span className="block text-xs text-neutral-400">
                      {p.brand} · {p.quantity_label} · MRP {inr(p.mrp)}
                    </span>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">{p.vendor_store ?? "—"}</td>
                  <td className="hidden px-4 py-3 lg:table-cell">{p.category ?? "—"}</td>
                  <td className="px-4 py-3">
                    <input
                      value={rowEdits[p.id]?.price ?? ""}
                      onChange={(e) =>
                        setRowEdits((r) => ({
                          ...r,
                          [p.id]: {
                            price: e.target.value,
                            stock: r[p.id]?.stock ?? "0",
                          },
                        }))
                      }
                      type="number"
                      min="0"
                      step="0.01"
                      className={smallInputCls}
                      aria-label={`Price for ${p.name}`}
                    />
                  </td>
                  <td className="px-4 py-3">
                    <input
                      value={rowEdits[p.id]?.stock ?? ""}
                      onChange={(e) =>
                        setRowEdits((r) => ({
                          ...r,
                          [p.id]: {
                            price: r[p.id]?.price ?? "",
                            stock: e.target.value,
                          },
                        }))
                      }
                      type="number"
                      min="0"
                      className={smallInputCls}
                      aria-label={`Stock for ${p.name}`}
                    />
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {p.is_active ? (
                      <span className="pill pill-green">active</span>
                    ) : (
                      <span className="pill pill-neutral">inactive</span>
                    )}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <div className="flex gap-2">
                      <button
                        onClick={() => saveRow(p)}
                        className="inline-flex min-h-10 items-center justify-center rounded-md bg-cart px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-cart-deep sm:min-h-0"
                      >
                        Save
                      </button>
                      <button
                        onClick={() => toggleActive(p)}
                        className="inline-flex min-h-10 items-center justify-center rounded-md border border-neutral-300 px-2.5 py-1 text-xs font-medium transition hover:bg-neutral-50 sm:min-h-0 dark:border-neutral-700 dark:hover:bg-neutral-800"
                      >
                        {p.is_active ? "Deactivate" : "Activate"}
                      </button>
                      <button
                        onClick={() => remove(p)}
                        className="inline-flex min-h-10 items-center justify-center rounded-md border border-red-300 px-2.5 py-1 text-xs font-medium text-red-600 transition hover:bg-red-50 sm:min-h-0 dark:border-red-800 dark:hover:bg-red-950/40"
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AdminGate>
  );
}
