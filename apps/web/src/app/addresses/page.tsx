"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type AddressBookEntry } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";

const EMPTY = {
  label: "",
  name: "",
  phone: "",
  line1: "",
  city: "",
  pincode: "",
  is_default: false,
};

export default function AddressesPage() {
  const { user, loading } = useRequireRole();
  const [rows, setRows] = useState<AddressBookEntry[] | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .addresses()
      .then(setRows)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user?.role === "customer") load();
  }, [user, load]);

  async function add(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.createAddress(form);
      setForm(EMPTY);
      setNotice("Address saved.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    if (!window.confirm("Delete this saved address?")) return;
    setError(null);
    try {
      await api.deleteAddress(id);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete");
    }
  }

  async function makeDefault(id: string) {
    setError(null);
    try {
      await api.updateAddress(id, { is_default: true });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update");
    }
  }

  if (loading)
    return <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "customer") {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Address book</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
            log in as a customer
          </Link>{" "}
          to manage saved addresses.
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Address book</h1>
      <p className="mt-2 text-sm text-neutral-500">
        Save the places you order to — home, office, a parent’s house —
        and pick one at checkout instead of typing it every time.
      </p>
      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}

      {rows === null ? (
        <p className="mt-6 text-neutral-500">Loading addresses…</p>
      ) : rows.length === 0 ? (
        <p className="mt-6 text-neutral-500">No saved addresses yet.</p>
      ) : (
        <ul className="mt-6 space-y-3">
          {rows.map((a) => (
            <li key={a.id} className="card flex flex-wrap items-start gap-3 p-4">
              <div className="min-w-52 flex-1">
                <p className="font-semibold">
                  {a.label}
                  {a.is_default && (
                    <span className="pill pill-green ml-2">Default</span>
                  )}
                </p>
                <p className="mt-0.5 text-sm text-neutral-500">
                  {a.name}, {a.line1}, {a.city} — {a.pincode} ({a.phone})
                </p>
              </div>
              {!a.is_default && (
                <button
                  onClick={() => makeDefault(a.id)}
                  className="text-sm font-bold text-cart underline"
                >
                  Make default
                </button>
              )}
              <button
                onClick={() => remove(a.id)}
                className="text-sm font-semibold text-red-600 hover:underline"
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={add} className="card mt-8 space-y-4 p-5 sm:p-6">
        <h2 className="text-lg font-semibold">Add an address</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          {(
            [
              ["label", "Label (e.g. Home, Office)"],
              ["name", "Full name"],
              ["phone", "Phone"],
              ["line1", "Address line"],
              ["city", "City"],
              ["pincode", "PIN code"],
            ] as const
          ).map(([key, label]) => (
            <div key={key}>
              <label className="label" htmlFor={`addr-${key}`}>
                {label}
              </label>
              <input
                id={`addr-${key}`}
                required
                value={form[key]}
                onChange={(e) =>
                  setForm((f) => ({ ...f, [key]: e.target.value }))
                }
                className="input w-full"
              />
            </div>
          ))}
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={form.is_default}
            onChange={(e) =>
              setForm((f) => ({ ...f, is_default: e.target.checked }))
            }
            className="h-4 w-4 accent-cart"
          />
          Make this my default address
        </label>
        <button type="submit" disabled={busy} className="btn-cart">
          {busy ? "Saving…" : "Save address"}
        </button>
      </form>
    </main>
  );
}
