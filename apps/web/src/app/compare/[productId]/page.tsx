"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import PriceRows from "@/components/PriceRows";
import ProductTile from "@/components/ProductTile";
import { api, type CompareProduct } from "@/lib/api";
import { inr } from "@/lib/format";

export default function CompareDetailPage() {
  const params = useParams<{ productId: string }>();
  const [product, setProduct] = useState<CompareProduct | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .compareProduct(params.productId)
      .then(setProduct)
      .catch((e: Error) => setError(e.message));
  }, [params.productId]);

  if (error) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <p className="alert-error">{error}</p>
        <Link href="/compare" className="mt-4 inline-block font-medium font-bold text-cart">
          ← Back to comparison
        </Link>
      </main>
    );
  }
  if (!product) {
    return <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">Loading…</main>;
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link href="/compare" className="text-sm font-medium font-bold text-cart">
        ← Back to comparison
      </Link>
      <div className="mt-4 flex flex-wrap items-start gap-5">
        <div className="w-36 shrink-0">
          <ProductTile
            name={product.name}
            quantityLabel={product.quantity_label}
            imageUrl={product.image_url}
            categorySlug={product.category_slug}
          />
        </div>
        <div className="min-w-52 flex-1">
          <h1 className="text-3xl font-bold tracking-tight">{product.name}</h1>
          <p className="mt-1 text-neutral-500">
            {[product.brand, product.quantity_label, product.category]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {product.lowest_price !== null && (
            <p className="mt-4 inline-flex items-baseline gap-2 rounded-xl bg-cart-soft px-4 py-2.5 ring-1 ring-cart/40 dark:bg-emerald-950/40 dark:ring-emerald-900">
              <span className="text-sm text-neutral-500">Best available price</span>
              <span className="text-2xl font-extrabold text-cart-deep dark:text-emerald-400">
                {inr(product.lowest_price)}
              </span>
            </p>
          )}
        </div>
      </div>
      <div className="card mt-6 p-5">
        <PriceRows prices={product.prices} />
      </div>
      <p className="mt-6 text-sm text-neutral-500">
        Prices are the latest stored snapshot per platform, each labelled
        with its fetch time and source. Blinkit and Zepto actively block
        automated scraping, so the demo runs on seeded snapshots plus a
        documented refresh pipeline — see <em>docs/SCRAPER_APPROACH.md</em>{" "}
        in the repo. If this product is sold on QuickKart, you can also{" "}
        <Link
          href={`/marketplace/${product.product_id}`}
          className="font-bold text-cart underline"
        >
          buy it in the marketplace
        </Link>
        .
      </p>
    </main>
  );
}
