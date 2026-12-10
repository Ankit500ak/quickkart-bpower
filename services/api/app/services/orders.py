"""Checkout: cart → parent order → per-vendor sub-orders → commissions.

One transaction does all of it:
1. Read the customer's cart; prices are read LIVE from product_prices
   (own platform) at this moment and frozen into order_items.
2. Validate every line: product still sellable (approved vendor, active,
   own-platform price exists) and enough stock.
3. Decrement stock with a conditional UPDATE (stock_qty >= qty) so two
   simultaneous checkouts cannot oversell — the rowcount is the guard.
4. Group lines by vendor → one vendor_sub_orders row per vendor, with
   commission from that vendor's rate, plus the matching commissions
   ledger row.
5. Create the payments row (status 'initiated'; card/UPI are paid
   later through the Hyperswitch payment layer, COD stays pending,
   the demo-only 'test' method is gated below) and clear the cart.

Reconciliation invariant (asserted in tests, REVIEW probe 6):
    order.total_amount == sum(sub_order.subtotal) + order.delivery_fee
    sub_order.commission_amount + sub_order.vendor_payout == subtotal

The delivery fee (services/pricing.delivery_fee_for) is charged on
the items total, added to the order total, and excluded from every
commission/payout figure.
"""

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from ..core.demo import is_demo_user
from ..core.errors import bad_request, conflict, forbidden
from ..models.catalog import Inventory, Product
from ..models.common import utcnow
from ..models.orders import (
    Cart,
    Commission,
    Order,
    OrderItem,
    Payment,
    VendorSubOrder,
)
from ..schemas.commerce import AddressIn
from .pricing import (
    commission_for,
    delivery_fee_for,
    is_sellable,
    money,
    own_platform_price,
)


