"""Vendor panel API (Task 2): profile + own product management.

Server-side enforcement (REVIEW probe 7 — this is the demo that matters):
- Every mutation checks the product's vendor_id against the caller's own
  vendor profile. Touching another vendor's product is a real 403, not a
  hidden button.
- Only APPROVED vendors may create/edit/delete catalog products. A
  pending or rejected vendor gets a 403 with code 'vendor_not_approved'.
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import forbidden, not_found
from ..db.base import get_db
from ..models.catalog import Category, Inventory, Product, ProductPrice
from ..models.common import utcnow
from ..models.users import User, Vendor
from ..schemas.vendor import (
    VendorProductIn,
    VendorProductOut,
    VendorProductUpdate,
    VendorProfileOut,
)
from ..services.pricing import own_platform

router = APIRouter(prefix="/vendor", tags=["vendor"])


def _vendor_of(db: Session, user: User) -> Vendor:
    vendor = db.scalar(select(Vendor).where(Vendor.user_id == user.id))
    if vendor is None:
        raise not_found("No vendor profile for this account")
    return vendor


def _require_approved(vendor: Vendor) -> None:
    if vendor.status != "approved":
        raise forbidden(
            f"Your store is '{vendor.status}' — only approved vendors can "
            "manage catalog products",
            code="vendor_not_approved",
        )


def _own_product(db: Session, vendor: Vendor, product_id: uuid.UUID) -> Product:
    """Load a product and enforce ownership. A product that exists but
    belongs to another vendor is a 403 (probe 7); a missing one is 404."""
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(
            selectinload(Product.prices).selectinload(ProductPrice.platform),
            selectinload(Product.category),
            selectinload(Product.inventory),
        )
    )
    if product is None:
        raise not_found("Product not found")
    if product.vendor_id != vendor.id:
        raise forbidden(
            "This product belongs to another vendor",
            code="not_your_product",
        )
    return product


def _product_out(db: Session, product: Product) -> VendorProductOut:
    platform = own_platform(db)
    own_price = next(
        (p for p in product.prices if platform and p.platform_id == platform.id),
        None,
    )
    return VendorProductOut(
        id=product.id,
        name=product.name,
        brand=product.brand,
        description=product.description,
        image_url=product.image_url,
        quantity_label=product.quantity_label,
        category=product.category.name if product.category else None,
        price=own_price.price if own_price else None,
        mrp=own_price.mrp if own_price else None,
        stock_qty=product.inventory.stock_qty if product.inventory else None,
        low_stock_threshold=product.inventory.low_stock_threshold
        if product.inventory
        else None,
        is_active=product.is_active,
    )


def _load_own_products(db: Session, vendor: Vendor) -> list[Product]:
    return list(
        db.scalars(
            select(Product)
            .where(Product.vendor_id == vendor.id)
            .options(
                selectinload(Product.prices).selectinload(ProductPrice.platform),
                selectinload(Product.category),
                selectinload(Product.inventory),
            )
            .order_by(Product.name)
        ).unique()
    )


@router.get("/profile", response_model=VendorProfileOut)
def profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    return VendorProfileOut(
        id=vendor.id,
        store_name=vendor.store_name,
        description=vendor.description,
        status=vendor.status,
        commission_rate=vendor.commission_rate,
        bank_ref=vendor.bank_ref,
        owner_name=current_user.name,
        owner_email=current_user.email,
    )


@router.get("/products", response_model=list[VendorProductOut])
def list_products(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    return [_product_out(db, p) for p in _load_own_products(db, vendor)]


@router.post(
    "/products", response_model=VendorProductOut, status_code=status.HTTP_201_CREATED
)
def create_product(
    payload: VendorProductIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    _require_approved(vendor)
    if payload.category_id is not None and db.get(Category, payload.category_id) is None:
        raise not_found("Category not found")

    product = Product(
        vendor_id=vendor.id,
        category_id=payload.category_id,
        name=payload.name,
        brand=payload.brand,
        description=payload.description,
        image_url=payload.image_url,
        quantity_value=payload.quantity_value,
        quantity_unit=payload.quantity_unit,
        is_active=True,
    )
    db.add(product)
    db.flush()
    db.add(
        Inventory(
            product_id=product.id,
            stock_qty=payload.stock_qty,
            low_stock_threshold=payload.low_stock_threshold,
        )
    )
    platform = own_platform(db)
    db.add(
        ProductPrice(
            product_id=product.id,
            platform_id=platform.id,
            price=payload.price,
            mrp=payload.mrp,
            in_stock=payload.stock_qty > 0,
            source="vendor",
            fetched_at=utcnow(),
        )
    )
    db.commit()
    return _product_out(db, _own_product(db, vendor, product.id))


@router.patch("/products/{product_id}", response_model=VendorProductOut)
def update_product(
    product_id: uuid.UUID,
    payload: VendorProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    product = _own_product(db, vendor, product_id)  # ownership → 403
    _require_approved(vendor)

    data = payload.model_dump(exclude_unset=True)
    if "category_id" in data and data["category_id"] is not None:
        if db.get(Category, data["category_id"]) is None:
            raise not_found("Category not found")

    for field in (
        "name",
        "brand",
        "description",
        "image_url",
        "category_id",
        "quantity_value",
        "quantity_unit",
        "is_active",
    ):
        if field in data:
            setattr(product, field, data[field])

    if "price" in data or "mrp" in data:
        platform = own_platform(db)
        price_row = next(
            (p for p in product.prices if p.platform_id == platform.id), None
        )
        if price_row is None:
            price_row = ProductPrice(
                product_id=product.id,
                platform_id=platform.id,
                price=data.get("price") or data.get("mrp") or 0,
                source="vendor",
            )
            db.add(price_row)
            product.prices.append(price_row)
        if data.get("price") is not None:
            price_row.price = data["price"]
        if data.get("mrp") is not None:
            price_row.mrp = data["mrp"]
        price_row.source = "vendor"
        price_row.fetched_at = utcnow()

    if "stock_qty" in data or "low_stock_threshold" in data:
        if product.inventory is None:
            product.inventory = Inventory(product_id=product.id, stock_qty=0)
            db.add(product.inventory)
        if data.get("stock_qty") is not None:
            product.inventory.stock_qty = data["stock_qty"]
            # Keep the own-platform availability flag in sync with stock.
            platform = own_platform(db)
            price_row = next(
                (p for p in product.prices if p.platform_id == platform.id), None
            )
            if price_row is not None:
                price_row.in_stock = data["stock_qty"] > 0
        if data.get("low_stock_threshold") is not None:
            product.inventory.low_stock_threshold = data["low_stock_threshold"]

    db.commit()
    return _product_out(db, _own_product(db, vendor, product.id))


@router.delete("/products/{product_id}")
def delete_product(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    product = _own_product(db, vendor, product_id)  # ownership → 403
    _require_approved(vendor)
    db.delete(product)
    db.commit()
    return {"status": "deleted", "product_id": str(product_id)}
