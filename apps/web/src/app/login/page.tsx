"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";

const inputCls = "input w-full";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = await login(email, password);
      router.push(
        user.role === "vendor"
          ? "/vendor/products"
          : user.role === "admin"
            ? "/"
            : "/marketplace"
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-14 sm:px-6">
      <div className="card p-6 sm:p-8">
        <h1 className="text-3xl font-bold tracking-tight">Log in</h1>
        <p className="mt-2 text-sm text-neutral-500">
          Demo accounts use the password <code>demo1234</code> — e.g.{" "}
          <code>customer@demo.in</code> or <code>vendor@demo.in</code>.
        </p>
        <form onSubmit={onSubmit} className="mt-6 space-y-4">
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
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={inputCls}
          />
        </div>
        {error && (
          <p className="alert-error">{error}</p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="btn-primary w-full"
        >
          {busy ? "Logging in…" : "Log in"}
        </button>
        </form>
        <p className="mt-4 text-sm text-neutral-500">
          New here?{" "}
          <Link href="/register" className="font-medium text-emerald-700 underline">
            Create an account
          </Link>
        </p>
      </div>
    </main>
  );
}
