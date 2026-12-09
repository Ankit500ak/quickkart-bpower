"use client";

/**
 * Product visual, with a three-step fallback chain so a card never
 * shows a broken image:
 *  1. the product's image (a platform listing image captured by the
 *     collector, or the locally shipped pack illustration for
 *     snapshot-tier products);
 *  2. the category illustration in /categories/<slug>.svg, shipped
 *     with the web app;
 *  3. the coloured initial tile (deterministic per-name colour).
 */
import { useState } from "react";

const PALETTES = [
  "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  "bg-sky-100 text-sky-700 dark:bg-sky-950 dark:text-sky-300",
  "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  "bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300",
  "bg-teal-100 text-teal-700 dark:bg-teal-950 dark:text-teal-300",
];

export default function ProductTile({
  name,
  quantityLabel,
  size = "md",
  imageUrl,
  categorySlug,
}: {
  name: string;
  quantityLabel?: string | null;
  size?: "sm" | "md" | "lg" | "card";
  imageUrl?: string | null;
  categorySlug?: string | null;
}) {
  // Fallback stage: 0 = product image, 1 = category illustration,
  // 2 = initial tile.
  const [stage, setStage] = useState(0);
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
  const palette = PALETTES[hash % PALETTES.length];
  const dims =
    size === "lg"
      ? "h-56 text-7xl"
      : size === "sm"
        ? "h-14 w-14 shrink-0 rounded-lg text-xl"
        : size === "card"
          ? "h-32 text-4xl"
          : "h-36 text-5xl";
  const src =
    stage === 0
      ? imageUrl
      : stage === 1 && categorySlug
        ? `/categories/${categorySlug}.svg`
        : null;
  if (src) {
    return (
      <div
        className={`flex items-center justify-center overflow-hidden rounded-xl bg-white ring-1 ring-neutral-100 dark:bg-neutral-900 dark:ring-neutral-800 ${dims}`}
      >
        {/* Remote catalog images come from platform CDNs; next/image
            would need every host allow-listed, so a plain img with a
            tile fallback is the pragmatic choice here. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={src}
          alt={name}
          className="h-full w-full object-contain"
          onError={() => setStage((s) => s + 1)}
        />
      </div>
    );
  }
  return (
    <div
      aria-hidden
      className={`flex flex-col items-center justify-center gap-1 rounded-xl font-bold ${palette} ${dims}`}
    >
      <span>{name.trim().charAt(0).toUpperCase() || "?"}</span>
      {size !== "sm" && quantityLabel && (
        <span className="text-xs font-medium opacity-70">{quantityLabel}</span>
      )}
    </div>
  );
}
