"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import AddToCartButton from "@/components/AddToCartButton";
import PriceRows from "@/components/PriceRows";
import ProductTile from "@/components/ProductTile";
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
      <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <p className="alert-error">{error}</p>
      </main>
    );
  }
  if (!product) {
    return <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">Loading…</main>;
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <Link href="/marketplace" className="text-sm font-medium font-bold text-cart">
        ← Back to marketplace
      </Link>
      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <ProductTile
          name={product.name}
          quantityLabel={product.quantity_label}
          imageUrl={product.image_url}
          categorySlug={product.category_slug}
          size="lg"
        />
        <div className="card flex flex-col p-6">
          <h1 className="text-3xl font-bold tracking-tight">{product.name}</h1>
          <p className="mt-1 text-neutral-500">
            {[product.brand, product.quantity_label, product.category]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {product.description && (
            <p className="mt-3 text-neutral-700 dark:text-neutral-300">
              {product.description}
            </p>
          )}
          <p className="mt-3">
            <span className="pill pill-neutral">
              Sold by {product.vendor_store}
            </span>
          </p>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <span className="text-3xl font-bold">{inr(product.price)}</span>
            {product.mrp && Number(product.mrp) > Number(product.price ?? 0) && (
              <span className="text-lg text-neutral-400 line-through">
                {inr(product.mrp)}
              </span>
            )}
            {product.in_stock ? (
              <span className="pill pill-green">In stock</span>
            ) : (
              <span className="pill pill-red">Out of stock</span>
            )}
          </div>

          <div className="mt-6 flex flex-wrap items-end gap-3">
            <div>
              <label className="label" htmlFor="qty">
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
                className="input w-20"
              />
            </div>
            <AddToCartButton
              productId={product.id}
              qty={qty}
              disabled={!product.in_stock}
            />
          </div>
        </div>
      </div>

      <section className="mt-10">
        <h2 className="text-xl font-semibold">Also compared at</h2>
        <p className="mt-1 text-sm text-neutral-500">
          The same product in the price-comparison module — one catalog,
          both modules.
        </p>
        <div className="card mt-3 p-5">
          <PriceRows prices={product.prices} />
        </div>
        <Link
          href={`/compare/${product.id}`}
          className="mt-3 inline-block text-sm font-medium font-bold text-cart underline"
        >
          Open the full comparison
        </Link>
      </section>
    </main>
  );
}
