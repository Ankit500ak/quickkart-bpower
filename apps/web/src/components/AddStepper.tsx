"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiRequestError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useCart } from "@/lib/cart";

/**
 * The iconic quick-commerce ADD control: a green-outlined "ADD" button
 * that turns into a filled − qty + stepper once the product is in the
 * cart. Wired to the real cart API through the cart context, so the
 * header cart button updates in the same tick.
 */
export default function AddStepper({
  productId,
  inStock = true,
}: {
  productId: string;
  inStock?: boolean;
}) {
  const { user } = useAuth();
  const cart = useCart();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  const qty = cart.qtyOf(productId);
  const busy = cart.busyId === productId;

  function gate(): boolean {
    if (!user) {
      router.push("/login");
      return false;
    }
    if (user.role !== "customer") {
      setError("Use a customer account to buy");
      return false;
    }
    return true;
  }

  async function run(fn: () => Promise<void>) {
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(
        e instanceof ApiRequestError ? e.message : "Could not update cart"
      );
    }
  }

  if (!inStock) {
    return (
      <button type="button" disabled className="btn-add">
        Add
      </button>
    );
  }

  return (
    <span className="relative inline-flex flex-col items-end">
      {qty === 0 ? (
        <button
          type="button"
          disabled={busy}
          onClick={() => gate() && run(() => cart.add(productId, 1))}
          className="btn-add"
          aria-label="Add to cart"
        >
          {busy ? "…" : "ADD"}
        </button>
      ) : (
        <span className="stepper" role="group" aria-label="Cart quantity">
          <button
            type="button"
            disabled={busy}
            onClick={() => run(() => cart.setQty(productId, qty - 1))}
            aria-label="Decrease quantity"
          >
            −
          </button>
          <span className="min-w-6 text-center text-sm font-extrabold">
            {qty}
          </span>
          <button
            type="button"
            disabled={busy}
            onClick={() => run(() => cart.setQty(productId, qty + 1))}
            aria-label="Increase quantity"
          >
            +
          </button>
        </span>
      )}
      {error && (
        <span className="absolute top-full right-0 mt-1 w-36 text-right text-[11px] leading-tight text-red-600">
          {error}
        </span>
      )}
    </span>
  );
}
