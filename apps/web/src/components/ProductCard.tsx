"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AddStepper from "@/components/AddStepper";
import ProductTile from "@/components/ProductTile";
import { HeartIcon, StoreIcon } from "@/components/icons";
import type { Product } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  favouriteIds,
  onFavouritesChange,
  toggleFavourite,
} from "@/lib/favourites";
import { inr } from "@/lib/format";

/**
 * Blinkit-density / Myntra-polish product card: tinted image area,
 * green discount badge, wishlist heart (local toggle only), 2-line
 * name, pack size, vendor line, bold price + struck MRP, and the
 * ADD → stepper control wired to the real cart.
 */
export default function ProductCard({
  product: p,
  reason,
}: {
  product: Product;
  /** Why the recommendation engine picked this product (shown muted
   * under the card details when rendered in a recommendations rail). */
  reason?: string;
}) {
  const { user } = useAuth();
  const isCustomer = user?.role === "customer";
  const [liked, setLiked] = useState(false);
  // For a signed-in customer the heart is the server-side favourites
  // list (persisted per account); for everyone else it stays a local
  // visual toggle, as before.
  useEffect(() => {
    if (!isCustomer) return;
    let alive = true;
    const sync = () => {
      favouriteIds().then((ids) => {
        if (alive) setLiked(ids.has(p.id));
      });
    };
    sync();
    const off = onFavouritesChange(sync);
    return () => {
      alive = false;
      off();
    };
  }, [isCustomer, p.id]);

  async function onHeart() {
    if (!isCustomer) {
      setLiked((v) => !v);
      return;
    }
    try {
      setLiked(await toggleFavourite(p.id, liked));
    } catch {
      /* the API rejected it — leave the heart as it was */
    }
  }

  const out = !p.in_stock;
  const discount =
    p.mrp && p.price && Number(p.mrp) > Number(p.price)
      ? Math.round((1 - Number(p.price) / Number(p.mrp)) * 100)
      : 0;

  return (
    <article className="relative flex flex-col rounded-2xl border border-neutral-200 bg-white p-3 shadow-[0_1px_2px_rgba(0,0,0,0.04)] transition duration-200 hover:shadow-[0_12px_36px_rgba(0,0,0,0.10)] dark:border-neutral-800 dark:bg-neutral-900">
      <div className="relative">
        <Link
          href={`/marketplace/${p.id}`}
          className="block rounded-xl bg-[#faf8f1] p-2.5 dark:bg-neutral-800/60"
        >
          <div className={out ? "opacity-50 grayscale-[0.4]" : ""}>
            <ProductTile
              name={p.name}
              quantityLabel={p.quantity_label}
              imageUrl={p.image_url}
              categorySlug={p.category_slug}
              size="card"
            />
          </div>
        </Link>
        {out ? (
          <span className="absolute top-2 left-0 rounded-r-md bg-red-600 px-1.5 py-0.5 text-[11px] font-extrabold text-white uppercase shadow-sm">
            Out of stock
          </span>
        ) : (
          discount > 0 && (
            <span className="absolute top-2 left-0 rounded-r-md bg-cart px-1.5 py-0.5 text-[11px] font-extrabold text-white uppercase shadow-sm">
              {discount}% off
            </span>
          )
        )}
        <button
          type="button"
          onClick={onHeart}
          aria-pressed={liked}
          aria-label={liked ? "Remove from wishlist" : "Add to wishlist"}
          className="absolute top-2 right-2 flex h-8 w-8 items-center justify-center rounded-full bg-white shadow-md transition hover:scale-105 dark:bg-neutral-900"
        >
          <HeartIcon
            filled={liked}
            className={`h-[18px] w-[18px] ${liked ? "text-rose-600" : "text-neutral-500"}`}
          />
        </button>
      </div>

      <Link href={`/marketplace/${p.id}`} className="mt-3 block">
        <h3 className="line-clamp-2 min-h-10 text-[15px] leading-snug font-medium text-neutral-800 dark:text-neutral-100">
          {p.name}
        </h3>
      </Link>
      <p className="mt-0.5 text-xs text-neutral-500">
        {p.quantity_label}
        {p.brand ? ` · ${p.brand}` : ""}
      </p>
      {p.vendor_store && (
        <p className="mt-1 flex items-center gap-1 text-xs text-neutral-400">
          <StoreIcon className="h-3.5 w-3.5" />
          {p.vendor_store}
        </p>
      )}
      {reason && (
        <p className="mt-1.5 text-xs leading-snug text-neutral-400 italic">
          {reason}
        </p>
      )}

      <div className="mt-auto flex items-end justify-between gap-2 pt-3">
        <div className="leading-tight">
          <span className="block text-[15px] font-bold text-neutral-900 dark:text-neutral-50">
            {inr(p.price)}
          </span>
          {p.mrp && Number(p.mrp) > Number(p.price ?? 0) && (
            <span className="block text-xs text-neutral-400 line-through">
              {inr(p.mrp)}
            </span>
          )}
        </div>
        <AddStepper productId={p.id} inStock={!out} />
      </div>
    </article>
  );
}
