"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import AdminGate from "@/components/AdminGate";
import {
  api,
  ApiRequestError,
  type AdminCategory,
} from "@/lib/api";

export default function AdminCategoriesPage() {
  const [categories, setCategories] = useState<AdminCategory[] | null>(null);
  const [name, setName] = useState("");
  const [renames, setRenames] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .adminCategories()
      .then((rows) => {
        setCategories(rows);
        setRenames(Object.fromEntries(rows.map((c) => [c.id, c.name])));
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

  async function create(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.adminCreateCategory({ name });
      setNotice(`Created “${created.name}” (slug: ${created.slug}).`);
      setName("");
      load();
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function rename(category: AdminCategory) {
    const next = renames[category.id]?.trim();
    if (!next || next === category.name) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await api.adminUpdateCategory(category.id, {
        name: next,
      });
      setNotice(`Renamed to “${updated.name}”.`);
      load();
    } catch (err) {
      showError(err);
    }
  }

  async function remove(category: AdminCategory) {
    if (
      !window.confirm(
        `Delete “${category.name}”? Its ${category.product_count} product(s) become uncategorised (not deleted).`
      )
    )
      return;
    setError(null);
    setNotice(null);
    try {
      await api.adminDeleteCategory(category.id);
      setNotice(`Deleted “${category.name}”.`);
      load();
    } catch (err) {
      showError(err);
    }
  }

  return (
    <AdminGate>
      <h2 className="text-xl font-extrabold tracking-tight">Categories</h2>
      <p className="mt-1 text-sm text-neutral-500">
        The catalog taxonomy behind the marketplace filters and the
        comparison category rail. Deleting a category detaches its
        products — they are never deleted with it.
      </p>

      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}

      <form onSubmit={create} className="card mt-5 flex flex-wrap items-end gap-3 p-5">
        <div className="min-w-56 flex-1">
          <label className="label" htmlFor="new-category">
            New category name
          </label>
          <input
            id="new-category"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="input w-full"
            placeholder="e.g. Beverages"
          />
        </div>
        <button
          type="submit"
          disabled={busy}
          className="btn-primary px-4 py-2"
        >
          {busy ? "Creating…" : "Create category"}
        </button>
      </form>

      {categories === null ? (
        <p className="mt-4 text-sm text-neutral-500">Loading…</p>
      ) : (
        <div className="card mt-5 overflow-x-auto p-0">
          <table className="w-full min-w-[440px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">Name</th>
                <th className="hidden px-4 py-3 font-bold sm:table-cell">Slug</th>
                <th className="px-4 py-3 font-bold">Products</th>
                <th className="px-4 py-3 font-bold">Actions</th>
              </tr>
            </thead>
            <tbody>
              {categories.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 bg-white px-4 py-3 dark:bg-neutral-900">
                    <input
                      value={renames[c.id] ?? c.name}
                      onChange={(e) =>
                        setRenames((r) => ({ ...r, [c.id]: e.target.value }))
                      }
                      className="input w-40 px-2 py-1 sm:w-56"
                      aria-label={`Name for ${c.name}`}
                    />
                  </td>
                  <td className="hidden px-4 py-3 text-neutral-500 sm:table-cell">{c.slug}</td>
                  <td className="px-4 py-3">{c.product_count}</td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <button
                        onClick={() => rename(c)}
                        className="inline-flex min-h-10 items-center justify-center rounded-md bg-cart px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-cart-deep sm:min-h-0"
                      >
                        Rename
                      </button>
                      <button
                        onClick={() => remove(c)}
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
