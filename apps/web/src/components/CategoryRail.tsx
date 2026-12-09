"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { GridIcon } from "@/components/icons";
import { api, type Category } from "@/lib/api";

/** Soft tint behind the "All" tile and behind a category whose
 * illustration fails to load (the letter then stands in for the art). */
const FALLBACK_TINT =
  "bg-cart-soft text-cart-deep dark:bg-emerald-950 dark:text-emerald-300";

/**
 * Horizontally scrollable category rail — white image tiles like the
 * Blinkit/Zepto home aisles. Every seeded category ships an
 * illustration at /categories/<slug>.svg; the tile shows that artwork
 * (falling back to the tinted initial only if the file fails), and
 * every label gets the same two-line height so the rail stays level
 * however long a category name is. Two modes:
 *  - link mode (`linkBase` set): tiles navigate, e.g. from the home page
 *    to /marketplace?category=<slug>.
 *  - filter mode (`onSelect` set): tiles filter the grid on this page.
 */
function CategoryTile({
  slug,
  name,
  active,
  href,
  onSelect,
}: {
  slug: string;
  name: string;
  active: boolean;
  href?: string;
  onSelect?: () => void;
}) {
  const [imgOk, setImgOk] = useState(true);
  const cls =
    "group flex w-[92px] shrink-0 flex-col items-center gap-2 sm:w-[104px]";
  const box = (
    <>
      <span
        className={`flex h-[76px] w-full items-center justify-center overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-black/5 transition group-hover:shadow-md sm:h-[84px] dark:bg-neutral-900 dark:ring-white/10 ${
          active ? "ring-2 ring-cart ring-offset-1 ring-offset-[#f6f7f4] dark:ring-offset-neutral-950" : ""
        }`}
      >
        {slug === "" ? (
          <span
            className={`flex h-full w-full items-center justify-center ${FALLBACK_TINT}`}
          >
            <GridIcon className="h-8 w-8" />
          </span>
        ) : imgOk ? (
          // Category illustrations are local SVGs shipped with the app.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={`/categories/${slug}.svg`}
            alt=""
            className="h-full w-full object-cover"
            loading="lazy"
            onError={() => setImgOk(false)}
          />
        ) : (
          <span
            className={`flex h-full w-full items-center justify-center text-2xl font-black ${FALLBACK_TINT}`}
          >
            {name.charAt(0)}
          </span>
        )}
      </span>
      <span
        className={`line-clamp-2 h-9 w-full text-center text-xs leading-snug font-medium ${
          active
            ? "font-bold text-cart-deep dark:text-emerald-300"
            : "text-neutral-600 dark:text-neutral-300"
        }`}
      >
        {name}
      </span>
    </>
  );
  if (href !== undefined) {
    return (
      <Link href={href} className={cls} aria-current={active || undefined}>
        {box}
      </Link>
    );
  }
  return (
    <button
      type="button"
      onClick={onSelect}
      className={cls}
      aria-pressed={active}
    >
      {box}
    </button>
  );
}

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

  return (
    <div className="no-scrollbar -mx-4 flex gap-3 overflow-x-auto px-4 pt-0.5 pb-1 sm:mx-0 sm:gap-4 sm:px-0">
      <CategoryTile
        slug=""
        name="All"
        active={active === ""}
        href={linkBase ? linkBase : undefined}
        onSelect={onSelect ? () => onSelect("") : undefined}
      />
      {categories.map((c) => (
        <CategoryTile
          key={c.slug}
          slug={c.slug}
          name={c.name}
          active={active === c.slug}
          href={linkBase ? `${linkBase}?category=${c.slug}` : undefined}
          onSelect={onSelect ? () => onSelect(c.slug) : undefined}
        />
      ))}
    </div>
  );
}
