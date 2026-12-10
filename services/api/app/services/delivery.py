"""Delivery assignment, partner transitions and the per-order ETA
(real-world gaps #1 and #10).

Assignment model (kept deliberately simple, both paths supported):
an admin assigns a partner to a waiting delivery, OR a partner
self-assigns by accepting from the unassigned pool. Either way the
delivery then belongs to exactly one partner, who drives it
assigned → picked_up → out_for_delivery → delivered.

Partner transitions mirror into the sub-order so every other view
stays consistent: picked_up ⇒ sub-order 'shipped' (the store handed
the parcel over — pickup from a still-'placed' sub-order implies
confirmation), delivered ⇒ sub-order 'delivered' + parent rollup.
"""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.errors import conflict, forbidden
from ..models.common import utcnow
from ..models.delivery import Delivery
from ..models.orders import Order, VendorSubOrder
from ..models.users import User, Vendor
from ..schemas.commerce import AddressIn
from .orders import sync_parent_status
from .pricing import money

# Minutes the store needs to pack an order before the rider leaves.
PREP_MINUTES = 10


def estimate_eta_minutes(
    vendor: Vendor, *, pincode: str | None, city: str | None
) -> int:
    """Placement-time ETA (gap #10): prep time + a simple distance
    proxy from the vendor's store address (gap #7) to the delivery
    address — same pincode is a short hop, same city a medium one,
    anywhere else the longest standard slot, and a vendor who has
    not set an address gets the conservative default (we cannot
    promise better without knowing where they ship from)."""
    if vendor.pincode and pincode and vendor.pincode == pincode:
        travel = 10
    elif (
        vendor.city
        and city
        and vendor.city.strip().lower() == city.strip().lower()
    ):
        travel = 20
    elif vendor.address_line or vendor.city or vendor.pincode:
        travel = 30
    else:
        travel = 35
    return PREP_MINUTES + travel


def create_deliveries_for_order(
    db: Session, order: Order, *, is_cod: bool
) -> list[Delivery]:
    """Create the awaiting-assignment delivery for every sub-order of
    a freshly placed order, each with its own ETA. For COD orders the
    full payable amount rides on the FIRST delivery — that partner
    collects the cash once, at whichever door it is handed over."""
    address = AddressIn(**(order.address_snapshot or {}))
    subs = list(
        db.scalars(
            select(VendorSubOrder)
            .where(VendorSubOrder.order_id == order.id)
            .order_by(VendorSubOrder.created_at)
            .options(selectinload(VendorSubOrder.vendor))
        )
    )
    deliveries: list[Delivery] = []
    for index, sub in enumerate(subs):
        eta = estimate_eta_minutes(
            sub.vendor, pincode=address.pincode, city=address.city
        )
        delivery = Delivery(
            sub_order_id=sub.id,
            order_id=order.id,
            status="awaiting_assignment",
            eta_minutes=eta,
            estimated_delivery_at=order.placed_at + timedelta(minutes=eta),
            cod_amount=money(order.total_amount)
            if is_cod and index == 0
            else Decimal("0"),
        )
        db.add(delivery)
        deliveries.append(delivery)
    db.flush()
    return deliveries


def assign_delivery(db: Session, delivery: Delivery, partner: User) -> Delivery:
    """Admin assignment (or reassignment before pickup)."""
    if delivery.status not in ("awaiting_assignment", "assigned"):
        raise conflict(
            f"A delivery in state '{delivery.status}' cannot be (re)assigned",
            code="delivery_not_assignable",
        )
    delivery.partner_id = partner.id
    delivery.status = "assigned"
    delivery.assigned_at = utcnow()
    db.commit()
    db.refresh(delivery)
    return delivery


def accept_delivery(db: Session, delivery: Delivery, partner: User) -> Delivery:
    """Partner self-assignment from the unassigned pool."""
    # Lock the row before the availability check so two partners
    # accepting in the same instant cannot both pass it (the second
    # waits, re-reads, and gets the 409). No-op on SQLite.
    db.scalar(
        select(Delivery).where(Delivery.id == delivery.id).with_for_update()
    )
    db.refresh(delivery)
    if delivery.status != "awaiting_assignment" or delivery.partner_id is not None:
        raise conflict(
            "This delivery is no longer available to accept",
            code="delivery_not_available",
        )
    delivery.partner_id = partner.id
    delivery.status = "assigned"
    delivery.assigned_at = utcnow()
    db.commit()
    db.refresh(delivery)
    return delivery


# The partner-driven state machine: current status -> the one
# transition the partner may perform from it.
_NEXT_STEP = {
    "assigned": "picked_up",
    "picked_up": "out_for_delivery",
    "out_for_delivery": "delivered",
}


def partner_advance(
    db: Session,
    delivery: Delivery,
    partner: User,
    target: str,
    *,
    cod_collected: bool = False,
) -> Delivery:
    """Move a delivery one step along the partner flow, mirroring
    the sub-order status and the parent rollup."""
    if delivery.partner_id != partner.id:
        raise forbidden(
            "This delivery is assigned to another partner",
            code="not_your_delivery",
        )
    expected = _NEXT_STEP.get(delivery.status)
    if expected is None or target != expected:
        raise conflict(
            f"A delivery in state '{delivery.status}' cannot move to "
            f"'{target}'",
            code="invalid_delivery_transition",
        )
    sub: VendorSubOrder = delivery.sub_order
    now = utcnow()
    if target == "picked_up":
        if sub.status in ("cancelled", "delivered"):
            raise conflict(
                f"The order item is '{sub.status}' and cannot be picked up",
                code="sub_order_not_pickable",
            )
        delivery.status = "picked_up"
        delivery.picked_up_at = now
        sub.status = "shipped"
    elif target == "out_for_delivery":
        delivery.status = "out_for_delivery"
        delivery.out_for_delivery_at = now
    elif target == "delivered":
        if delivery.cod_amount > 0 and not cod_collected:
            raise conflict(
                "This is a cash-on-delivery order: confirm the cash "
                "was collected before marking it delivered",
                code="cod_not_collected",
            )
        delivery.status = "delivered"
        delivery.delivered_at = now
        if delivery.cod_amount > 0:
            delivery.cod_collected = True
        sub.status = "delivered"
    sync_parent_status(db, delivery.order)
    db.commit()
    db.refresh(delivery)
    return delivery
