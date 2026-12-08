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
  const [cart, setCart] = useState<Cart | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setCart(await api.getCart());
    } catch {
      setCart(null);
    }
  }, []);

  // Mirror the server cart whenever the signed-in customer changes.
  useEffect(() => {
    if (user?.role === "customer") {
      let cancelled = false;
      api
        .getCart()
        .then((c) => {
          if (!cancelled) setCart(c);
        })
        .catch(() => {
          if (!cancelled) setCart(null);
        });
      return () => {
        cancelled = true;
      };
    }
    setCart(null);
  }, [user]);

  const mutate = useCallback(
    async (productId: string, run: () => Promise<Cart>) => {
      setBusyId(productId);
      try {
        setCart(await run());
      } catch (e) {
        // Resync from the server so the UI never drifts from the truth.
        await refresh();
        throw e;
      } finally {
        setBusyId(null);
      }
    },
    [refresh]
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
          if (qty <= 0) return cart as Cart;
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

  const applyCart = useCallback((c: Cart) => setCart(c), []);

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
