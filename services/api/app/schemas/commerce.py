"""Cart, checkout and order schemas (Task 2 customer flow).

Prices in cart responses are read live from `product_prices` (own
platform). Prices in order responses are the frozen `order_items`
unit_price — the two are deliberately different (see models/orders.py).
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


# --- Cart -----------------------------------------------------------------


class CartItemAdd(BaseModel):
    product_id: uuid.UUID
    qty: int = Field(ge=1, le=999)


class CartItemUpdate(BaseModel):
    qty: int = Field(ge=1, le=999)


class CartItemOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    name: str
    brand: str | None
    image_url: str | None
    quantity_label: str
    vendor_id: uuid.UUID | None
    vendor_store: str | None
    unit_price: Decimal
    qty: int
    line_total: Decimal
    stock_available: int | None


class CartOut(BaseModel):
    items: list[CartItemOut]
    total: Decimal


# --- Checkout / orders -----------------------------------------------------


class AddressIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=20)
    line1: str = Field(min_length=1, max_length=255)
    city: str = Field(min_length=1, max_length=80)
    pincode: str = Field(min_length=4, max_length=10)


class CheckoutIn(BaseModel):
    address: AddressIn
    # Mock gateway only — no real PSP is integrated (README honesty note).
    payment_method: Literal["mock_card", "mock_upi", "cod"] = "mock_card"


class OrderItemOut(BaseModel):
    product_id: uuid.UUID
    name: str
    quantity_label: str
    qty: int
    unit_price: Decimal  # frozen at purchase time
    line_total: Decimal


class SubOrderOut(BaseModel):
    id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_store: str
    subtotal: Decimal
    commission_rate: Decimal
    commission_amount: Decimal
    vendor_payout: Decimal
    status: str
    items: list[OrderItemOut]


class PaymentOut(BaseModel):
    id: uuid.UUID
    method: str
    amount: Decimal
    status: str  # initiated / success / failed — "success" is SIMULATED
    provider_ref: str | None
    paid_at: datetime | None


class OrderOut(BaseModel):
    id: uuid.UUID
    status: str
    payment_status: str
    total_amount: Decimal
    address_snapshot: dict | None
    placed_at: datetime
    sub_orders: list[SubOrderOut]
    payments: list[PaymentOut]
