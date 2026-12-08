"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import PriceRows from "@/components/PriceRows";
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
      <main className="mx-auto max-w-3xl px-6 py-10">
        <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
        <Link href="/compare" className="mt-4 inline-block text-emerald-700">
          ← Back to comparison
        </Link>
      </main>
    );
  }
  if (!product) {
    return <main className="mx-auto max-w-3xl px-6 py-10">Loading…</main>;
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <Link href="/compare" className="text-sm text-emerald-700">
        ← Back to comparison
      </Link>
      <h1 className="mt-3 text-3xl font-bold">{product.name}</h1>
      <p className="mt-1 text-neutral-500">
        {[product.brand, product.quantity_label, product.category]
          .filter(Boolean)
          .join(" · ")}
      </p>
      {product.lowest_price !== null && (
        <p className="mt-4 text-lg">
          Best available price:{" "}
          <span className="font-bold text-emerald-700">
            {inr(product.lowest_price)}
          </span>
        </p>
      )}
      <div className="mt-6 rounded-xl border border-neutral-200 p-5 dark:border-neutral-800">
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
          className="text-emerald-700 underline"
        >
          buy it in the marketplace
        </Link>
        .
      </p>
    </main>
  );
}
