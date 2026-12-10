"""Customer orders (Task 2): checkout, payment, and order history.

Payments run through the provider layer (app/payments/): card/UPI go
to Hyperswitch when an API key is configured and to the built-in
local test provider otherwise (responses carry test_mode so the UI
labels it); 'test' is an instant-success method gated to the seeded
demo accounts; COD is never payable online. See docs/PAYMENTS.md.
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import not_found
from ..db.base import get_db
from ..models.orders import Order, OrderItem, VendorSubOrder
from ..models.users import User, UserCheckoutDetails
from ..models.delivery import Delivery
from ..models.orders import CartItem
from ..payments.service import latest_payment, pay_order, payment_out, refund_out
from ..schemas.commerce import (
    CancelIn,
    CheckoutIn,
    CustomerOrderOut,
    CustomerSubOrderOut,
    OrderItemOut,
    OrderOut,
    PayIn,
    PaymentStatusOut,
    ReorderLineOut,
    ReorderOut,
    ReorderSkippedOut,
    SubOrderOut,
)
from ..schemas.delivery import DeliveryTrackingOut
from ..services.cancellation import cancel_order, cancel_sub_order
from ..services.orders import place_order

router = APIRouter(prefix="/orders", tags=["orders"])


def _items_out(sub: VendorSubOrder) -> list[OrderItemOut]:
    return [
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


def _payments_out(order: Order) -> list:
    return [
        payment_out(p) for p in sorted(order.payments, key=lambda p: p.created_at)
    ]


def _refunds_out(order: Order) -> list:
    return [
        refund_out(r) for r in sorted(order.refunds, key=lambda r: r.created_at)
    ]


def _tracking_out(sub: VendorSubOrder) -> DeliveryTrackingOut | None:
    delivery = sub.delivery
    if delivery is None:
        return None
    return DeliveryTrackingOut(
        status=delivery.status,
        partner_name=delivery.partner.name if delivery.partner else None,
        eta_minutes=delivery.eta_minutes,
        estimated_delivery_at=delivery.estimated_delivery_at,
    )


def _order_eta(order: Order):
    """The order-level promise: the latest of its deliveries' ETAs."""
    etas = [
        sub.delivery.estimated_delivery_at
        for sub in order.sub_orders
        if sub.delivery is not None
    ]
    return max(etas) if etas else None


def _order_out(order: Order) -> OrderOut:
    """Full order view INCLUDING platform economics (commission /
    payout). Admin-facing only — the admin router reuses this builder.
    Customer endpoints must use _customer_order_out (finding F-02)."""
    sub_orders: list[SubOrderOut] = []
    for sub in sorted(order.sub_orders, key=lambda s: s.created_at):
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
                items=_items_out(sub),
                delivery=_tracking_out(sub),
            )
        )
    return OrderOut(
        id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        total_amount=order.total_amount,
        delivery_fee=order.delivery_fee,
        refunded_amount=order.refunded_amount,
        address_snapshot=order.address_snapshot,
        placed_at=order.placed_at,
        estimated_delivery_at=_order_eta(order),
        sub_orders=sub_orders,
        payments=_payments_out(order),
        refunds=_refunds_out(order),
    )


def _customer_order_out(order: Order) -> CustomerOrderOut:
    """The customer's own view of their order: no commission rate /
    amount and no vendor payout (finding F-02)."""
    return CustomerOrderOut(
        id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        total_amount=order.total_amount,
        delivery_fee=order.delivery_fee,
        refunded_amount=order.refunded_amount,
        address_snapshot=order.address_snapshot,
        placed_at=order.placed_at,
        estimated_delivery_at=_order_eta(order),
        sub_orders=[
            CustomerSubOrderOut(
                id=sub.id,
                vendor_id=sub.vendor_id,
                vendor_store=sub.vendor.store_name,
                subtotal=sub.subtotal,
                status=sub.status,
                items=_items_out(sub),
                delivery=_tracking_out(sub),
            )
            for sub in sorted(order.sub_orders, key=lambda s: s.created_at)
        ],
        payments=_payments_out(order),
        refunds=_refunds_out(order),
    )


