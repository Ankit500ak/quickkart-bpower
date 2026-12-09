"""Customer orders (Task 2): checkout, SIMULATED payment confirmation,
and order history.

Payment honesty: there is no real payment gateway. POST /orders/{id}/pay
flips the mock payment row to 'success' so the flow can be demonstrated;
the UI labels it "Simulated payment" and the README says the same.
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import conflict, not_found
from ..db.base import get_db
from ..models.common import utcnow
from ..models.orders import Order, OrderItem, VendorSubOrder
from ..models.users import User, UserCheckoutDetails
from ..schemas.commerce import CheckoutIn, OrderItemOut, OrderOut, PaymentOut, SubOrderOut
from ..services.orders import place_order

router = APIRouter(prefix="/orders", tags=["orders"])


def _order_out(order: Order) -> OrderOut:
    sub_orders: list[SubOrderOut] = []
    for sub in sorted(order.sub_orders, key=lambda s: s.created_at):
        items = [
            OrderItemOut(
                product_id=item.product_id,
                name=item.product.name,
                quantity_label=item.product.quantity_label,
                qty=item.qty,
                unit_price=item.unit_price,
                line_total=item.line_total,
            )
            for item in sub.items
        ]
        sub_orders.append(
            SubOrderOut(
                id=sub.id,
                vendor_id=sub.vendor_id,
                vendor_store=sub.vendor.store_name,
                subtotal=sub.subtotal,
                commission_rate=sub.commission.rate_applied
                if sub.commission
                else sub.vendor.commission_rate,
                commission_amount=sub.commission_amount,
                vendor_payout=sub.vendor_payout,
                status=sub.status,
                items=items,
            )
        )
    return OrderOut(
        id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        total_amount=order.total_amount,
        address_snapshot=order.address_snapshot,
        placed_at=order.placed_at,
        sub_orders=sub_orders,
        payments=[
            PaymentOut(
                id=p.id,
                method=p.method,
                amount=p.amount,
                status=p.status,
                provider_ref=p.provider_ref,
                paid_at=p.paid_at,
            )
            for p in order.payments
        ],
    )


def _load_order(db: Session, order_id: uuid.UUID) -> Order | None:
    return db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.sub_orders).selectinload(VendorSubOrder.items)
            .selectinload(OrderItem.product),
            selectinload(Order.sub_orders).selectinload(VendorSubOrder.vendor),
            selectinload(Order.sub_orders).selectinload(VendorSubOrder.commission),
            selectinload(Order.payments),
        )
    )


def _own_order(db: Session, order_id: uuid.UUID, user: User) -> Order:
    order = _load_order(db, order_id)
    # Another customer's order is a 404, not a 403: don't leak existence.
    if order is None or order.user_id != user.id:
        raise not_found("Order not found")
    return order


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def checkout(
    payload: CheckoutIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    order = place_order(db, current_user, payload.address, payload.payment_method)
    # Persist the delivery details on the account so the next checkout
    # is prefilled (upsert — edited details replace the saved copy).
    details = db.get(UserCheckoutDetails, current_user.id)
    if details is None:
        details = UserCheckoutDetails(user_id=current_user.id)
        db.add(details)
    details.name = payload.address.name
    details.phone = payload.address.phone
    details.line1 = payload.address.line1
    details.city = payload.address.city
    details.pincode = payload.address.pincode
    db.commit()
    return _order_out(_load_order(db, order.id))


@router.post("/{order_id}/pay", response_model=OrderOut)
def confirm_payment(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    """SIMULATED payment confirmation — no real money moves."""
    order = _own_order(db, order_id, current_user)
    payment = next((p for p in order.payments if p.status == "initiated"), None)
    if payment is None:
        raise conflict("This order has no pending payment", code="payment_not_pending")
    if payment.method == "cod":
        # Cash on delivery is settled in cash at the door — the online
        # (simulated) pay endpoint must never flip it to "paid".
        raise conflict(
            "Cash-on-delivery orders are paid in cash at delivery and "
            "cannot be paid online",
            code="cod_not_payable_online",
        )
    payment.status = "success"
    payment.paid_at = utcnow()
    order.payment_status = "paid"
    db.commit()
    return _order_out(_load_order(db, order.id))


@router.get("", response_model=list[OrderOut])
def list_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == current_user.id)
        .order_by(Order.placed_at.desc())
    ).unique()
    return [_order_out(_load_order(db, o.id)) for o in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    return _order_out(_own_order(db, order_id, current_user))
