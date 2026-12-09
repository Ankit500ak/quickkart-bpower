"""Admin panel API (Task 2): vendor approvals, settlements, overview.

Every route is behind require_role("admin") — a customer or vendor token
gets a real 403 from the API, not just a hidden menu item (REVIEW
probe 7). Approval flips `vendors.status`, which is the same flag the
marketplace gate and the comparison visibility rule read, so approving a
vendor immediately makes their products public everywhere.

Settlements read the `commissions` ledger written at checkout. Because
each sub-order has exactly one ledger row and
gross == commission + payout per row, the per-vendor figures and the
grand totals reconcile with the orders by construction.
"""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import conflict, not_found
from ..db.base import get_db
from ..models.catalog import Product
from ..models.common import utcnow
from ..models.jobs import PriceFetchJob
from ..models.orders import Commission, Order
from ..models.users import User, Vendor
from ..schemas.admin import (
    AdminOverviewOut,
    AdminVendorOut,
    CommissionOut,
    FetchJobOut,
    SettlementsOut,
    SettlementTotalsOut,
    SettlementVendorOut,
)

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


def _set_vendor_status(db: Session, vendor_id: uuid.UUID, status: str) -> Vendor:
    vendor = _load_vendor(db, vendor_id)
    vendor.status = status
    db.commit()
    db.refresh(vendor)
    return vendor


@router.post("/vendors/{vendor_id}/approve", response_model=AdminVendorOut)
def approve_vendor(
    vendor_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    return _vendor_out(db, _set_vendor_status(db, vendor_id, "approved"))


@router.post("/vendors/{vendor_id}/reject", response_model=AdminVendorOut)
def reject_vendor(
    vendor_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    return _vendor_out(db, _set_vendor_status(db, vendor_id, "rejected"))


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
    _: User = Depends(require_role("admin")),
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
    commission.settled = True
    commission.settled_at = utcnow()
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
