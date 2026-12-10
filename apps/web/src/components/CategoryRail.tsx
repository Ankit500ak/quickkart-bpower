"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { CheckIcon, GridIcon } from "@/components/icons";
import { api, type Category } from "@/lib/api";

/** Soft tint behind a tile whose photograph fails to load (the grid
 * icon stands in for "All", the category's initial for the rest). */
const FALLBACK_TINT =
  "bg-cart-soft text-cart-deep dark:bg-emerald-950 dark:text-emerald-300";

/**
 * Horizontally scrollable category rail — white image tiles like the
 * Blinkit/Zepto home aisles. Every seeded category ships a real
 * product photograph at /categories/<slug>.jpg (crops of the verified
 * packshots in /products, see docs/DATA_SOURCES.md; the "All" tile
 * uses a collage of them at /categories/all.jpg). The tile shows that
 * photo (falling back to the tinted initial only if the file fails), and
 * every label gets the same two-line height so the rail stays level
 * however long a category name is.
 *
 * The selected tile fills with the soft cart tint, takes a solid cart
 * ring and grows a small check badge, so the current aisle reads at a
 * glance; tiles lift on hover and press in on tap. The rail snaps per
 * tile, fades the edge that still has content behind it, and offers
 * prev/next buttons on wider screens. Two modes:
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
    "group w-[92px] shrink-0 snap-start rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cart focus-visible:ring-offset-2 focus-visible:ring-offset-[#f6f7f4] sm:w-[104px] dark:focus-visible:ring-offset-neutral-950";
  const box = (
    <>
      <span
        className={`relative block h-[76px] w-full overflow-hidden rounded-2xl shadow-sm ring-1 transition duration-200 motion-safe:group-hover:-translate-y-0.5 motion-safe:group-active:scale-[0.97] sm:h-[84px] ${
          active
            ? "bg-cart-soft shadow-md ring-2 ring-cart dark:bg-emerald-950"
            : "bg-white ring-black/5 group-hover:shadow-[0_10px_24px_-12px_rgba(28,42,18,0.4)] dark:bg-neutral-900 dark:ring-white/10"
        }`}
      >
        {imgOk ? (
          // Category tiles are local photographs shipped with the app.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={slug === "" ? "/categories/all.jpg" : `/categories/${slug}.jpg`}
            alt=""
            className="h-full w-full object-cover"
            loading="lazy"
            onError={() => setImgOk(false)}
          />
        ) : slug === "" ? (
          <span
            className={`flex h-full w-full items-center justify-center ${FALLBACK_TINT}`}
          >
            <GridIcon className="h-8 w-8" />
          </span>
        ) : (
          <span
            className={`flex h-full w-full items-center justify-center text-2xl font-black ${FALLBACK_TINT}`}
          >
            {name.charAt(0)}
          </span>
        )}
        {active && (
          <span
            aria-hidden
            className="absolute top-1.5 right-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-cart text-white shadow-md ring-2 ring-white dark:ring-neutral-900"
          >
            <CheckIcon className="h-3 w-3" />
          </span>
        )}
      </span>
      <span
        className={`mt-2 line-clamp-2 block h-9 w-full text-center text-xs leading-snug transition-colors ${
          active
            ? "font-bold text-cart-deep dark:text-emerald-300"
            : "font-medium text-neutral-600 dark:text-neutral-300"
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
      className={`${cls} cursor-pointer`}
      aria-pressed={active}
    >
      {box}
    </button>
  );
}

/** Placeholder tiles in the real tiles' exact footprint, so the rail
 * holds its height while categories load instead of popping in. */
function CategoryRailSkeleton() {
  return (
    <div
      aria-hidden
      className="-mx-4 flex gap-3 overflow-hidden px-4 py-2 sm:mx-0 sm:gap-4 sm:px-0"
    >
      {Array.from({ length: 6 }).map((_, i) => (
        <div key={i} className="w-[92px] shrink-0 sm:w-[104px]">
          <div className="h-[76px] w-full animate-pulse rounded-2xl bg-neutral-200 sm:h-[84px] dark:bg-neutral-800" />
          <div className="mx-auto mt-2 h-9 w-4/5 animate-pulse rounded bg-neutral-200 dark:bg-neutral-800" />
        </div>
      ))}
    </div>
  );
}

function RailScrollButton({
  direction,
  enabled,
  onClick,
}: {
  direction: "prev" | "next";
  enabled: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!enabled}
      aria-label={
        direction === "prev" ? "Previous categories" : "Next categories"
      }
      className={`absolute top-[50px] z-20 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-white text-ink shadow-md ring-1 ring-black/10 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cart md:flex dark:bg-neutral-900 dark:text-neutral-100 dark:ring-white/15 ${
        direction === "prev" ? "left-1" : "right-1"
      } ${
        enabled
          ? "cursor-pointer hover:scale-105 hover:shadow-lg"
          : "pointer-events-none opacity-0"
      }`}
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={2.5}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-5 w-5"
        aria-hidden
      >
        {direction === "prev" ? (
          <path d="M15 18l-6-6 6-6" />
        ) : (
          <path d="M9 6l6 6-6 6" />
        )}
      </svg>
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
  const [loaded, setLoaded] = useState(false);
  const [canPrev, setCanPrev] = useState(false);
  const [canNext, setCanNext] = useState(false);
  const railRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .categories()
      .then(setCategories)
      .catch(() => setCategories([]))
      .finally(() => setLoaded(true));
  }, []);

  // Track which edges still hide content, for the fade mask and the
  // prev/next buttons. Recomputed on scroll, on resize and whenever
  // the tile set changes (load, filter-mode re-render).
  useEffect(() => {
    const el = railRef.current;
    if (!el) return;
    const update = () => {
      setCanPrev(el.scrollLeft > 4);
      setCanNext(el.scrollLeft < el.scrollWidth - el.clientWidth - 4);
    };
    update();
    el.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      el.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [loaded, categories]);

  if (!loaded) return <CategoryRailSkeleton />;
  if (categories.length === 0) return null;

  const scrollByPage = (direction: "prev" | "next") => {
    const el = railRef.current;
    if (!el) return;
    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    el.scrollBy({
      left: (direction === "prev" ? -1 : 1) * el.clientWidth * 0.8,
      behavior: reduceMotion ? "auto" : "smooth",
    });
  };

  // Fade only the edge(s) that still have tiles behind them.
  const fade = (side: "left" | "right") =>
    side === "left"
      ? "linear-gradient(to right, transparent, black 32px, black 100%)"
      : "linear-gradient(to right, black, black calc(100% - 32px), transparent)";
  const mask =
    canPrev && canNext
      ? "linear-gradient(to right, transparent, black 32px, black calc(100% - 32px), transparent)"
      : canPrev
        ? fade("left")
        : canNext
          ? fade("right")
          : undefined;

  return (
    <div className="relative">
      <div
        ref={railRef}
        style={
          mask
            ? { maskImage: mask, WebkitMaskImage: mask }
            : undefined
        }
        className="no-scrollbar -mx-4 flex snap-x snap-proximity gap-3 overflow-x-auto px-4 py-2 sm:mx-0 sm:gap-4 sm:px-0"
      >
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
      <RailScrollButton
        direction="prev"
        enabled={canPrev}
        onClick={() => scrollByPage("prev")}
      />
      <RailScrollButton
        direction="next"
        enabled={canNext}
        onClick={() => scrollByPage("next")}
      />
    </div>
  );
}
