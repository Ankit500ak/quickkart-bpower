"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";

const inputCls = "input w-full";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"customer" | "vendor">("customer");
  const [storeName, setStoreName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = await register({
        name,
        email,
        password,
        role,
        store_name: role === "vendor" ? storeName : undefined,
      });
      router.push(user.role === "vendor" ? "/vendor/products" : "/marketplace");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-14 sm:px-6">
      <div className="card overflow-hidden p-0">
        <div className="flex items-center gap-2.5 bg-brand px-6 py-4">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-cart text-lg font-black text-white italic shadow-sm">
            Q
          </span>
          <span className="text-lg font-black tracking-tight text-ink italic">
            QuickKart
          </span>
        </div>
        <div className="p-6 sm:p-8">
        <h1 className="text-2xl font-extrabold tracking-tight">Create an account</h1>
        <p className="mt-2 text-sm text-neutral-500">
          Vendor accounts start as <strong>pending</strong> — an admin must
          approve the store before its products can be sold. That gate is
          enforced by the API, not just hidden in the UI.
        </p>
        <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <div>
          <label className="label" htmlFor="name">
            Full name
          </label>
          <input
            id="name"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className={inputCls}
          />
        </div>
        <div>
          <label className="label" htmlFor="email">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={inputCls}
          />
        </div>
        <div>
          <label className="label" htmlFor="password">
            Password (min 6 characters)
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={inputCls}
          />
        </div>
        <div>
          <label className="label" htmlFor="role">
            Account type
          </label>
          <select
            id="role"
            value={role}
            onChange={(e) => setRole(e.target.value as typeof role)}
            className={inputCls}
          >
            <option value="customer">Customer — buy products</option>
            <option value="vendor">Vendor — sell products</option>
          </select>
        </div>
        {role === "vendor" && (
          <div>
            <label className="label" htmlFor="store">
              Store name
            </label>
            <input
              id="store"
              required
              value={storeName}
              onChange={(e) => setStoreName(e.target.value)}
              className={inputCls}
            />
          </div>
        )}
        {error && (
          <p className="alert-error">{error}</p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="btn-primary w-full"
        >
          {busy ? "Creating…" : "Create account"}
        </button>
        </form>
        <p className="mt-4 text-sm text-neutral-500">
          Already registered?{" "}
          <Link href="/login" className="font-bold text-cart underline">
            Log in
          </Link>
        </p>
        </div>
      </div>
    </main>
  );
}
