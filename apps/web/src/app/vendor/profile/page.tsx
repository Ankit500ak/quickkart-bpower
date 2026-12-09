"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { api, type VendorProfile } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";

export default function VendorProfilePage() {
  const { user, loading } = useRequireRole();
  const [profile, setProfile] = useState<VendorProfile | null>(null);
  const [form, setForm] = useState({
    store_name: "",
    description: "",
    address_line: "",
    city: "",
    pincode: "",
    gstin: "",
    fssai_licence: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user?.role === "vendor") {
      api
        .vendorProfile()
        .then((p) => {
          setProfile(p);
          setForm({
            store_name: p.store_name ?? "",
            description: p.description ?? "",
            address_line: p.address_line ?? "",
            city: p.city ?? "",
            pincode: p.pincode ?? "",
            gstin: p.gstin ?? "",
            fssai_licence: p.fssai_licence ?? "",
          });
        })
        .catch((e: Error) => setError(e.message));
    }
  }, [user]);

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const payload: Record<string, unknown> = {
        store_name: form.store_name,
        description: form.description || null,
        address_line: form.address_line || null,
        city: form.city || null,
        pincode: form.pincode || null,
        gstin: form.gstin ? form.gstin.toUpperCase() : null,
        fssai_licence: form.fssai_licence || null,
      };
      const updated = await api.vendorUpdateProfile(payload);
      setProfile(updated);
      setNotice("Store profile saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setBusy(false);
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
  if (user.role !== "vendor") {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Store profile</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
            log in as a vendor
          </Link>{" "}
          (demo: <code>vendor@demo.in</code> / <code>demo1234</code>).
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-3xl font-bold tracking-tight">Store profile</h1>
        <Link
          href="/vendor/products"
          className="text-sm font-bold text-cart underline"
        >
          ← Back to products
        </Link>
      </div>
      <p className="mt-2 text-sm text-neutral-500">
        Your pickup address is what delivery partners navigate to and
        what the delivery-time estimate is computed from — keep it
        current. Status:{" "}
        <strong>{profile?.status ?? "…"}</strong>
        {profile && ` · commission ${Number(profile.commission_rate)}%`}
      </p>

      {error && <p className="alert-error mt-4">{error}</p>}
      {notice && <p className="alert-success mt-4">{notice}</p>}

      <form onSubmit={save} className="card mt-6 space-y-4 p-5 sm:p-6">
        <div>
          <label className="label" htmlFor="store_name">
            Store name
          </label>
          <input
            id="store_name"
            required
            value={form.store_name}
            onChange={(e) =>
              setForm((f) => ({ ...f, store_name: e.target.value }))
            }
            className="input w-full"
          />
        </div>
        <div>
          <label className="label" htmlFor="description">
            Description
          </label>
          <textarea
            id="description"
            value={form.description}
            onChange={(e) =>
              setForm((f) => ({ ...f, description: e.target.value }))
            }
            className="input w-full"
            rows={2}
          />
        </div>
        <fieldset className="space-y-4">
          <legend className="label">Pickup address</legend>
          <div>
            <label className="label" htmlFor="address_line">
              Address line
            </label>
            <input
              id="address_line"
              value={form.address_line}
              onChange={(e) =>
                setForm((f) => ({ ...f, address_line: e.target.value }))
              }
              className="input w-full"
              placeholder="Shop 12, Green Park Market, Sector 45"
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="city">
                City
              </label>
              <input
                id="city"
                value={form.city}
                onChange={(e) =>
                  setForm((f) => ({ ...f, city: e.target.value }))
                }
                className="input w-full"
              />
            </div>
            <div>
              <label className="label" htmlFor="pincode">
                PIN code (6 digits)
              </label>
              <input
                id="pincode"
                value={form.pincode}
                onChange={(e) =>
                  setForm((f) => ({ ...f, pincode: e.target.value }))
                }
                className="input w-full"
                inputMode="numeric"
              />
            </div>
          </div>
        </fieldset>
        <fieldset className="space-y-4">
          <legend className="label">
            Statutory identifiers (optional, format-checked)
          </legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="gstin">
                GSTIN
              </label>
              <input
                id="gstin"
                value={form.gstin}
                onChange={(e) =>
                  setForm((f) => ({ ...f, gstin: e.target.value }))
                }
                className="input w-full"
                placeholder="06AAKCF1234A1Z5"
              />
              <p className="mt-1 text-xs text-neutral-400">
                15 characters: 2-digit state code, PAN, entity code, Z,
                check digit.
              </p>
            </div>
            <div>
              <label className="label" htmlFor="fssai">
                FSSAI licence no.
              </label>
              <input
                id="fssai"
                value={form.fssai_licence}
                onChange={(e) =>
                  setForm((f) => ({ ...f, fssai_licence: e.target.value }))
                }
                className="input w-full"
                placeholder="10012043001234"
                inputMode="numeric"
              />
              <p className="mt-1 text-xs text-neutral-400">
                Exactly 14 digits.
              </p>
            </div>
          </div>
        </fieldset>
        <button type="submit" disabled={busy} className="btn-cart">
          {busy ? "Saving…" : "Save profile"}
        </button>
      </form>
    </main>
  );
}
