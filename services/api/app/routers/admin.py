"""Admin panel API (Task 2): vendor approvals, settlements, overview,
and platform management — all orders, all products, categories.

Every route is behind require_role("admin") — a customer or vendor token
gets a real 403 from the API, not just a hidden menu item (REVIEW
probe 7). Approval flips `vendors.status`, which is the same flag the
marketplace gate and the comparison visibility rule read, so approving a
vendor immediately makes their products public everywhere.

Settlements read the `commissions` ledger written at checkout. Because
each sub-order has exactly one ledger row and
gross == commission + payout per row, the per-vendor figures and the
grand totals reconcile with the orders by construction.

Management routes deliberately bypass the vendor ownership rule (an
admin may edit or delete ANY vendor's product) but keep every other
invariant: price/stock writes go through the same own-platform price
row + inventory pair the vendor panel maintains.
"""

import re
import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import conflict, not_found
from ..db.base import get_db
from ..models.catalog import Category, Inventory, Product, ProductPrice
from ..models.common import utcnow
from ..models.delivery import Delivery
from ..models.jobs import PriceFetchJob
from ..models.orders import Commission, Order, VendorSubOrder
from ..models.users import User, Vendor
from ..models.audit import AdminAuditLog
from ..schemas.admin import (
    AdminCategoryOut,
    AdminOrderDetailOut,
    AdminOrderSummaryOut,
    AdminOverviewOut,
    AdminProductOut,
    AdminProductUpdate,
    AdminVendorOut,
    AuditLogOut,
    CategoryIn,
    CategoryUpdate,
    CommissionOut,
    FetchJobOut,
    SettlementsOut,
    SettlementTotalsOut,
    SettlementVendorOut,
)
from ..schemas.commerce import CancelIn
from ..services.audit import log_admin_action
from ..schemas.delivery import (
    AssignDeliveryIn,
    CodSummaryRow,
    DeliveryOut,
    DeliveryPartnerOut,
)
from ..services.cancellation import cancel_order as cancel_order_service
from ..services.delivery import assign_delivery
from ..services.pricing import own_platform, record_price_history
from ..services.product_delete import delete_product_safely
from .delivery import _eager, _load_delivery, delivery_out
from .orders import _load_order, _order_out

router = APIRouter(prefix="/admin", tags=["admin"])

ZERO = Decimal("0.00")


def _vendor_out(db: Session, vendor: Vendor) -> AdminVendorOut:
    product_count = db.scalar(
        select(func.count(Product.id)).where(Product.vendor_id == vendor.id)
    )
    return AdminVendorOut(
        id=vendor.id,
        store_name=vendor.store_name,
        description=vendor.description,
        status=vendor.status,
        commission_rate=vendor.commission_rate,
        bank_ref=vendor.bank_ref,
        owner_name=vendor.user.name,
        owner_email=vendor.user.email,
        product_count=product_count or 0,
        created_at=vendor.created_at,
    )


def _load_vendor(db: Session, vendor_id: uuid.UUID) -> Vendor:
    vendor = db.scalar(
        select(Vendor)
        .where(Vendor.id == vendor_id)
        .options(selectinload(Vendor.user))
    )
    if vendor is None:
        raise not_found("Vendor not found")
    return vendor


