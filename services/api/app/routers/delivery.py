"""Delivery partner API (real-world gap #1): the unassigned pool,
my deliveries, and the pickup → out-for-delivery → delivered flow.

Every route requires role='delivery'. A partner can only advance
deliveries assigned to themselves (the service raises 403
otherwise); accepting is the only way to take a pooled delivery.
"""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import not_found
from ..db.base import get_db
from ..models.delivery import Delivery
from ..models.orders import Order, OrderItem, VendorSubOrder
from ..models.users import User
from ..schemas.delivery import DeliverIn, DeliveryItemOut, DeliveryOut
from ..services.delivery import accept_delivery, partner_advance

router = APIRouter(prefix="/delivery", tags=["delivery"])


def _load_delivery(db: Session, delivery_id: uuid.UUID) -> Delivery | None:
    return db.scalar(
        select(Delivery)
        .where(Delivery.id == delivery_id)
        .options(
            selectinload(Delivery.sub_order)
            .selectinload(VendorSubOrder.items)
            .selectinload(OrderItem.product),
            selectinload(Delivery.sub_order).selectinload(VendorSubOrder.vendor),
            selectinload(Delivery.order).selectinload(Order.user),
            selectinload(Delivery.partner),
        )
    )


def _get_delivery(db: Session, delivery_id: uuid.UUID) -> Delivery:
    delivery = _load_delivery(db, delivery_id)
    if delivery is None:
        raise not_found("Delivery not found")
    return delivery


def delivery_out(delivery: Delivery) -> DeliveryOut:
    """Shared builder — the admin router reuses it so both audiences
    read the same record."""
    sub = delivery.sub_order
    order = delivery.order
    return DeliveryOut(
        id=delivery.id,
        sub_order_id=delivery.sub_order_id,
        order_id=delivery.order_id,
        vendor_store=sub.vendor.store_name,
        partner_id=delivery.partner_id,
        partner_name=delivery.partner.name if delivery.partner else None,
        status=delivery.status,
        eta_minutes=delivery.eta_minutes,
        estimated_delivery_at=delivery.estimated_delivery_at,
        assigned_at=delivery.assigned_at,
        picked_up_at=delivery.picked_up_at,
        out_for_delivery_at=delivery.out_for_delivery_at,
        delivered_at=delivery.delivered_at,
        cod_amount=delivery.cod_amount,
        cod_collected=delivery.cod_collected,
        cod_remitted_at=delivery.cod_remitted_at,
        customer_name=order.user.name,
        customer_city=(order.address_snapshot or {}).get("city"),
        address_snapshot=order.address_snapshot,
        items=[
            DeliveryItemOut(
                name=item.product.name,
                quantity_label=item.product.quantity_label,
                qty=item.qty,
            )
            for item in sub.items
        ],
    )


def _list(db: Session, stmt) -> list[DeliveryOut]:
    deliveries = db.scalars(stmt.order_by(Delivery.created_at.desc())).unique()
    return [delivery_out(_load_delivery(db, d.id)) for d in deliveries]


@router.get("/available", response_model=list[DeliveryOut])
def available(
    db: Session = Depends(get_db),
    _: User = Depends(require_role("delivery")),
):
    """The unassigned pool: deliveries waiting for a partner."""
    return _list(
        db,
        select(Delivery).where(
            Delivery.status == "awaiting_assignment",
            Delivery.partner_id.is_(None),
        ),
    )


@router.get("/mine", response_model=list[DeliveryOut])
def mine(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("delivery")),
):
    return _list(db, select(Delivery).where(Delivery.partner_id == current_user.id))


@router.post("/{delivery_id}/accept", response_model=DeliveryOut)
def accept(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("delivery")),
):
    delivery = accept_delivery(db, _get_delivery(db, delivery_id), current_user)
    return delivery_out(_load_delivery(db, delivery.id))


@router.post("/{delivery_id}/pickup", response_model=DeliveryOut)
def pickup(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("delivery")),
):
    delivery = partner_advance(
        db, _get_delivery(db, delivery_id), current_user, "picked_up"
    )
    return delivery_out(_load_delivery(db, delivery.id))


@router.post("/{delivery_id}/out-for-delivery", response_model=DeliveryOut)
def out_for_delivery(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("delivery")),
):
    delivery = partner_advance(
        db, _get_delivery(db, delivery_id), current_user, "out_for_delivery"
    )
    return delivery_out(_load_delivery(db, delivery.id))


@router.post("/{delivery_id}/delivered", response_model=DeliveryOut)
def delivered(
    delivery_id: uuid.UUID,
    payload: DeliverIn | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("delivery")),
):
    delivery = partner_advance(
        db,
        _get_delivery(db, delivery_id),
        current_user,
        "delivered",
        cod_collected=bool(payload and payload.cod_collected),
    )
    return delivery_out(_load_delivery(db, delivery.id))
