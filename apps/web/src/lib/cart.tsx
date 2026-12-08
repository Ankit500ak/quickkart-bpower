"use client";

/**
 * Live cart state shared by the header cart button, the product-card
 * ADD steppers and the cart/checkout pages. The cart itself lives on
 * the server (one per customer); this context mirrors it and funnels
 * every mutation through the API so all surfaces stay in sync.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { api, type Cart } from "./api";
import { useAuth } from "./auth";

interface CartState {
  cart: Cart | null;
  count: number;
  total: Cart["total"];
  busyId: string | null;
  qtyOf: (productId: string) => number;
  add: (productId: string, qty?: number) => Promise<void>;
  setQty: (productId: string, qty: number) => Promise<void>;
  refresh: () => Promise<void>;
  applyCart: (cart: Cart) => void;
}

const CartContext = createContext<CartState | null>(null);

export function CartProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  // The mirrored cart is tagged with its owner's id; anything that does
  // not belong to the currently signed-in customer is never exposed.
  const [entry, setEntry] = useState<{ userId: string; cart: Cart } | null>(
    null
  );
  const [busyId, setBusyId] = useState<string | null>(null);

  const cart =
    user?.role === "customer" && entry?.userId === user.id ? entry.cart : null;

  const store = useCallback(
    (c: Cart) => {
      if (user?.role === "customer") setEntry({ userId: user.id, cart: c });
    },
    [user]
  );

  const refresh = useCallback(async () => {
    if (user?.role !== "customer") return;
    try {
      const c = await api.getCart();
      setEntry({ userId: user.id, cart: c });
    } catch {
      setEntry(null);
    }
  }, [user]);

  // Mirror the server cart whenever the signed-in customer changes.
  useEffect(() => {
    if (user?.role !== "customer") return;
    let cancelled = false;
    api
      .getCart()
      .then((c) => {
        if (!cancelled) setEntry({ userId: user.id, cart: c });
      })
      .catch(() => {
        if (!cancelled) setEntry(null);
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  const mutate = useCallback(
    async (productId: string, run: () => Promise<Cart>) => {
      setBusyId(productId);
      try {
        store(await run());
      } catch (e) {
        // Resync from the server so the UI never drifts from the truth.
        await refresh();
        throw e;
      } finally {
        setBusyId(null);
      }
    },
    [refresh, store]
  );

  const add = useCallback(
    (productId: string, qty = 1) =>
      mutate(productId, () => api.addToCart(productId, qty)),
    [mutate]
  );

  const setQty = useCallback(
    (productId: string, qty: number) =>
      mutate(productId, async () => {
        const item = cart?.items.find((i) => i.product_id === productId);
        if (!item) {
          if (qty <= 0) return api.getCart();
          return api.addToCart(productId, qty);
        }
        if (qty <= 0) return api.removeCartItem(item.id);
        return api.updateCartItem(item.id, qty);
      }),
    [mutate, cart]
  );

  const qtyOf = useCallback(
    (productId: string) =>
      cart?.items.find((i) => i.product_id === productId)?.qty ?? 0,
    [cart]
  );

  const applyCart = useCallback((c: Cart) => store(c), [store]);

  const count = cart?.items.reduce((n, i) => n + i.qty, 0) ?? 0;

  return (
    <CartContext.Provider
      value={{
        cart,
        count,
        total: cart?.total ?? 0,
        busyId,
        qtyOf,
        add,
        setQty,
        refresh,
        applyCart,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart(): CartState {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used inside <CartProvider>");
  return ctx;
}
