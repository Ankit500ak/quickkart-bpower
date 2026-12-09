"""Admin panel schemas (Task 2 admin flow + settlements)."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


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