def _job_out(job: PriceFetchJob) -> FetchJobOut:
    return FetchJobOut(
        id=job.id,
        platform=job.platform.name,
        status=job.status,
        items_found=job.items_found,
        items_matched=job.items_matched,
        error=job.error,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


@router.get("/overview", response_model=AdminOverviewOut)
def overview(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    def count(stmt) -> int:
        return db.scalar(stmt) or 0

    jobs = list(
        db.scalars(
            select(PriceFetchJob)
            .options(selectinload(PriceFetchJob.platform))
            .order_by(PriceFetchJob.created_at.desc())
            .limit(5)
        )
    )
    return AdminOverviewOut(
        users=count(select(func.count(User.id))),
        vendors_total=count(select(func.count(Vendor.id))),
        vendors_pending=count(
            select(func.count(Vendor.id)).where(Vendor.status == "pending")
        ),
        vendors_approved=count(
            select(func.count(Vendor.id)).where(Vendor.status == "approved")
        ),
        products=count(
            select(func.count(Product.id)).where(Product.is_active.is_(True))
        ),
        orders=count(select(func.count(Order.id))),
        order_revenue=db.scalar(select(func.coalesce(func.sum(Order.total_amount), 0)))
        or ZERO,
        unsettled_payout=db.scalar(
            select(func.coalesce(func.sum(Commission.payout_amount), 0)).where(
                Commission.settled.is_(False)
            )
        )
        or ZERO,
        low_stock_products=count(
            select(func.count(Product.id))
            .join(Inventory, Inventory.product_id == Product.id)
            .where(
                Product.is_active.is_(True),
                Inventory.stock_qty <= Inventory.low_stock_threshold,
            )
        ),
        recent_fetch_jobs=[_job_out(j) for j in jobs],
    )


@router.get("/vendors", response_model=list[AdminVendorOut])
def list_vendors(
    status: str | None = Query(default=None, pattern="^(pending|approved|rejected)$"),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    stmt = (
        select(Vendor)
        .options(selectinload(Vendor.user))
        .order_by(Vendor.created_at)
    )
    if status:
        stmt = stmt.where(Vendor.status == status)
    return [_vendor_out(db, v) for v in db.scalars(stmt)]


def _set_vendor_status(
    db: Session, vendor_id: uuid.UUID, status: str, admin: User
) -> Vendor:
    vendor = _load_vendor(db, vendor_id)
    previous = vendor.status
    vendor.status = status
    log_admin_action(
        db,
        admin,
        action=f"vendor.{status}",
        entity_type="vendor",
        entity_id=vendor.id,
        detail={
            "store_name": vendor.store_name,
            "from_status": previous,
            "to_status": status,
        },
    )
    db.commit()
    db.refresh(vendor)
    return vendor


@router.post("/vendors/{vendor_id}/approve", response_model=AdminVendorOut)
def approve_vendor(
    vendor_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    return _vendor_out(db, _set_vendor_status(db, vendor_id, "approved", admin))


@router.post("/vendors/{vendor_id}/reject", response_model=AdminVendorOut)
def reject_vendor(
    vendor_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    return _vendor_out(db, _set_vendor_status(db, vendor_id, "rejected", admin))


@router.get("/settlements", response_model=SettlementsOut)
def settlements(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    vendors = list(
        db.scalars(select(Vendor).options(selectinload(Vendor.user)).order_by(Vendor.store_name))
    )
    rows: list[SettlementVendorOut] = []
    totals = dict(gross=ZERO, commission=ZERO, payout=ZERO, settled=ZERO, pending=ZERO)
    for vendor in vendors:
        comms = list(
            db.scalars(select(Commission).where(Commission.vendor_id == vendor.id))
        )
        gross = sum((c.gross_amount for c in comms), ZERO)
        commission = sum((c.commission_amount for c in comms), ZERO)
        payout = sum((c.payout_amount for c in comms), ZERO)
        settled = sum((c.payout_amount for c in comms if c.settled), ZERO)
        pending = payout - settled
        rows.append(
            SettlementVendorOut(
                vendor_id=vendor.id,
                store_name=vendor.store_name,
                sub_orders=len(comms),
                gross=gross,
                commission=commission,
                payout=payout,
                settled_payout=settled,
                pending_payout=pending,
            )
        )
        totals["gross"] += gross
        totals["commission"] += commission
        totals["payout"] += payout
        totals["settled"] += settled
        totals["pending"] += pending
    return SettlementsOut(
        vendors=rows,
        totals=SettlementTotalsOut(
            gross=totals["gross"],
            commission=totals["commission"],
            payout=totals["payout"],
            settled_payout=totals["settled"],
            pending_payout=totals["pending"],
        ),
    )


@router.get("/commissions", response_model=list[CommissionOut])
def list_commissions(
    settled: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    stmt = (
        select(Commission)
        .options(
            selectinload(Commission.vendor),
            selectinload(Commission.sub_order),
        )
        .order_by(Commission.created_at.desc())
    )
    if settled is not None:
        stmt = stmt.where(Commission.settled.is_(settled))
    return [
        CommissionOut(
            id=c.id,
            order_id=c.sub_order.order_id,
            vendor_id=c.vendor_id,
            store_name=c.vendor.store_name,
            rate_applied=c.rate_applied,
            gross_amount=c.gross_amount,
            commission_amount=c.commission_amount,
            payout_amount=c.payout_amount,
            settled=c.settled,
            settled_at=c.settled_at,
            created_at=c.created_at,
        )
        for c in db.scalars(stmt)
    ]


@router.post("/commissions/{commission_id}/settle", response_model=CommissionOut)
def settle_commission(
    commission_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    commission = db.scalar(
        select(Commission)
        .where(Commission.id == commission_id)
        .options(selectinload(Commission.vendor), selectinload(Commission.sub_order))
    )
    if commission is None:
        raise not_found("Commission not found")
    if commission.settled:
        raise conflict(
            "This commission is already settled", code="commission_already_settled"
        )
    if commission.reversed_at is not None:
        raise conflict(
            "This commission was reversed when its order was cancelled "
            "and cannot be settled",
            code="commission_reversed",
        )
    commission.settled = True
    commission.settled_at = utcnow()
    log_admin_action(
        db,
        admin,
        action="commission.settle",
        entity_type="commission",
        entity_id=commission.id,
        detail={
            "store_name": commission.vendor.store_name,
            "payout_amount": str(commission.payout_amount),
            "commission_amount": str(commission.commission_amount),
        },
    )
    db.commit()
    return CommissionOut(
        id=commission.id,
        order_id=commission.sub_order.order_id,
        vendor_id=commission.vendor_id,
        store_name=commission.vendor.store_name,
        rate_applied=commission.rate_applied,
        gross_amount=commission.gross_amount,
        commission_amount=commission.commission_amount,
        payout_amount=commission.payout_amount,
        settled=commission.settled,
        settled_at=commission.settled_at,
        created_at=commission.created_at,
    )


@router.get("/fetch-jobs", response_model=list[FetchJobOut])
def fetch_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    jobs = list(
        db.scalars(
            select(PriceFetchJob)
            .options(selectinload(PriceFetchJob.platform))
            .order_by(PriceFetchJob.created_at.desc())
            .limit(limit)
        )
    )
    return [_job_out(j) for j in jobs]


# --- Management: orders -------------------------------------------------------


@router.get("/orders", response_model=list[AdminOrderSummaryOut])
def list_orders(
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern="^(placed|confirmed|shipped|delivered|cancelled)$",
    ),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    stmt = (
        select(Order)
        .options(
            selectinload(Order.user),
            selectinload(Order.sub_orders).selectinload(VendorSubOrder.vendor),
        )
        .order_by(Order.placed_at.desc())
    )
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    orders = db.scalars(stmt).unique()
    return [
        AdminOrderSummaryOut(
            id=o.id,
            customer_name=o.user.name,
            customer_email=o.user.email,
            status=o.status,
            payment_status=o.payment_status,
            total_amount=o.total_amount,
            placed_at=o.placed_at,
            vendor_stores=sorted({s.vendor.store_name for s in o.sub_orders}),
            sub_order_count=len(o.sub_orders),
        )
        for o in orders
    ]


@router.get("/orders/{order_id}", response_model=AdminOrderDetailOut)
def get_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    order = _load_order(db, order_id)
    if order is None:
        raise not_found("Order not found")
    detail = AdminOrderDetailOut(
        **_order_out(order).model_dump(),
        customer_name=order.user.name,
        customer_email=order.user.email,
    )
    return detail


@router.post("/orders/{order_id}/cancel", response_model=AdminOrderDetailOut)
def cancel_order_admin(
    order_id: uuid.UUID,
    payload: CancelIn | None = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Admin cancellation — same reversal service as the customer
    path (stock restored, commission zeroed, refund issued)."""
    order = _load_order(db, order_id)
    if order is None:
        raise not_found("Order not found")
    refunds = cancel_order_service(
        db, order, actor="admin", reason=(payload.reason if payload else None)
    )
    log_admin_action(
        db,
        admin,
        action="order.cancel",
        entity_type="order",
        entity_id=order.id,
        detail={
            "reason": payload.reason if payload else None,
            "refunds": len(refunds),
            "refunded_total": str(sum((r.amount for r in refunds), ZERO)),
        },
    )
    db.commit()
    db.expire_all()  # the service committed; drop cached relationships
    order = _load_order(db, order_id)
    return AdminOrderDetailOut(
        **_order_out(order).model_dump(),
        customer_name=order.user.name,
        customer_email=order.user.email,
    )


# --- Management: products -----------------------------------------------------


def _admin_product_out(db: Session, product: Product) -> AdminProductOut:
    platform = own_platform(db)
    own_price = next(
        (p for p in product.prices if platform and p.platform_id == platform.id),
        None,
    )
    return AdminProductOut(
        id=product.id,
        name=product.name,
        brand=product.brand,
        image_url=(own_price.image_url if own_price else None) or product.image_url,
        quantity_label=product.quantity_label,
        category=product.category.name if product.category else None,
        category_id=product.category_id,
        vendor_store=product.vendor.store_name if product.vendor else None,
        vendor_id=product.vendor_id,
        price=own_price.price if own_price else None,
        mrp=own_price.mrp if own_price else None,
        stock_qty=product.inventory.stock_qty if product.inventory else None,
        is_active=product.is_active,
    )


def _load_any_product(db: Session, product_id: uuid.UUID) -> Product:
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(
            selectinload(Product.prices).selectinload(ProductPrice.platform),
            selectinload(Product.category),
            selectinload(Product.inventory),
            selectinload(Product.vendor),
        )
    )
    if product is None:
        raise not_found("Product not found")
    return product


@router.get("/products", response_model=list[AdminProductOut])
def list_products(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    products = db.scalars(
        select(Product)
        .options(
            selectinload(Product.prices).selectinload(ProductPrice.platform),
            selectinload(Product.category),
            selectinload(Product.inventory),
            selectinload(Product.vendor),
        )
        .order_by(Product.name)
    ).unique()
    return [_admin_product_out(db, p) for p in products]


@router.patch("/products/{product_id}", response_model=AdminProductOut)
def update_product(
    product_id: uuid.UUID,
    payload: AdminProductUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Admin edit of ANY vendor's product — same write paths as the
    vendor panel (own-platform price row + inventory), minus the
    ownership and approval gates."""
    product = _load_any_product(db, product_id)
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
                delivery_eta_minutes=15,  # own-platform promise (seed value)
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
            record_price_history(db, price_row, changed_by_user_id=admin.id)

    if "stock_qty" in data or "low_stock_threshold" in data:
        if product.inventory is None:
            product.inventory = Inventory(product_id=product.id, stock_qty=0)
            db.add(product.inventory)
        if data.get("stock_qty") is not None:
            product.inventory.stock_qty = data["stock_qty"]
            platform = own_platform(db)
            price_row = next(
                (p for p in product.prices if p.platform_id == platform.id), None
            )
            if price_row is not None:
                price_row.in_stock = data["stock_qty"] > 0
        if data.get("low_stock_threshold") is not None:
            product.inventory.low_stock_threshold = data["low_stock_threshold"]

    log_admin_action(
        db,
        admin,
        action="product.update",
        entity_type="product",
        entity_id=product.id,
        detail={"name": product.name, "fields": sorted(data.keys())},
    )
    db.commit()
    return _admin_product_out(db, _load_any_product(db, product_id))


@router.delete("/products/{product_id}")
def delete_product(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    product = _load_any_product(db, product_id)
    detail = {
        "name": product.name,
        "vendor_store": product.vendor.store_name if product.vendor else None,
    }
    delete_product_safely(db, product)
    log_admin_action(
        db, admin, action="product.delete", entity_type="product",
        entity_id=product_id, detail=detail,
    )
    db.commit()
    return {"status": "deleted", "product_id": str(product_id)}


# --- Management: categories ---------------------------------------------------

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(name: str) -> str:
    return _SLUG_RE.sub("-", name.lower()).strip("-")


def _category_out(db: Session, category: Category) -> AdminCategoryOut:
    product_count = db.scalar(
        select(func.count(Product.id)).where(Product.category_id == category.id)
    )
    return AdminCategoryOut(
        id=category.id,
        name=category.name,
        slug=category.slug,
        product_count=product_count or 0,
    )


def _check_category_unique(
    db: Session, name: str, slug: str, exclude_id: uuid.UUID | None = None
) -> None:
    stmt = select(Category).where((Category.name == name) | (Category.slug == slug))
    if exclude_id is not None:
        stmt = stmt.where(Category.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise conflict(
            "A category with this name or slug already exists",
            code="category_exists",
        )


@router.get("/categories", response_model=list[AdminCategoryOut])
def list_categories(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    categories = db.scalars(select(Category).order_by(Category.name))
    return [_category_out(db, c) for c in categories]


@router.post(
    "/categories",
    response_model=AdminCategoryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: CategoryIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    slug = payload.slug or _slugify(payload.name)
    _check_category_unique(db, payload.name, slug)
    category = Category(name=payload.name, slug=slug)
    db.add(category)
    db.flush()
    log_admin_action(
        db,
        admin,
        action="category.create",
        entity_type="category",
        entity_id=category.id,
        detail={"name": category.name, "slug": category.slug},
    )
    db.commit()
    db.refresh(category)
    return _category_out(db, category)


@router.patch("/categories/{category_id}", response_model=AdminCategoryOut)
def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    category = db.get(Category, category_id)
    if category is None:
        raise not_found("Category not found")
    data = payload.model_dump(exclude_unset=True)
    new_name = data.get("name", category.name)
    new_slug = data.get("slug", category.slug)
    _check_category_unique(db, new_name, new_slug, exclude_id=category.id)
    previous = {"name": category.name, "slug": category.slug}
    category.name = new_name
    category.slug = new_slug
    log_admin_action(
        db,
        admin,
        action="category.update",
        entity_type="category",
        entity_id=category.id,
        detail={"from": previous, "to": {"name": new_name, "slug": new_slug}},
    )
    db.commit()
    db.refresh(category)
    return _category_out(db, category)


@router.delete("/categories/{category_id}")
def delete_category(
    category_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    """Deleting a category detaches its products (category becomes
    'uncategorised') rather than deleting the products themselves."""
    category = db.get(Category, category_id)
    if category is None:
        raise not_found("Category not found")
    detail = {"name": category.name, "slug": category.slug}
    db.execute(
        update(Product)
        .where(Product.category_id == category_id)
        .values(category_id=None)
    )
    db.delete(category)
    log_admin_action(
        db, admin, action="category.delete", entity_type="category",
        entity_id=category_id, detail=detail,
    )
    db.commit()
    return {"status": "deleted", "category_id": str(category_id)}


# --- Management: deliveries (gap #1) ------------------------------------------
# Admin assigns partners (or reassigns before pickup), watches the
# whole board, and reconciles COD cash: a partner's pending amount is
# what they have collected at doors and not yet handed over.


def _partner_cod_pending(db: Session, partner_id: uuid.UUID) -> Decimal:
    return (
        db.scalar(
            select(func.coalesce(func.sum(Delivery.cod_amount), 0)).where(
                Delivery.partner_id == partner_id,
                Delivery.cod_collected.is_(True),
                Delivery.cod_remitted_at.is_(None),
            )
        )
        or ZERO
    )


@router.get("/delivery-partners", response_model=list[DeliveryPartnerOut])
def list_delivery_partners(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    partners = list(
        db.scalars(
            select(User).where(User.role == "delivery").order_by(User.name)
        )
    )
    rows = []
    for partner in partners:
        active = db.scalar(
            select(func.count(Delivery.id)).where(
                Delivery.partner_id == partner.id,
                Delivery.status.in_(
                    ("assigned", "picked_up", "out_for_delivery")
                ),
            )
        )
        rows.append(
            DeliveryPartnerOut(
                id=partner.id,
                name=partner.name,
                email=partner.email,
                phone=partner.phone,
                active_deliveries=active or 0,
                cod_pending=_partner_cod_pending(db, partner.id),
            )
        )
    return rows


@router.get("/deliveries", response_model=list[DeliveryOut])
def list_deliveries(
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern=(
            "^(awaiting_assignment|assigned|picked_up|out_for_delivery|"
            "delivered|cancelled)$"
        ),
    ),
    partner_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    stmt = select(Delivery).order_by(Delivery.created_at.desc())
    if status_filter:
        stmt = stmt.where(Delivery.status == status_filter)
    if partner_id:
        stmt = stmt.where(Delivery.partner_id == partner_id)
    # One eager query instead of a per-row reload (final deep-dive
    # B-2), bounded so the board cannot grow without limit.
    stmt = _eager(stmt).limit(200)
    return [delivery_out(d) for d in db.scalars(stmt).unique()]


@router.post("/deliveries/{delivery_id}/assign", response_model=DeliveryOut)
def assign(
    delivery_id: uuid.UUID,
    payload: AssignDeliveryIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    delivery = _load_delivery(db, delivery_id)
    if delivery is None:
        raise not_found("Delivery not found")
    partner = db.get(User, payload.partner_user_id)
    if partner is None or partner.role != "delivery" or not partner.is_active:
        raise not_found("Delivery partner not found")
    delivery = assign_delivery(db, delivery, partner)
    log_admin_action(
        db,
        admin,
        action="delivery.assign",
        entity_type="delivery",
        entity_id=delivery.id,
        detail={"partner_name": partner.name, "partner_id": str(partner.id)},
    )
    db.commit()
    return delivery_out(_load_delivery(db, delivery.id))


@router.get("/deliveries/cod-summary", response_model=list[CodSummaryRow])
def cod_summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    rows = db.execute(
        select(
            Delivery.partner_id,
            func.count(Delivery.id),
            func.coalesce(func.sum(Delivery.cod_amount), 0),
        )
        .where(
            Delivery.cod_collected.is_(True),
            Delivery.cod_remitted_at.is_(None),
            Delivery.partner_id.is_not(None),
        )
        .group_by(Delivery.partner_id)
    ).all()
    summary = []
    for partner_id, count, pending in rows:
        partner = db.get(User, partner_id)
        summary.append(
            CodSummaryRow(
                partner_id=partner_id,
                partner_name=partner.name if partner else "Unknown",
                deliveries=count,
                cod_pending=pending or ZERO,
            )
        )
    return summary


# --- Audit log (gap #9) --------------------------------------------------------


@router.get("/audit-log", response_model=list[AuditLogOut])
def audit_log(
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    stmt = (
        select(AdminAuditLog)
        .options(selectinload(AdminAuditLog.admin))
        .order_by(AdminAuditLog.created_at.desc())
        .limit(limit)
    )
    if action:
        stmt = stmt.where(AdminAuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AdminAuditLog.entity_type == entity_type)
    return [
        AuditLogOut(
            id=entry.id,
            admin_name=entry.admin.name,
            admin_email=entry.admin.email,
            action=entry.action,
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            detail=entry.detail,
            created_at=entry.created_at,
        )
        for entry in db.scalars(stmt)
    ]


@router.post("/deliveries/{delivery_id}/cod-remit", response_model=DeliveryOut)
def cod_remit(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    """Mark one delivery's collected cash as handed over by the
    partner (removes it from the COD pending figures)."""
    delivery = _load_delivery(db, delivery_id)
    if delivery is None:
        raise not_found("Delivery not found")
    if not delivery.cod_collected:
        raise conflict(
            "No collected cash is recorded for this delivery",
            code="cod_not_collected",
        )
    if delivery.cod_remitted_at is not None:
        raise conflict(
            "This delivery's cash was already remitted", code="cod_already_remitted"
        )
    delivery.cod_remitted_at = utcnow()
    db.commit()
    return delivery_out(_load_delivery(db, delivery.id))