def _order_options():
    """The full order graph as eager-load options — shared by the
    single-order load and the list (final deep-dive B-1: the list
    used to re-load every order row-by-row, ~7 s live for 54)."""
    return (
        selectinload(Order.sub_orders).selectinload(VendorSubOrder.items)
        .selectinload(OrderItem.product),
        selectinload(Order.sub_orders).selectinload(VendorSubOrder.vendor),
        selectinload(Order.sub_orders).selectinload(VendorSubOrder.commission),
        selectinload(Order.sub_orders)
        .selectinload(VendorSubOrder.delivery)
        .selectinload(Delivery.partner),
        selectinload(Order.payments),
        selectinload(Order.refunds),
    )


def _load_order(db: Session, order_id: uuid.UUID) -> Order | None:
    return db.scalar(
        select(Order).where(Order.id == order_id).options(*_order_options())
    )


def _own_order(db: Session, order_id: uuid.UUID, user: User) -> Order:
    order = _load_order(db, order_id)
    # Another customer's order is a 404, not a 403: don't leak existence.
    if order is None or order.user_id != user.id:
        raise not_found("Order not found")
    return order


def _resolve_checkout_address(db: Session, user: User, payload: CheckoutIn):
    """The delivery address for a checkout: a saved address-book
    entry by id (the customer's own — anyone else's is a 404), or
    the one-off address in the payload."""
    from ..core.errors import bad_request
    from ..models.users import UserAddress
    from ..schemas.commerce import AddressIn

    if payload.address_id is not None:
        saved = db.get(UserAddress, payload.address_id)
        if saved is None or saved.user_id != user.id:
            raise not_found("Address not found")
        return AddressIn(
            name=saved.name,
            phone=saved.phone,
            line1=saved.line1,
            city=saved.city,
            pincode=saved.pincode,
        )
    if payload.address is not None:
        return payload.address
    raise bad_request(
        "Provide a delivery address, or address_id of a saved address",
        code="address_required",
    )


