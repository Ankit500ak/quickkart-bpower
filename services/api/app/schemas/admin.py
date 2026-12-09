"""Admin panel schemas (Task 2 admin flow + settlements + management)."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from .commerce import OrderOut


class AuditLogOut(BaseModel):
    id: uuid.UUID
    admin_name: str
    admin_email: str
    action: str
    entity_type: str
    entity_id: str
    detail: dict | None
    created_at: datetime


class AdminVendorOut(BaseModel):
    id: uuid.UUID
    store_name: str
    description: str | None
    status: str  # pending / approved / rejected
    commission_rate: Decimal
    bank_ref: str | None
    owner_name: str
    owner_email: str
    product_count: int
    created_at: datetime


class FetchJobOut(BaseModel):
    id: uuid.UUID
    platform: str
    status: str  # queued / running / done / failed
    items_found: int
    items_matched: int
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None


class AdminOverviewOut(BaseModel):
    users: int
    vendors_total: int
    vendors_pending: int
    vendors_approved: int
    products: int
    orders: int
    order_revenue: Decimal
    unsettled_payout: Decimal  # payouts owed to vendors, not yet settled
    low_stock_products: int = 0  # at/below their low-stock threshold
    recent_fetch_jobs: list[FetchJobOut]


class SettlementVendorOut(BaseModel):
    vendor_id: uuid.UUID
    store_name: str
    sub_orders: int
    gross: Decimal
    commission: Decimal
    payout: Decimal
    settled_payout: Decimal
    pending_payout: Decimal


class SettlementTotalsOut(BaseModel):
    gross: Decimal
    commission: Decimal
    payout: Decimal
    settled_payout: Decimal
    pending_payout: Decimal


class SettlementsOut(BaseModel):
    vendors: list[SettlementVendorOut]
    totals: SettlementTotalsOut


class CommissionOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    vendor_id: uuid.UUID
    store_name: str
    rate_applied: Decimal
    gross_amount: Decimal
    commission_amount: Decimal
    payout_amount: Decimal
    settled: bool
    settled_at: datetime | None
    created_at: datetime


# --- Admin management: orders, products, categories -------------------------


class AdminOrderSummaryOut(BaseModel):
    id: uuid.UUID
    customer_name: str
    customer_email: str
    status: str
    payment_status: str
    total_amount: Decimal
    placed_at: datetime
    vendor_stores: list[str]
    sub_order_count: int


class AdminOrderDetailOut(OrderOut):
    customer_name: str
    customer_email: str


class AdminProductOut(BaseModel):
    id: uuid.UUID
    name: str
    brand: str | None
    image_url: str | None
    quantity_label: str
    category: str | None
    category_id: uuid.UUID | None
    vendor_store: str | None
    vendor_id: uuid.UUID | None
    price: Decimal | None  # own-platform (QuickKart) price
    mrp: Decimal | None
    stock_qty: int | None
    is_active: bool


class AdminProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=120)
    description: str | None = None
    image_url: str | None = Field(default=None, max_length=500)
    category_id: uuid.UUID | None = None
    quantity_value: Decimal | None = Field(default=None, gt=0)
    quantity_unit: str | None = Field(default=None, max_length=10)
    price: Decimal | None = Field(default=None, gt=0)
    mrp: Decimal | None = Field(default=None, gt=0)
    stock_qty: int | None = Field(default=None, ge=0)
    low_stock_threshold: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class AdminCategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    product_count: int


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=140)


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=140)
