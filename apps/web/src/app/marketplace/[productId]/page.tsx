"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import AddToCartButton from "@/components/AddToCartButton";
import PriceRows from "@/components/PriceRows";
import { api, type ProductDetail } from "@/lib/api";
import { inr } from "@/lib/format";

export default function MarketplaceDetailPage() {
  const params = useParams<{ productId: string }>();
  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [qty, setQty] = useState(1);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .productDetail(params.productId)
      .then(setProduct)
      .catch((e: Error) => setError(e.message));
  }, [params.productId]);

  if (error) {
    return (
      <main className="mx-auto max-w-3xl px-6 py-10">
        <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </p>
      </main>
    );
  }
  if (!product) {
    return <main className="mx-auto max-w-3xl px-6 py-10">Loading…</main>;
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <Link href="/marketplace" className="text-sm text-emerald-700">
        ← Back to marketplace
      </Link>
      <h1 className="mt-3 text-3xl font-bold">{product.name}</h1>
      <p className="mt-1 text-neutral-500">
        {[product.brand, product.quantity_label, product.category]
          .filter(Boolean)
          .join(" · ")}
      </p>
      {product.description && <p className="mt-3">{product.description}</p>}
      <p className="mt-2 text-sm text-neutral-500">
        Sold by {product.vendor_store}
      </p>

      <div className="mt-5 flex flex-wrap items-center gap-4">
        <span className="text-3xl font-bold">{inr(product.price)}</span>
        {product.mrp && Number(product.mrp) > Number(product.price ?? 0) && (
          <span className="text-lg text-neutral-400 line-through">
            {inr(product.mrp)}
          </span>
        )}
        <span
          className={product.in_stock ? "text-neutral-500" : "font-medium text-red-600"}
        >
          {product.in_stock ? "In stock" : "Out of stock"}
        </span>
      </div>

      <div className="mt-5 flex items-center gap-3">
        <label className="text-sm font-medium" htmlFor="qty">
          Qty
        </label>
        <input
          id="qty"
          type="number"
          min={1}
          max={99}
          value={qty}
          onChange={(e) =>
            setQty(Math.max(1, Math.min(99, Number(e.target.value) || 1)))
          }
          className="w-20 rounded-lg border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900"
        />
        <AddToCartButton
          productId={product.id}
          qty={qty}
          disabled={!product.in_stock}
        />
      </div>

      <section className="mt-10">
        <h2 className="text-xl font-semibold">Also compared at</h2>
        <p className="mt-1 text-sm text-neutral-500">
          The same product in the price-comparison module — one catalog,
          both modules.
        </p>
        <div className="mt-3 rounded-xl border border-neutral-200 p-5 dark:border-neutral-800">
          <PriceRows prices={product.prices} />
        </div>
        <Link
          href={`/compare/${product.id}`}
          className="mt-3 inline-block text-sm text-emerald-700 underline"
        >
          Open the full comparison
        </Link>
      </section>
    </main>
  );
}
