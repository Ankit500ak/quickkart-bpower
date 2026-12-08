"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { CartIcon } from "@/components/icons";
import { api, ApiRequestError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useCart } from "@/lib/cart";

/**
 * Full-width add-to-cart action for the product detail page (the cards
 * use AddStepper instead). On success it refreshes the shared cart
 * context so the header cart button updates immediately.
 */
export default function AddToCartButton({
  productId,
  qty = 1,
  disabled = false,
  label = "Add to cart",
}: {
  productId: string;
  qty?: number;
  disabled?: boolean;
  label?: string;
}) {
  const { user } = useAuth();
  const cart = useCart();
  const router = useRouter();
  const [state, setState] = useState<"idle" | "busy" | "done" | "error">(
    "idle"
  );
  const [message, setMessage] = useState<string | null>(null);

  async function onClick() {
    if (!user) {
      router.push("/login");
      return;
    }
    if (user.role !== "customer") {
      setState("error");
      setMessage("Only customer accounts can buy. Log in as a customer.");
      return;
    }
    setState("busy");
    setMessage(null);
    try {
      await api.addToCart(productId, qty);
      await cart.refresh();
      setState("done");
      setMessage("Added — view cart");
    } catch (e) {
      setState("error");
      setMessage(
        e instanceof ApiRequestError ? e.message : "Could not add to cart"
      );
    }
  }

  return (
    <span className="inline-flex items-center gap-2">
      <button
        onClick={onClick}
        disabled={disabled || state === "busy"}
        className="btn-cart px-6 py-2.5"
      >
        <CartIcon className="h-4.5 w-4.5" />
        {state === "busy" ? "Adding…" : label}
      </button>
      {message &&
        (state === "done" ? (
          <button
            onClick={() => router.push("/cart")}
            className="text-sm font-bold text-cart underline"
          >
            {message}
          </button>
        ) : (
          <span className="text-sm text-red-600">{message}</span>
        ))}
    </span>
  );
}
