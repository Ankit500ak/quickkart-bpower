import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class PriceOut(BaseModel):
    platform: str
    platform_is_external: bool
    price: Decimal
    mrp: Decimal | None
    discount_pct: Decimal | None
    in_stock: bool
    delivery_eta_minutes: int | None = None
    source: str
    image_url: str | None = None
    source_url: str | None = None
    fetched_at: datetime
    is_lowest: bool = False


class CompareProductOut(BaseModel):
    product_id: uuid.UUID
    name: str
    brand: str | None
    image_url: str | None
    quantity_label: str
    category: str | None
    category_slug: str | None = None
    prices: list[PriceOut]
    lowest_price: Decimal | None


class CompareSearchResponse(BaseModel):
    query: str
    count: int
    results: list[CompareProductOut]


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str

    model_config = {"from_attributes": True}


class ProductOut(BaseModel):
    id: uuid.UUID
    name: str
    brand: str | None
    description: str | None
    image_url: str | None
    quantity_label: str
    category: str | None
    category_slug: str | None = None
    vendor_store: str | None
    price: Decimal | None  # own-platform (QuickKart) price, if sold here
    mrp: Decimal | None
    in_stock: bool | None  # from inventory for marketplace products


class ProductListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[ProductOut]


class ProductDetailOut(ProductOut):
    prices: list[PriceOut] = []


class PriceHistoryOut(BaseModel):
    platform: str
    price: Decimal
    mrp: Decimal | None
    in_stock: bool
    source: str
    changed_at: datetime
