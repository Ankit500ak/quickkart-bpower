"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  api,
  ApiRequestError,
  type Category,
  type VendorProduct,
  type VendorProfile,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { inr } from "@/lib/format";

const inputCls =
  "w-full rounded-lg border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900";
const smallInputCls =
  "w-24 rounded-md border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-900";

interface FormState {
  name: string;
  brand: string;
  category_id: string;
  quantity_value: string;
  quantity_unit: string;
  price: string;
  mrp: string;
  stock_qty: string;
}

const EMPTY_FORM: FormState = {
  name: "",
  brand: "",
  category_id: "",
  quantity_value: "",
  quantity_unit: "g",
  price: "",
  mrp: "",
  stock_qty: "0",
};

export default function VendorProductsPage() {
  const { user, loading } = useAuth();
  const [profile, setProfile] = useState<VendorProfile | null>(null);
  const [products, setProducts] = useState<VendorProduct[] | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Per-row inline price/stock edits: productId -> {price, stock}
  const [rowEdits, setRowEdits] = useState<
    Record<string, { price: string; stock: string }>
  >({});

  const load = useCallback(() => {
    Promise.all([api.vendorProfile(), api.vendorProducts()])
      .then(([p, prods]) => {
        setProfile(p);
        setProducts(prods);
        setRowEdits(
          Object.fromEntries(
            prods.map((pr) => [
              pr.id,
              {
                price: pr.price !== null ? String(pr.price) : "",
                stock: pr.stock_qty !== null ? String(pr.stock_qty) : "0",
              },
            ])
          )
        );
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user?.role === "vendor") {
      load();
      api.categories().then(setCategories).catch(() => setCategories([]));
    }
  }, [user, load]);

  function showError(e: unknown) {
    setError(
      e instanceof ApiRequestError
        ? `${e.message} (HTTP ${e.status})`
        : e instanceof Error
          ? e.message
          : "Something went wrong"
    );
  }

  async function submitForm(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    const payload: Record<string, unknown> = {
      name: form.name,
      brand: form.brand || null,
      category_id: form.category_id || null,
      quantity_value: form.quantity_value ? Number(form.quantity_value) : null,
      quantity_unit: form.quantity_unit || null,
      price: Number(form.price),
      mrp: form.mrp ? Number(form.mrp) : null,
      stock_qty: Number(form.stock_qty),
    };
    try {
      if (editingId) {
        await api.vendorUpdateProduct(editingId, payload);
        setNotice("Product updated.");
      } else {
        await api.vendorCreateProduct(payload);
        setNotice("Product created.");
      }
      setForm(EMPTY_FORM);
      setEditingId(null);
      load();
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function saveRow(product: VendorProduct) {
    const edit = rowEdits[product.id];
    if (!edit) return;
    setError(null);
    setNotice(null);
    try {
      await api.vendorUpdateProduct(product.id, {
        price: Number(edit.price),
        stock_qty: Number(edit.stock),
      });
      setNotice(`Updated ${product.name}.`);
      load();
    } catch (err) {
      showError(err);
    }
  }

  async function remove(product: VendorProduct) {
    if (!window.confirm(`Delete “${product.name}”? This cannot be undone.`))
      return;
    setError(null);
    setNotice(null);
    try {
      await api.vendorDeleteProduct(product.id);
      setNotice(`Deleted ${product.name}.`);
      load();
    } catch (err) {
      showError(err);
    }
  }

  function startEdit(product: VendorProduct) {
    setEditingId(product.id);
    setForm({
      name: product.name,
      brand: product.brand ?? "",
      category_id:
        categories.find((c) => c.name === product.category)?.id ?? "",
      quantity_value: "",
      quantity_unit: "g",
      price: product.price !== null ? String(product.price) : "",
      mrp: product.mrp !== null ? String(product.mrp) : "",
      stock_qty: product.stock_qty !== null ? String(product.stock_qty) : "0",
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (loading) return <main className="mx-auto max-w-5xl px-6 py-10">Loading…</main>;
  if (!user || user.role !== "vendor") {
    return (
      <main className="mx-auto max-w-5xl px-6 py-10">
        <h1 className="text-3xl font-bold">Vendor panel</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="text-emerald-700 underline">
            log in as a vendor
          </Link>{" "}
          (demo: <code>vendor@demo.in</code> / <code>demo1234</code>).
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <h1 className="text-3xl font-bold">Vendor panel</h1>

      {profile && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-neutral-200 px-5 py-4 dark:border-neutral-800">
          <span className="text-lg font-semibold">{profile.store_name}</span>
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
              profile.status === "approved"
                ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
            }`}
          >
            {profile.status}
          </span>
          <span className="text-sm text-neutral-500">
            commission {Number(profile.commission_rate)}% · {profile.owner_email}
          </span>
        </div>
      )}
      {profile && profile.status !== "approved" && (
        <p className="mt-4 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
          Your store is <strong>{profile.status}</strong>. The API enforces
          the approval gate server-side: creating or editing products will
          return HTTP 403 until an admin approves the store — try it and
          watch the error below.
        </p>
      )}

      {error && (
        <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
      )}
      {notice && (
        <p className="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
          {notice}
        </p>
      )}

      <section className="mt-8 rounded-xl border border-neutral-200 p-5 dark:border-neutral-800">
        <h2 className="text-xl font-semibold">
          {editingId ? "Edit product" : "Add a product"}
        </h2>
        <form
          onSubmit={submitForm}
          className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
        >
          <div>
            <label className="text-sm font-medium">Name *</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-sm font-medium">Brand</label>
            <input
              value={form.brand}
              onChange={(e) => setForm({ ...form, brand: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-sm font-medium">Category</label>
            <select
              value={form.category_id}
              onChange={(e) =>
                setForm({ ...form, category_id: e.target.value })
              }
              className={inputCls}
            >
              <option value="">— none —</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-sm font-medium">Pack size</label>
            <div className="flex gap-2">
              <input
                type="number"
                min="0"
                step="any"
                value={form.quantity_value}
                onChange={(e) =>
                  setForm({ ...form, quantity_value: e.target.value })
                }
                className={inputCls}
                placeholder="500"
              />
              <select
                value={form.quantity_unit}
                onChange={(e) =>
                  setForm({ ...form, quantity_unit: e.target.value })
                }
                className={inputCls}
              >
                {["g", "kg", "ml", "L", "pc"].map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="text-sm font-medium">Price (₹) *</label>
            <input
              type="number"
              min="0"
              step="0.01"
              required
              value={form.price}
              onChange={(e) => setForm({ ...form, price: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-sm font-medium">MRP (₹)</label>
            <input
              type="number"
              min="0"
              step="0.01"
              value={form.mrp}
              onChange={(e) => setForm({ ...form, mrp: e.target.value })}
              className={inputCls}
            />
          </div>
          <div>
            <label className="text-sm font-medium">Stock qty</label>
            <input
              type="number"
              min="0"
              value={form.stock_qty}
              onChange={(e) =>
                setForm({ ...form, stock_qty: e.target.value })
              }
              className={inputCls}
            />
          </div>
          <div className="flex items-end gap-2">
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {busy ? "Saving…" : editingId ? "Save changes" : "Add product"}
            </button>
            {editingId && (
              <button
                type="button"
                onClick={() => {
                  setEditingId(null);
                  setForm(EMPTY_FORM);
                }}
                className="rounded-lg border border-neutral-300 px-4 py-2 text-sm font-medium dark:border-neutral-700"
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-semibold">Your products</h2>
        {products === null ? (
          <p className="mt-3 text-neutral-500">Loading products…</p>
        ) : products.length === 0 ? (
          <p className="mt-3 text-neutral-500">No products yet.</p>
        ) : (
          <div className="mt-4 overflow-x-auto rounded-xl border border-neutral-200 dark:border-neutral-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-neutral-50 text-neutral-500 dark:bg-neutral-900">
                <tr>
                  <th className="px-4 py-3 font-medium">Product</th>
                  <th className="px-4 py-3 font-medium">Category</th>
                  <th className="px-4 py-3 font-medium">Price (₹)</th>
                  <th className="px-4 py-3 font-medium">Stock</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100 dark:divide-neutral-800">
                {products.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3">
                      <span className="font-medium">{p.name}</span>
                      <span className="block text-xs text-neutral-400">
                        {p.brand} · {p.quantity_label} · MRP {inr(p.mrp)}
                      </span>
                    </td>
                    <td className="px-4 py-3">{p.category ?? "—"}</td>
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
                      {p.stock_qty !== null &&
                        p.low_stock_threshold !== null &&
                        p.stock_qty <= p.low_stock_threshold && (
                          <span className="ml-2 text-xs font-medium text-amber-600">
                            low stock
                          </span>
                        )}
                    </td>
                    <td className="px-4 py-3">
                      {p.is_active ? "active" : "inactive"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        <button
                          onClick={() => saveRow(p)}
                          className="rounded-md bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                        >
                          Save
                        </button>
                        <button
                          onClick={() => startEdit(p)}
                          className="rounded-md border border-neutral-300 px-2.5 py-1 text-xs font-medium dark:border-neutral-700"
                        >
                          Edit
                        </button>
                        <button
                          onClick={() => remove(p)}
                          className="rounded-md border border-red-300 px-2.5 py-1 text-xs font-medium text-red-600 dark:border-red-800"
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
        <p className="mt-3 text-sm text-neutral-500">
          Ownership is enforced by the API: editing another vendor&apos;s
          product returns HTTP 403 — the UI never even shows them here.
        </p>
      </section>
    </main>
  );
}
