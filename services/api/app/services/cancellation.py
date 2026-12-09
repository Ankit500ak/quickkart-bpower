"""Order cancellation with full money reversal (real-world gaps
#2 and #3).

The cancel window comes straight from the fulfilment state machine:
a sub-order may be cancelled while it is 'placed' or 'confirmed' —
once it has shipped, the parcel is physically with the delivery
partner and cancellation is refused (409). The customer cancels a
whole order or a single vendor's sub-order; the vendor and the admin
cancel through the same service, so every path reverses money
identically:

1. Stock is restored (and the own-platform price row flips back to
   in_stock, mirroring the vendor panel's stock sync).
2. Commission is reversed: the sub-order's commission/payout figures
   and the commissions ledger row are zeroed and stamped
   `reversed_at`, so settlements exclude the cancelled slice by
   construction. If the row was already settled, the reversal is a
   clawback (the audit log records it — see the admin cancel hook).
3. The delivery (if any) is cancelled so no partner is sent to pick
   up a dead order.
4. The customer is refunded through the payment layer for what they
   actually paid for this slice: the sub-order subtotal, plus the
   delivery fee when this cancellation leaves no active sub-order
   (the fee bought a delivery that will now never happen). Partial
   cancellation of a multi-vendor order therefore refunds exactly
   the cancelled vendor's subtotal — never the fee, never another
   vendor's slice.

Reconciliation after any cancellation:
    order.refunded_amount == sum(succeeded refunds)
    remaining sub-orders keep commission + payout == subtotal
    cancelled sub-orders have commission == payout == 0
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import conflict
from ..models.catalog import Inventory
from ..models.common import utcnow
from ..models.orders import Order, Refund, VendorSubOrder
from ..payments.service import refund_order_amount
from .orders import sync_parent_status
from .pricing import money, own_platform_price

# The cancel window: the states from which the vendor state machine
# itself allows a 'cancelled' transition.
CANCELLABLE_STATUSES = ("placed", "confirmed")


def _restore_stock(db: Session, sub: VendorSubOrder) -> None:
    for item in sub.items:
        inventory = db.scalar(
            select(Inventory).where(Inventory.product_id == item.product_id)
        )
        if inventory is None:
            continue
        inventory.stock_qty += item.qty
        if inventory.stock_qty > 0:
            price_row = own_platform_price(db, item.product_id)
            if price_row is not None:
                price_row.in_stock = True


def _reverse_commission(sub: VendorSubOrder) -> bool:
    """Zero the money split for a cancelled sub-order. Returns True
    when the ledger row had already been settled (a clawback)."""
    clawback = False
    commission = sub.commission
    if commission is not None and commission.reversed_at is None:
        clawback = commission.settled
        commission.gross_amount = Decimal("0")
        commission.commission_amount = Decimal("0")
        commission.payout_amount = Decimal("0")
        commission.reversed_at = utcnow()
    sub.commission_amount = Decimal("0")
    sub.vendor_payout = Decimal("0")
    return clawback


def _fee_already_refunded(order: Order) -> bool:
    return any(
        r.breakdown and r.breakdown.get("delivery_fee")
        for r in order.refunds
        if r.status in ("succeeded", "pending_manual", "processing")
    )


def _refund_for_cancellation(
    db: Session, order: Order, sub: VendorSubOrder, *, reason: str
) -> Refund | None:
    """Refund what this cancellation owes the customer, if anything.

    Nothing is owed when the order was never paid and is not COD
    (e.g. an unpaid card attempt). COD orders get a pending_manual
    record via the payment layer; paid orders refund online."""
    has_cod = any(p.method == "cod" for p in order.payments)
    if order.payment_status not in ("paid", "refunded") and not has_cod:
        return None
    others_active = any(
        s.id != sub.id and s.status != "cancelled" for s in order.sub_orders
    )
    amount = money(sub.subtotal)
    breakdown: dict[str, str] = {"items": str(money(sub.subtotal))}
    if not others_active and order.delivery_fee > 0 and not _fee_already_refunded(order):
        amount = money(amount + order.delivery_fee)
        breakdown["delivery_fee"] = str(money(order.delivery_fee))
    if amount <= 0:
        return None
    return refund_order_amount(
        db,
        order,
        amount=amount,
        reason=reason,
        sub_order_id=sub.id,
        breakdown=breakdown,
    )


def cancel_sub_order(
    db: Session, sub: VendorSubOrder, *, actor: str, reason: str | None = None
) -> Refund | None:
    """Cancel one sub-order with full reversal. `actor` is
    'customer' | 'vendor' | 'admin' (recorded in the refund reason).
    Returns the refund row created, if any."""
    if sub.status not in CANCELLABLE_STATUSES:
        raise conflict(
            f"A '{sub.status}' sub-order can no longer be cancelled — "
            "cancellation is only possible before it ships",
            code="order_not_cancellable",
        )
    order = sub.order
    note = reason or f"Cancelled by {actor}"

    _restore_stock(db, sub)
    _reverse_commission(sub)
    if sub.delivery is not None and sub.delivery.status != "delivered":
        sub.delivery.status = "cancelled"
    sub.status = "cancelled"
    sync_parent_status(db, order)
    db.flush()
    # refund_order_amount commits; when it creates nothing we still
    # need our own commit for the reversal above.
    refund = _refund_for_cancellation(db, order, sub, reason=note)
    if refund is None:
        db.commit()
    return refund


def cancel_order(
    db: Session, order: Order, *, actor: str, reason: str | None = None
) -> list[Refund]:
    """Cancel every still-cancellable sub-order of an order. Refuses
    (409) when nothing on the order can be cancelled any more."""
    targets = [s for s in order.sub_orders if s.status in CANCELLABLE_STATUSES]
    if not targets:
        raise conflict(
            "This order can no longer be cancelled — it has shipped "
            "or already finished",
            code="order_not_cancellable",
        )
    refunds: list[Refund] = []
    for sub in targets:
        refund = cancel_sub_order(db, sub, actor=actor, reason=reason)
        if refund is not None:
            refunds.append(refund)
    return refunds
