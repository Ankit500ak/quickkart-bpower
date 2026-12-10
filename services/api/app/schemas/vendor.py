"""Vendor panel schemas (Task 2 vendor flow)."""

import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .commerce import OrderItemOut

# Indian GSTIN: 2-digit state code + 10-char PAN + entity/check chars.
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
# FSSAI licence: exactly 14 digits.
FSSAI_PATTERN = re.compile(r"^[0-9]{14}$")


class VendorProfileOut(BaseModel):
    id: uuid.UUID
    store_name: str
    description: str | None
    status: str  # pending / approved / rejected
    commission_rate: Decimal
    bank_ref: str | None
    owner_name: str
    owner_email: str
    # Store / pickup address + statutory ids (gaps #7/#8).
    address_line: str | None = None
    city: str | None = None
    pincode: str | None = None
    gstin: str | None = None
    fssai_licence: str | None = None


class VendorProfileUpdate(BaseModel):
    """What a vendor may edit on their own profile. Commission rate
    and approval status are admin-owned and deliberately absent."""

    store_name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    address_line: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=80)
    pincode: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    gstin: str | None = None
    fssai_licence: str | None = None

    @field_validator("gstin")
    @classmethod
    def _check_gstin(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if not GSTIN_PATTERN.match(value):
            raise ValueError(
                "GSTIN must be 15 characters: 2-digit state code, "
                "10-character PAN, then entity/check characters"
            )
        return value

    @field_validator("fssai_licence")
    @classmethod
    def _check_fssai(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not FSSAI_PATTERN.match(value):
            raise ValueError("FSSAI licence must be exactly 14 digits")
        return value


class VendorProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=120)
    description: str | None = None
    image_url: str | None = Field(default=None, max_length=500)
    category_id: uuid.UUID | None = None
    quantity_value: Decimal | None = Field(default=None, gt=0)
    quantity_unit: str | None = Field(default=None, max_length=10)
    price: Decimal = Field(gt=0)
    mrp: Decimal | None = Field(default=None, gt=0)
    stock_qty: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)


class VendorProductUpdate(BaseModel):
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


class VendorProductOut(BaseModel):
    id: uuid.UUID
    name: str
    brand: str | None
    description: str | None
    image_url: str | None
    quantity_label: str
    category: str | None
    price: Decimal | None  # own-platform (QuickKart) price
    mrp: Decimal | None
    stock_qty: int | None
    low_stock_threshold: int | None
    is_active: bool


# --- Vendor order view ------------------------------------------------------
# A vendor sees ONLY their own sub-orders (the brief: "view customer
# orders" + "update order status"). Amounts are the frozen checkout
# figures; commission/payout come from the sub-order itself.


class VendorSubOrderOut(BaseModel):
    id: uuid.UUID  # vendor_sub_orders.id
    order_id: uuid.UUID  # parent order
    customer_name: str
    # Delivery city only — the customer's email is NOT exposed to
    # vendors (red-team finding I-02); name + city is what fulfilment
    # actually needs.
    customer_city: str | None
    placed_at: datetime
    payment_status: str  # parent order's payment status
    status: str  # this sub-order's fulfilment status
    subtotal: Decimal
    commission_rate: Decimal
    commission_amount: Decimal
    vendor_payout: Decimal
    items: list[OrderItemOut]


class VendorSubOrderStatusIn(BaseModel):
    # "placed" is the initial state, never a target.
    status: Literal["confirmed", "shipped", "delivered", "cancelled"]