@router.post("", response_model=CustomerOrderOut, status_code=status.HTTP_201_CREATED)
def checkout(
    payload: CheckoutIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    address = _resolve_checkout_address(db, current_user, payload)
    order = place_order(db, current_user, address, payload.payment_method)
    # Persist the delivery details on the account so the next checkout
    # is prefilled (upsert — edited details replace the saved copy).
    details = db.get(UserCheckoutDetails, current_user.id)
    if details is None:
        details = UserCheckoutDetails(user_id=current_user.id)
        db.add(details)
    details.name = address.name
    details.phone = address.phone
    details.line1 = address.line1
    details.city = address.city
    details.pincode = address.pincode
    db.commit()
    return _customer_order_out(_load_order(db, order.id))


@router.post("/{order_id}/pay", response_model=CustomerOrderOut)
def confirm_payment(
    order_id: uuid.UUID,
    payload: PayIn | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    """Pay (or retry) an order's outstanding payment.

    Card/UPI orders take the instrument in the body and run through
    the active payment provider; a failed attempt stays on the order
    and calling this again retries with a fresh attempt. COD orders
    are rejected; the demo-only 'test' method needs no instrument and
    is gated server-side to demo accounts.
    """
    order = _own_order(db, order_id, current_user)
    pay_order(db, order, current_user, payload or PayIn())
    return _customer_order_out(_load_order(db, order.id))


@router.get("/{order_id}/payment", response_model=PaymentStatusOut)
def payment_status(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    """The order's latest payment attempt, incl. provider + test_mode."""
    order = _own_order(db, order_id, current_user)
    payment = latest_payment(order)
    return PaymentStatusOut(
        order_id=order.id,
        order_payment_status=order.payment_status,
        payment=payment_out(payment) if payment else None,
    )


@router.post("/{order_id}/cancel", response_model=CustomerOrderOut)
def cancel_my_order(
    order_id: uuid.UUID,
    payload: CancelIn | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    """Cancel the whole order (every sub-order still in the cancel
    window: placed/confirmed). Stock, commission and payment are
    reversed by the cancellation service; a shipped order is a 409."""
    order = _own_order(db, order_id, current_user)
    cancel_order(
        db, order, actor="customer", reason=(payload.reason if payload else None)
    )
    db.expire_all()  # the service committed; drop cached relationships
    return _customer_order_out(_load_order(db, order.id))


@router.post(
    "/{order_id}/sub-orders/{sub_order_id}/cancel",
    response_model=CustomerOrderOut,
)
def cancel_my_sub_order(
    order_id: uuid.UUID,
    sub_order_id: uuid.UUID,
    payload: CancelIn | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    """Cancel ONE vendor's slice of a multi-vendor order (partial
    cancellation): only that subtotal is refunded; the rest of the
    order — and the delivery fee — stays live."""
    order = _own_order(db, order_id, current_user)
    sub = next((s for s in order.sub_orders if s.id == sub_order_id), None)
    if sub is None:
        raise not_found("Sub-order not found")
    cancel_sub_order(
        db, sub, actor="customer", reason=(payload.reason if payload else None)
    )
    db.expire_all()
    return _customer_order_out(_load_order(db, order.id))


@router.post("/{order_id}/reorder", response_model=ReorderOut)
def reorder(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    """'Order again': put a past order's items back in the cart at
    TODAY's prices. Items that are no longer sellable or are out of
    stock are reported in `skipped` instead of failing the whole
    reorder; quantities merge with what's already in the cart and
    are capped at available stock."""
    from ..services.pricing import is_sellable, own_platform_price
    from .cart import _cart_out, _get_or_create_cart, _load_product

    order = _own_order(db, order_id, current_user)
    cart = _get_or_create_cart(db, current_user)
    in_cart = {item.product_id: item for item in cart.items}
    added: list[ReorderLineOut] = []
    skipped: list[ReorderSkippedOut] = []

    for item in sorted(order.items, key=lambda i: i.created_at):
        product = _load_product(db, item.product_id)
        name = item.product.name if item.product else "An item"
        if product is None or not is_sellable(product):
            skipped.append(
                ReorderSkippedOut(name=name, reason="No longer sold on QuickKart")
            )
            continue
        if own_platform_price(db, product.id) is None:
            skipped.append(
                ReorderSkippedOut(name=name, reason="No longer sold on QuickKart")
            )
            continue
        stock = product.inventory.stock_qty if product.inventory else 0
        existing = in_cart.get(product.id)
        already = existing.qty if existing else 0
        can_add = min(item.qty, stock - already)
        if can_add <= 0:
            skipped.append(ReorderSkippedOut(name=name, reason="Out of stock"))
            continue
        if existing:
            existing.qty += can_add
        else:
            new_item = CartItem(cart_id=cart.id, product_id=product.id, qty=can_add)
            db.add(new_item)
            in_cart[product.id] = new_item
        added.append(
            ReorderLineOut(product_id=product.id, name=product.name, qty=can_add)
        )
        if can_add < item.qty:
            skipped.append(
                ReorderSkippedOut(
                    name=name,
                    reason=f"Only {can_add} of {item.qty} available",
                )
            )
    db.commit()
    db.refresh(cart)
    return ReorderOut(cart=_cart_out(db, cart), added=added, skipped=skipped)


@router.get("", response_model=list[CustomerOrderOut])
def list_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == current_user.id)
        .order_by(Order.placed_at.desc())
        .options(*_order_options())
    ).unique()
    return [_customer_order_out(o) for o in orders]


@router.get("/{order_id}", response_model=CustomerOrderOut)
def get_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    return _customer_order_out(_own_order(db, order_id, current_user))
