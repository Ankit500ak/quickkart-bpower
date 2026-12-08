"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { GridIcon } from "@/components/icons";
import { api, type Category } from "@/lib/api";

/** Fixed tile tints per seeded category slug (soft, grocery-aisle feel). */
const TINTS: Record<string, string> = {
  "dairy-eggs": "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  "staples-grains": "bg-orange-100 text-orange-700 dark:bg-orange-950 dark:text-orange-300",
  "oils-ghee": "bg-lime-100 text-lime-700 dark:bg-lime-950 dark:text-lime-300",
  "fresh-produce": "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  "snacks-instant": "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
};
const FALLBACK_TINT =
  "bg-sky-100 text-sky-700 dark:bg-sky-950 dark:text-sky-300";

/**
 * Horizontally scrollable category rail — round-tinted tiles like the
 * Blinkit/Zepto home aisles. Two modes:
 *  - link mode (`linkBase` set): tiles navigate, e.g. from the home page
 *    to /marketplace?category=<slug>.
 *  - filter mode (`onSelect` set): tiles filter the grid on this page.
 */
export default function CategoryRail({
  active = "",
  onSelect,
  linkBase,
}: {
  active?: string;
  onSelect?: (slug: string) => void;
  linkBase?: "/marketplace" | "/compare";
}) {
  const [categories, setCategories] = useState<Category[]>([]);

  useEffect(() => {
    api.categories().then(setCategories).catch(() => setCategories([]));
  }, []);

  if (categories.length === 0) return null;

  const tile = (slug: string, name: string, inner: React.ReactNode) => {
    const isActive = active === slug;
    const cls = "group flex w-[76px] shrink-0 flex-col items-center gap-1.5";
    const box = (
      <>
        <span
          className={`flex h-16 w-16 items-center justify-center rounded-2xl text-2xl font-black shadow-sm transition group-hover:shadow-md ${
            slug === ""
              ? "bg-neutral-100 text-neutral-500 dark:bg-neutral-800 dark:text-neutral-300"
              : (TINTS[slug] ?? FALLBACK_TINT)
          } ${isActive ? "ring-2 ring-cart ring-offset-2 ring-offset-white dark:ring-offset-neutral-900" : ""}`}
        >
          {inner}
        </span>
        <span
          className={`text-center text-xs leading-tight font-medium ${
            isActive
              ? "font-bold text-cart-deep dark:text-emerald-300"
              : "text-neutral-600 dark:text-neutral-300"
          }`}
        >
          {name}
        </span>
      </>
    );
    if (linkBase) {
      return (
        <Link
          key={slug || "all"}
          href={slug ? `${linkBase}?category=${slug}` : linkBase}
          className={cls}
        >
          {box}
        </Link>
      );
    }
    return (
      <button
        key={slug || "all"}
        type="button"
        onClick={() => onSelect?.(slug)}
        className={cls}
        aria-pressed={isActive}
      >
        {box}
      </button>
    );
  };

  return (
    <div className="no-scrollbar -mx-4 flex gap-3 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0">
      {tile("", "All", <GridIcon className="h-7 w-7" />)}
      {categories.map((c) => tile(c.slug, c.name, c.name.charAt(0)))}
    </div>
  );
}
