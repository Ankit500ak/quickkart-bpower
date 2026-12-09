/**
 * Typed API client for the QuickKart Compare API.
 * Attaches the JWT from localStorage when present. (Known trade-off:
 * localStorage tokens are XSS-exposed; acceptable for this demo scope and
 * called out in docs/EXPLANATION.md.)
 */

// API addressing (see next.config.ts):
// - NEXT_PUBLIC_API_URL set (cloud/Vercel): call that origin directly.
// - Empty/unset (local/tunnel demo): same-origin relative calls, which
//   next.config.ts rewrites to the local FastAPI process.
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

export class ApiRequestError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getToken(): string | null {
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
    const detail = (body?.detail ?? {}) as { code?: string; message?: string };
    throw new ApiRequestError(
      resp.status,
      detail.code ?? "http_error",
      detail.message ?? `Request failed (${resp.status})`
    );
  }
  return (await resp.json()) as T;
}

/* ------------------------------- types ---------------------------------- */

export type Money = string | number;

export interface User {
  id: string;
  name: string;
  email: string;
  role: "customer" | "vendor" | "admin";
  phone: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface PriceOut {
  platform: string;
  platform_is_external: boolean;
  price: Money;
  mrp: Money | null;
  discount_pct: Money | null;
  in_stock: boolean;
  delivery_eta_minutes: number | null;
  source: string;
  image_url: string | null;
  source_url: string | null;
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
  category_slug: string | null;
  prices: PriceOut[];
  lowest_price: Money | null;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
}

export interface Product {
  id: string;
  name: string;
  brand: string | null;
  description: string | null;
  image_url: string | null;
  quantity_label: string;
  category: string | null;
  category_slug: string | null;
  vendor_store: string | null;
  price: Money | null;
  mrp: Money | null;
  in_stock: boolean | null;
}

export interface ProductDetail extends Product {
  prices: PriceOut[];
}

export interface Recommendation extends Product {
  score: number;
  reason: string;
}

export interface RecommendationList {
  count: number;
  personalized: boolean;
  results: Recommendation[];
}

export interface CheckoutDetails {
  name: string;
  phone: string;
  line1: string;
  city: string;
  pincode: string;
}

export interface CartItem {
  id: string;
  product_id: string;
  name: string;
  brand: string | null;
  image_url: string | null;
  quantity_label: string;
  vendor_id: string | null;
  vendor_store: string | null;
  unit_price: Money;
  qty: number;
  line_total: Money;
  stock_available: number | null;
}

export interface Cart {
  items: CartItem[];
  total: Money;
}

export interface OrderItem {
  product_id: string;
  name: string;
  quantity_label: string;
  qty: number;
  unit_price: Money;
  line_total: Money;
}

export interface SubOrder {
  id: string;
  vendor_id: string;
  vendor_store: string;
  subtotal: Money;
  // Platform economics — present only on the ADMIN order view. The
  // customer order API no longer returns these fields (red-team F-02),
  // so they are optional and the UI renders them only when present.
  commission_rate?: Money;
  commission_amount?: Money;
  vendor_payout?: Money;
  status: string;
  items: OrderItem[];
}

export interface Payment {
  id: string;
  method: string;
  amount: Money;
  status: string;
  provider_ref: string | null;
  paid_at: string | null;
  provider: string | null;
  provider_payment_id: string | null;
  provider_status: string | null;
  test_mode: boolean;
  instrument_label: string | null;
  error_message: string | null;
}

export interface PaymentStatus {
  order_id: string;
  order_payment_status: string;
  payment: Payment | null;
}

export interface Order {
  id: string;
  status: string;
  payment_status: string;
  total_amount: Money;
  address_snapshot: Record<string, string> | null;
  placed_at: string;
  sub_orders: SubOrder[];
  payments: Payment[];
}

export interface VendorProfile {
  id: string;
  store_name: string;
  description: string | null;
  status: string;
  commission_rate: Money;
  bank_ref: string | null;
  owner_name: string;
  owner_email: string;
}

export interface VendorProduct {
  id: string;
  name: string;
  brand: string | null;
  description: string | null;
  image_url: string | null;
  quantity_label: string;
  category: string | null;
  price: Money | null;
  mrp: Money | null;
  stock_qty: number | null;
  low_stock_threshold: number | null;
  is_active: boolean;
}

export interface VendorSubOrder {
  id: string;
  order_id: string;
  customer_name: string;
  customer_city: string | null;
  placed_at: string;
  payment_status: string;
  status: string;
  subtotal: Money;
  commission_rate: Money;
  commission_amount: Money;
  vendor_payout: Money;
  items: OrderItem[];
}

/* -------------------------------- admin ---------------------------------- */

export interface FetchJob {
  id: string;
  platform: string;
  status: string;
  items_found: number;
  items_matched: number;
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface AdminOverview {
  users: number;
  vendors_total: number;
  vendors_pending: number;
  vendors_approved: number;
  products: number;
  orders: number;
  order_revenue: Money;
  unsettled_payout: Money;
  recent_fetch_jobs: FetchJob[];
}

export interface AdminVendor {
  id: string;
  store_name: string;
  description: string | null;
  status: string;
  commission_rate: Money;
  bank_ref: string | null;
  owner_name: string;
  owner_email: string;
  product_count: number;
  created_at: string;
}

export interface SettlementVendor {
  vendor_id: string;
  store_name: string;
  sub_orders: number;
  gross: Money;
  commission: Money;
  payout: Money;
  settled_payout: Money;
  pending_payout: Money;
}

export interface Settlements {
  vendors: SettlementVendor[];
  totals: {
    gross: Money;
    commission: Money;
    payout: Money;
    settled_payout: Money;
    pending_payout: Money;
  };
}

export interface Commission {
  id: string;
  order_id: string;
  vendor_id: string;
  store_name: string;
  rate_applied: Money;
  gross_amount: Money;
  commission_amount: Money;
  payout_amount: Money;
  settled: boolean;
  settled_at: string | null;
}

export interface AdminOrderSummary {
  id: string;
  customer_name: string;
  customer_email: string;
  status: string;
  payment_status: string;
  total_amount: Money;
  placed_at: string;
  vendor_stores: string[];
  sub_order_count: number;
}

export interface AdminOrderDetail extends Order {
  customer_name: string;
  customer_email: string;
}

export interface AdminProduct {
  id: string;
  name: string;
  brand: string | null;
  image_url: string | null;
  quantity_label: string;
  category: string | null;
  category_id: string | null;
  vendor_store: string | null;
  vendor_id: string | null;
  price: Money | null;
  mrp: Money | null;
  stock_qty: number | null;
  is_active: boolean;
}

export interface AdminCategory {
  id: string;
  name: string;
  slug: string;
  product_count: number;
}

/* ------------------------------ endpoints -------------------------------- */

export interface CompareParams {
  q?: string;
  platform?: string;
  category?: string;
  sort?: "name" | "price_asc" | "price_desc";
  min_price?: string;
  max_price?: string;
}

function qs(params: Record<string, string | undefined>): string {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(v as string)}`);
  return parts.length ? `?${parts.join("&")}` : "";
}

export const api = {
  health: () => request<{ status: string }>("/health"),

  login: (email: string, password: string) =>
    request<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: {
    name: string;
    email: string;
    password: string;
    role: "customer" | "vendor";
    store_name?: string;
  }) =>
    request<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request<User>("/api/v1/auth/me"),
  checkoutDetails: () =>
    request<CheckoutDetails | null>("/api/v1/auth/me/checkout-details"),

  categories: () => request<Category[]>("/api/v1/categories"),
  products: (params: {
    search?: string;
    category?: string;
    sort?: string;
    page?: number;
    page_size?: number;
  }) =>
    request<{ count: number; page: number; page_size: number; results: Product[] }>(
      `/api/v1/products${qs({
        search: params.search,
        category: params.category,
        sort: params.sort,
        page: params.page === undefined ? undefined : String(params.page),
        page_size:
          params.page_size === undefined ? undefined : String(params.page_size),
      })}`
    ),
  recommendations: (limit = 10) =>
    request<RecommendationList>(
      `/api/v1/recommendations${qs({ limit: String(limit) })}`
    ),
  productDetail: (id: string) => request<ProductDetail>(`/api/v1/products/${id}`),

  compareSearch: (params: CompareParams) =>
    request<{ query: string; count: number; results: CompareProduct[] }>(
      `/api/v1/compare/search${qs({
        q: params.q ?? "",
        platform: params.platform,
        category: params.category,
        sort: params.sort,
        min_price: params.min_price,
        max_price: params.max_price,
      })}`
    ),
  compareProduct: (id: string) =>
    request<CompareProduct>(`/api/v1/compare/products/${id}`),
  compareLowest: (category?: string) =>
    request<{ query: string; count: number; results: CompareProduct[] }>(
      `/api/v1/compare/lowest${qs({ category })}`
    ),

  getCart: () => request<Cart>("/api/v1/cart"),
  addToCart: (productId: string, qty: number) =>
    request<Cart>("/api/v1/cart/items", {
      method: "POST",
      body: JSON.stringify({ product_id: productId, qty }),
    }),
  updateCartItem: (itemId: string, qty: number) =>
    request<Cart>(`/api/v1/cart/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ qty }),
    }),
  removeCartItem: (itemId: string) =>
    request<Cart>(`/api/v1/cart/items/${itemId}`, { method: "DELETE" }),

  checkout: (payload: {
    address: {
      name: string;
      phone: string;
      line1: string;
      city: string;
      pincode: string;
    };
    payment_method: "card" | "upi" | "cod" | "test";
  }) =>
    request<Order>("/api/v1/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  payOrder: (
    orderId: string,
    instrument?: { card_number?: string; upi_id?: string }
  ) =>
    request<Order>(`/api/v1/orders/${orderId}/pay`, {
      method: "POST",
      body: instrument ? JSON.stringify(instrument) : undefined,
    }),
  paymentStatus: (orderId: string) =>
    request<PaymentStatus>(`/api/v1/orders/${orderId}/payment`),
  orders: () => request<Order[]>("/api/v1/orders"),
  order: (id: string) => request<Order>(`/api/v1/orders/${id}`),

  vendorProfile: () => request<VendorProfile>("/api/v1/vendor/profile"),
  vendorProducts: () => request<VendorProduct[]>("/api/v1/vendor/products"),
  vendorCreateProduct: (payload: Record<string, unknown>) =>
    request<VendorProduct>("/api/v1/vendor/products", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  vendorUpdateProduct: (id: string, payload: Record<string, unknown>) =>
    request<VendorProduct>(`/api/v1/vendor/products/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  vendorDeleteProduct: (id: string) =>
    request<{ status: string; product_id: string }>(
      `/api/v1/vendor/products/${id}`,
      { method: "DELETE" }
    ),
  vendorOrders: () => request<VendorSubOrder[]>("/api/v1/vendor/orders"),
  vendorUpdateSubOrderStatus: (id: string, status: string) =>
    request<VendorSubOrder>(`/api/v1/vendor/orders/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  adminOverview: () => request<AdminOverview>("/api/v1/admin/overview"),
  adminVendors: (status?: string) =>
    request<AdminVendor[]>(
      `/api/v1/admin/vendors${qs({ status })}`
    ),
  adminApproveVendor: (id: string) =>
    request<AdminVendor>(`/api/v1/admin/vendors/${id}/approve`, {
      method: "POST",
    }),
  adminRejectVendor: (id: string) =>
    request<AdminVendor>(`/api/v1/admin/vendors/${id}/reject`, {
      method: "POST",
    }),
  adminSettlements: () => request<Settlements>("/api/v1/admin/settlements"),
  adminCommissions: (settled?: boolean) =>
    request<Commission[]>(
      `/api/v1/admin/commissions${qs({
        settled: settled === undefined ? undefined : String(settled),
      })}`
    ),
  adminSettleCommission: (id: string) =>
    request<Commission>(`/api/v1/admin/commissions/${id}/settle`, {
      method: "POST",
    }),
  adminFetchJobs: () => request<FetchJob[]>("/api/v1/admin/fetch-jobs"),
  adminOrders: (status?: string) =>
    request<AdminOrderSummary[]>(`/api/v1/admin/orders${qs({ status })}`),
  adminOrder: (id: string) =>
    request<AdminOrderDetail>(`/api/v1/admin/orders/${id}`),
  adminProducts: () => request<AdminProduct[]>("/api/v1/admin/products"),
  adminUpdateProduct: (id: string, payload: Record<string, unknown>) =>
    request<AdminProduct>(`/api/v1/admin/products/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminDeleteProduct: (id: string) =>
    request<{ status: string; product_id: string }>(
      `/api/v1/admin/products/${id}`,
      { method: "DELETE" }
    ),
  adminCategories: () =>
    request<AdminCategory[]>("/api/v1/admin/categories"),
  adminCreateCategory: (payload: { name: string; slug?: string }) =>
    request<AdminCategory>("/api/v1/admin/categories", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  adminUpdateCategory: (
    id: string,
    payload: { name?: string; slug?: string }
  ) =>
    request<AdminCategory>(`/api/v1/admin/categories/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminDeleteCategory: (id: string) =>
    request<{ status: string; category_id: string }>(
      `/api/v1/admin/categories/${id}`,
      { method: "DELETE" }
    ),
};
