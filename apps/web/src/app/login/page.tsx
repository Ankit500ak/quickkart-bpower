"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";

const inputCls = "input w-full";

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}

function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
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
      // Protected pages bounce anonymous visitors here with ?next= —
      // send them back where they were headed (same-origin paths only).
      const next = searchParams.get("next");
      router.push(
        next && next.startsWith("/") && !next.startsWith("//")
          ? next
          : user.role === "vendor"
            ? "/vendor/products"
            : user.role === "admin"
              ? "/admin"
              : "/marketplace"
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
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
        <h1 className="text-2xl font-extrabold tracking-tight">Log in</h1>
        <p className="mt-2 text-sm text-neutral-500">
          Demo accounts use the password <code>demo1234</code> — e.g.{" "}
          <code>customer@demo.in</code>, <code>vendor@demo.in</code>,{" "}
          <code>rider@demo.in</code> (delivery partner) or{" "}
          <code>admin@demo.in</code>.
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
          <Link href="/register" className="font-bold text-cart underline">
            Create an account
          </Link>
        </p>
        </div>
      </div>
    </main>
  );
}
