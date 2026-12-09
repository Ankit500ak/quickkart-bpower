"use client";

import { api } from "@/lib/api";

/**
 * Shared favourites state for product cards: the signed-in customer's
 * favourite product ids, fetched once and cached at module level so a
 * grid of cards makes one request, not one per card. Logged-out
 * visitors and non-customer roles get an empty set and the heart
 * falls back to a purely local toggle.
 */
let cache: Promise<Set<string>> | null = null;
const listeners = new Set<() => void>();

function load(): Promise<Set<string>> {
  if (!cache) {
    cache = api
      .favourites()
      .then((rows) => new Set(rows.map((p) => p.id)))
      .catch(() => new Set<string>());
  }
  return cache;
}

export async function favouriteIds(): Promise<Set<string>> {
  return load();
}

export async function toggleFavourite(
  productId: string,
  currently: boolean
): Promise<boolean> {
  const ids = await load();
  if (currently) {
    await api.removeFavourite(productId);
    ids.delete(productId);
  } else {
    await api.addFavourite(productId);
    ids.add(productId);
  }
  listeners.forEach((fn) => fn());
  return ids.has(productId);
}

export function onFavouritesChange(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