def place_order(
    db: Session, user, address: AddressIn, payment_method: str
) -> Order:
    # The 'test' payment method (instant success) exists only so the
    # seeded demo accounts can run the flow end to end — reject it
    # here, in the service, so no caller can bypass the gate.
    if payment_method == "test" and not is_demo_user(user):
        raise forbidden(
            "Test payment is available to demo accounts only",
            code="test_payment_demo_only",
        )
    cart = db.scalar(
        select(Cart)
        .where(Cart.user_id == user.id)
        .options(selectinload(Cart.items))
        # Lock the cart row for the whole checkout (final deep-dive
        # storm 6: 6 parallel submits of one cart produced 5 duplicate
        # orders). A concurrent submit now waits, then sees the
        # cleared cart and fails with cart_empty. No-op on SQLite.
        .with_for_update()
    )
    if cart is None or not cart.items:
        raise bad_request("Your cart is empty", code="cart_empty")

    # -- Validate + price every line (prices read live, frozen below). --
    lines: list[tuple[Product, int, Decimal]] = []
    for item in cart.items:
        product = db.scalar(
            select(Product)
            .where(Product.id == item.product_id)
            .options(selectinload(Product.vendor), selectinload(Product.inventory))
        )
        if product is None or not is_sellable(product):
            raise bad_request(
                f"'{item.product_id}' is not available for purchase",
                code="product_not_sellable",
            )
        price_row = own_platform_price(db, product.id)
        if price_row is None:
            raise bad_request(
                f"'{product.name}' is not available for purchase",
                code="product_not_sellable",
            )
        # Inventory is the source of truth for availability at checkout;
        # the price row's in_stock flag mirrors it (vendor updates keep
        # the two in sync).
        stock = product.inventory.stock_qty if product.inventory else 0
        if stock < item.qty or not price_row.in_stock:
            raise conflict(
                f"Only {stock} unit(s) of '{product.name}' left in stock",
                code="insufficient_stock",
            )
        lines.append((product, item.qty, price_row.price))

    # -- Decrement stock with a conditional update (race guard). --
    for product, qty, _ in lines:
        result = db.execute(
            update(Inventory)
            .where(
                Inventory.product_id == product.id,
                Inventory.stock_qty >= qty,
            )
            .values(stock_qty=Inventory.stock_qty - qty)
        )
        if result.rowcount != 1:
            db.rollback()
            raise conflict(
                f"'{product.name}' went out of stock during checkout",
                code="insufficient_stock",
            )

    # -- Group by vendor and split. --
    by_vendor: dict[object, list[tuple[Product, int, Decimal]]] = defaultdict(list)
    for product, qty, unit_price in lines:
        by_vendor[product.vendor_id].append((product, qty, unit_price))

    items_total = money(sum((qty * price for _, qty, price in lines), Decimal("0")))
    fee = delivery_fee_for(items_total)
    total = money(items_total + fee)
    order = Order(
        user_id=user.id,
        status="placed",
        total_amount=total,
        delivery_fee=fee,
        payment_status="pending",
        address_snapshot=address.model_dump(),
        placed_at=utcnow(),
    )
    db.add(order)
    db.flush()  # order.id for the children

    for vendor_id, vendor_lines in by_vendor.items():
        vendor = vendor_lines[0][0].vendor
        subtotal = money(
            sum((qty * price for _, qty, price in vendor_lines), Decimal("0"))
        )
        commission = commission_for(subtotal, vendor.commission_rate)
        payout = money(subtotal - commission)
        sub_order = VendorSubOrder(
            order_id=order.id,
            vendor_id=vendor_id,
            subtotal=subtotal,
            commission_amount=commission,
            vendor_payout=payout,
            status="placed",
        )
        db.add(sub_order)
        db.flush()
        for product, qty, unit_price in vendor_lines:
            db.add(
                OrderItem(
                    order_id=order.id,
                    sub_order_id=sub_order.id,
                    product_id=product.id,
                    qty=qty,
                    unit_price=unit_price,  # frozen at purchase time
                    line_total=money(qty * unit_price),
                )
            )
        db.add(
            Commission(
                sub_order_id=sub_order.id,
                vendor_id=vendor_id,
                rate_applied=vendor.commission_rate,
                gross_amount=subtotal,
                commission_amount=commission,
                payout_amount=payout,
                settled=False,
            )
        )

    # Payment attempt row — paid (or retried) via POST /orders/{id}/pay
    # through the payment provider layer. COD rows carry provider
    # 'cod' from the start; card/UPI rows get their provider fields
    # when the first pay attempt runs.
    db.add(
        Payment(
            order_id=order.id,
            method=payment_method,
            amount=total,
            status="initiated",
            provider="cod" if payment_method == "cod" else None,
        )
    )

    # One delivery per sub-order (gap #1) with its placement-time ETA
    # (gap #10). Local import: services/delivery.py builds on this
    # module's sync_parent_status, so a top-level import would cycle.
    from .delivery import create_deliveries_for_order

    create_deliveries_for_order(db, order, is_cod=(payment_method == "cod"))

    # Clear the cart (items cascade with the cart row's relationship).
    cart.items.clear()
    db.commit()
    db.refresh(order)
    return order


def sync_parent_status(db: Session, order: Order) -> None:
    """Roll the sub-order states up into the parent order's status:
    all delivered -> delivered, all cancelled -> cancelled, anything
    in transit -> shipped, anything confirmed -> confirmed, else
    placed. Shared by the vendor panel, the delivery flow and the
    cancellation flow so every writer computes the parent the same
    way."""
    subs = list(
        db.scalars(select(VendorSubOrder).where(VendorSubOrder.order_id == order.id))
    )
    statuses = {s.status for s in subs}
    if statuses == {"delivered"}:
        order.status = "delivered"
    elif statuses == {"cancelled"}:
        order.status = "cancelled"
    elif statuses & {"shipped", "delivered"}:
        order.status = "shipped"
    elif "confirmed" in statuses:
        order.status = "confirmed"
    else:
        order.status = "placed"
