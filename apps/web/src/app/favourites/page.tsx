"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import ProductCard from "@/components/ProductCard";
import { api, type Product } from "@/lib/api";
import { useRequireRole } from "@/lib/auth";

export default function FavouritesPage() {
  const { user, loading } = useRequireRole();
  const [items, setItems] = useState<Product[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.role === "customer") {
      api
        .favourites()
        .then(setItems)
        .catch((e: Error) => setError(e.message));
    }
  }, [user]);

  if (loading)
    return <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">Loading…</main>;
  if (!user) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "customer") {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Favourites</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          Please{" "}
          <Link href="/login" className="font-bold text-cart underline">
            log in as a customer
          </Link>{" "}
          to see your favourites.
        </p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Favourites</h1>
      <p className="mt-2 text-sm text-neutral-500">
        Saved on your account — tap the heart on any product to add or
        remove it.
      </p>
      {error && <p className="alert-error mt-4">{error}</p>}
      {items === null ? (
        <p className="mt-6 text-neutral-500">Loading favourites…</p>
      ) : items.length === 0 ? (
        <p className="mt-6 text-neutral-500">
          Nothing saved yet.{" "}
          <Link href="/marketplace" className="font-bold text-cart underline">
            Browse the marketplace
          </Link>
        </p>
      ) : (
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {items.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </main>
  );
}
