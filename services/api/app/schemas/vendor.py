"""Vendor panel schemas (Task 2 vendor flow)."""

import uuid
from decimal import Decimal

from pydantic import BaseModel, Field


class VendorProfileOut(BaseModel):
    id: uuid.UUID
    store_name: str
    description: str | None
    status: str  # pending / approved / rejected
    commission_rate: Decimal
    bank_ref: str | None
    owner_name: str
    owner_email: str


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
