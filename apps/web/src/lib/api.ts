/**
 * Typed API client for the QuickKart Compare API.
 * Attaches the JWT from localStorage when present. (Known trade-off:
 * localStorage tokens are XSS-exposed; acceptable for this demo scope and
 * called out in docs/EXPLANATION.md.)
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface ApiError {
  code: string;
  message: string;
}

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("qk_token");
}

export function setToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem("qk_token", token);
  else window.localStorage.removeItem("qk_token");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const resp = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    const detail = (body?.detail ?? {}) as Partial<ApiError>;
    throw new Error(detail.message ?? `Request failed (${resp.status})`);
  }
  return (await resp.json()) as T;
}

export interface PriceOut {
  platform: string;
  platform_is_external: boolean;
  price: string;
  mrp: string | null;
  discount_pct: string | null;
  in_stock: boolean;
  source: string;
  fetched_at: string;
  is_lowest: boolean;
}

export interface CompareProduct {
  product_id: string;
  name: string;
  brand: string | null;
  image_url: string | null;
  quantity_label: string;
  category: string | null;
  prices: PriceOut[];
  lowest_price: string | null;
}

export const api = {
  compareSearch: (q: string) =>
    request<{ query: string; count: number; results: CompareProduct[] }>(
      `/api/v1/compare/search?q=${encodeURIComponent(q)}`
    ),
  health: () => request<{ status: string }>("/health"),
};
