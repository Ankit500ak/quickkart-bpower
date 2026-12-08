"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiRequestError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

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
        className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {state === "busy" ? "Adding…" : label}
      </button>
      {message &&
        (state === "done" ? (
          <button
            onClick={() => router.push("/cart")}
            className="text-sm font-medium text-emerald-700 underline"
          >
            {message}
          </button>
        ) : (
          <span className="text-sm text-red-600">{message}</span>
        ))}
    </span>
  );
}
