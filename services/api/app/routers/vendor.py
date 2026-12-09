"""Vendor panel API (Task 2): profile + own product management + own
customer orders (view + fulfilment status updates).

Server-side enforcement (REVIEW probe 7 — this is the demo that matters):
- Every mutation checks the product's vendor_id against the caller's own
  vendor profile. Touching another vendor's product is a real 403, not a
  hidden button.
- Only APPROVED vendors may create/edit/delete catalog products. A
  pending or rejected vendor gets a 403 with code 'vendor_not_approved'.
- The same ownership rule applies to orders: a vendor can list, view and
  update ONLY their own sub-orders. Another vendor's sub-order is a 403.
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import bad_request, conflict, forbidden, not_found
from ..db.base import get_db
from ..models.catalog import Category, Inventory, Product, ProductPrice
from ..models.common import utcnow
from ..models.orders import Order, OrderItem, VendorSubOrder
from ..models.users import User, Vendor
from ..schemas.commerce import OrderItemOut
from ..schemas.vendor import (
    VendorProductIn,
    VendorProductOut,
    VendorProductUpdate,
    VendorProfileOut,
    VendorProfileUpdate,
    VendorSubOrderOut,
    VendorSubOrderStatusIn,
)
from ..services.cancellation import cancel_sub_order
from ..services.orders import sync_parent_status
from ..services.pricing import own_platform, record_price_history
from ..services.product_delete import delete_product_safely

router = APIRouter(prefix="/vendor", tags=["vendor"])

# Our own marketplace's typical delivery promise, stamped on price rows
# vendors create (seed uses the same value — see seed_data.py).
OWN_PLATFORM_ETA_MINUTES = 15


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


def _profile_out(vendor: Vendor, user: User) -> VendorProfileOut:
    return VendorProfileOut(
        id=vendor.id,
        store_name=vendor.store_name,
        description=vendor.description,
        status=vendor.status,
        commission_rate=vendor.commission_rate,
        bank_ref=vendor.bank_ref,
        owner_name=user.name,
        owner_email=user.email,
        address_line=vendor.address_line,
        city=vendor.city,
        pincode=vendor.pincode,
        gstin=vendor.gstin,
        fssai_licence=vendor.fssai_licence,
    )


@router.get("/profile", response_model=VendorProfileOut)
def profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    return _profile_out(vendor, current_user)


@router.patch("/profile", response_model=VendorProfileOut)
def update_profile(
    payload: VendorProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    """Edit own store details: name/description, the pickup address
    (gap #7) and the statutory GSTIN / FSSAI identifiers (gap #8).
    Only fields present in the payload change; explicit null clears
    an optional field."""
    vendor = _vendor_of(db, current_user)
    for field_name, value in payload.model_dump(exclude_unset=True).items():
        setattr(vendor, field_name, value)
    db.commit()
    db.refresh(vendor)
    return _profile_out(vendor, current_user)


@router.get("/products", response_model=list[VendorProductOut])
def list_products(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    return [_product_out(db, p) for p in _load_own_products(db, vendor)]


@router.get("/low-stock", response_model=list[VendorProductOut])
def low_stock(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    """Low-stock alerts: own products at or below their per-product
    low_stock_threshold — the restock worklist. (The threshold field
    existed since Day 2; this is the first surface that reads it.)"""
    vendor = _vendor_of(db, current_user)
    products = [
        p
        for p in _load_own_products(db, vendor)
        if p.inventory is not None
        and p.inventory.stock_qty <= p.inventory.low_stock_threshold
    ]
    return [_product_out(db, p) for p in products]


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
    price_row = ProductPrice(
        product_id=product.id,
        platform_id=platform.id,
        price=payload.price,
        mrp=payload.mrp,
        in_stock=payload.stock_qty > 0,
        delivery_eta_minutes=OWN_PLATFORM_ETA_MINUTES,
        source="vendor",
        fetched_at=utcnow(),
    )
    db.add(price_row)
    db.flush()
    record_price_history(db, price_row, changed_by_user_id=current_user.id)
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
                delivery_eta_minutes=OWN_PLATFORM_ETA_MINUTES,
                source="vendor",
            )
            db.add(price_row)
            product.prices.append(price_row)
        before = (price_row.price, price_row.mrp)
        if data.get("price") is not None:
            price_row.price = data["price"]
        if data.get("mrp") is not None:
            price_row.mrp = data["mrp"]
        price_row.source = "vendor"
        price_row.fetched_at = utcnow()
        if (price_row.price, price_row.mrp) != before:
            db.flush()
            record_price_history(db, price_row, changed_by_user_id=current_user.id)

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
    delete_product_safely(db, product)
    db.commit()
    return {"status": "deleted", "product_id": str(product_id)}


# --- Vendor orders ------------------------------------------------------------
# The fulfilment state machine for one vendor's slice of an order.
# delivered / cancelled are terminal; skipping states (placed -> delivered)
# is rejected so the demo's status trail stays meaningful.

SUB_ORDER_TRANSITIONS: dict[str, set[str]] = {
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def _sub_order_out(sub: VendorSubOrder) -> VendorSubOrderOut:
    order = sub.order
    customer = order.user
    return VendorSubOrderOut(
        id=sub.id,
        order_id=order.id,
        customer_name=customer.name,
        customer_city=(order.address_snapshot or {}).get("city"),
        placed_at=order.placed_at,
        payment_status=order.payment_status,
        status=sub.status,
        subtotal=sub.subtotal,
        commission_rate=sub.commission.rate_applied
        if sub.commission
        else sub.vendor.commission_rate,
        commission_amount=sub.commission_amount,
        vendor_payout=sub.vendor_payout,
        items=[
            OrderItemOut(
                product_id=item.product_id,
                name=item.product.name,
                quantity_label=item.product.quantity_label,
                qty=item.qty,
                unit_price=item.unit_price,
                line_total=item.line_total,
            )
            for item in sub.items
        ],
    )


def _load_sub_order(db: Session, sub_order_id: uuid.UUID) -> VendorSubOrder | None:
    return db.scalar(
        select(VendorSubOrder)
        .where(VendorSubOrder.id == sub_order_id)
        .options(
            selectinload(VendorSubOrder.items).selectinload(OrderItem.product),
            selectinload(VendorSubOrder.order).selectinload(Order.user),
            selectinload(VendorSubOrder.vendor),
            selectinload(VendorSubOrder.commission),
            selectinload(VendorSubOrder.delivery),
        )
    )


def _own_sub_order(
    db: Session, vendor: Vendor, sub_order_id: uuid.UUID
) -> VendorSubOrder:
    """Same ownership contract as products: another vendor's sub-order
    exists but is a 403; a missing one is a 404."""
    sub = _load_sub_order(db, sub_order_id)
    if sub is None:
        raise not_found("Sub-order not found")
    if sub.vendor_id != vendor.id:
        raise forbidden(
            "This order belongs to another vendor",
            code="not_your_sub_order",
        )
    return sub


def _sync_parent_status(db: Session, order: Order) -> None:
    """Parent-status rollup — the implementation lives in
    services/orders.py (shared with the delivery + cancellation
    flows); this alias keeps the panel's call sites unchanged."""
    sync_parent_status(db, order)


@router.get("/orders", response_model=list[VendorSubOrderOut])
def list_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    subs = db.scalars(
        select(VendorSubOrder)
        .where(VendorSubOrder.vendor_id == vendor.id)
        .options(
            selectinload(VendorSubOrder.items).selectinload(OrderItem.product),
            selectinload(VendorSubOrder.order).selectinload(Order.user),
            selectinload(VendorSubOrder.vendor),
            selectinload(VendorSubOrder.commission),
        )
        .order_by(VendorSubOrder.created_at.desc())
    ).unique()
    return [_sub_order_out(s) for s in subs]


@router.get("/orders/{sub_order_id}", response_model=VendorSubOrderOut)
def get_order(
    sub_order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    return _sub_order_out(_own_sub_order(db, vendor, sub_order_id))


@router.patch("/orders/{sub_order_id}/status", response_model=VendorSubOrderOut)
def update_order_status(
    sub_order_id: uuid.UUID,
    payload: VendorSubOrderStatusIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("vendor")),
):
    vendor = _vendor_of(db, current_user)
    sub = _own_sub_order(db, vendor, sub_order_id)  # ownership → 403
    allowed = SUB_ORDER_TRANSITIONS[sub.status]
    if payload.status not in allowed:
        raise bad_request(
            f"Cannot move a '{sub.status}' sub-order to '{payload.status}'"
            + (f"; allowed: {', '.join(sorted(allowed))}" if allowed else "; it is final"),
            code="invalid_status_transition",
        )
    if payload.status == "delivered":
        # When a delivery partner is assigned, the partner's
        # 'delivered' step is the source of truth (it also confirms
        # COD cash) — the vendor cannot shortcut it.
        delivery = sub.delivery
        if (
            delivery is not None
            and delivery.partner_id is not None
            and delivery.status != "delivered"
        ):
            raise conflict(
                "A delivery partner is handling this order — they "
                "will mark it delivered when it reaches the customer",
                code="delivery_partner_assigned",
            )
    if payload.status == "cancelled":
        # A vendor cancellation is a real cancellation: stock,
        # commission and the customer's money are reversed by the
        # shared service, exactly like a customer/admin cancel.
        cancel_sub_order(db, sub, actor="vendor")
        return _sub_order_out(_own_sub_order(db, vendor, sub_order_id))
    sub.status = payload.status
    _sync_parent_status(db, sub.order)
    db.commit()
    return _sub_order_out(_own_sub_order(db, vendor, sub_order_id))
