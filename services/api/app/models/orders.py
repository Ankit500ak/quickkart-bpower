"""Commerce: carts, orders, vendor sub-orders, order items, payments,
commissions.

Checkout model (Task 2 bonus): one parent `orders` row per checkout, split
into one `vendor_sub_orders` row per vendor. Commission is computed per
sub-order from the vendor's commission_rate, and a matching `commissions`
ledger row is written at the same time, so:

    order.total == sum(sub_order.subtotal) + order.delivery_fee
    sub_order.commission_amount + sub_order.vendor_payout == sub_order.subtotal

The delivery fee is the customer's charge for the last mile; it is part
of the amount paid (and of a COD rider's cash collection) but never of
commission math, which runs on item subtotals only. `refunded_amount`
tracks how much of the paid total has been returned through the refunds
ledger (see the Refund model below).

Cart prices are read live from product_prices at checkout; order_items
freeze unit_price at purchase time (correct accounting, and the difference
is deliberate).
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base
from .common import TimestampMixin, new_uuid

ORDER_STATUSES = ("placed", "confirmed", "shipped", "delivered", "cancelled")
PAYMENT_STATUSES = ("pending", "paid", "refunded")


class Cart(TimestampMixin, Base):
    __tablename__ = "carts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), unique=True, nullable=False
    )

    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(TimestampMixin, Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "product_id", name="uq_cart_item_product"),
        CheckConstraint("qty > 0", name="ck_cart_items_qty_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carts.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id"), nullable=False
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)

    cart: Mapped["Cart"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('placed', 'confirmed', 'shipped', 'delivered', 'cancelled')",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "payment_status IN ('pending', 'paid', 'refunded')",
            name="ck_orders_payment_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="placed", nullable=False)
    # Items total + delivery_fee. The fee is stored separately so the
    # split stays auditable (and refundable on a full cancellation).
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    # Cumulative amount returned to the customer through the refunds
    # ledger. payment_status flips to 'refunded' when this reaches the
    # successful payment's amount.
    refunded_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    payment_status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False
    )
    address_snapshot: Mapped[dict | None] = mapped_column(JSON)
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship()
    sub_orders: Mapped[list["VendorSubOrder"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="order")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="order")


class VendorSubOrder(TimestampMixin, Base):
    __tablename__ = "vendor_sub_orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('placed', 'confirmed', 'shipped', 'delivered', 'cancelled')",
            name="ck_sub_orders_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendors.id"), nullable=False
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    vendor_payout: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="placed", nullable=False)

    order: Mapped["Order"] = relationship(back_populates="sub_orders")
    vendor: Mapped["Vendor"] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(back_populates="sub_order")
    commission: Mapped["Commission | None"] = relationship(
        back_populates="sub_order", uselist=False
    )
    delivery: Mapped["Delivery | None"] = relationship(
        back_populates="sub_order", uselist=False
    )


class OrderItem(TimestampMixin, Base):
    __tablename__ = "order_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    sub_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendor_sub_orders.id"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id"), nullable=False
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    # Frozen at purchase time (unlike cart, which reads live prices).
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # Set by the checkout service (= qty * unit_price); kept as a stored
    # column so order history never depends on later price changes.
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    sub_order: Mapped["VendorSubOrder"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()


class Payment(TimestampMixin, Base):
    """One row per payment ATTEMPT. A failed card/UPI attempt is kept
    (status 'failed') and a retry creates a new row, mirroring how a
    real PSP integration records attempts.

    Card/UPI payments run through the payment-provider layer
    (app/payments/): Hyperswitch when an API key is configured, the
    built-in local test provider otherwise. The provider columns below
    are additive + nullable so pre-existing rows survive the upgrade
    (see app/db/init_db.py).
    """

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "method IN ('card', 'upi', 'cod', 'test')", name="ck_payments_method"
        ),
        CheckConstraint(
            "status IN ('initiated', 'processing', 'success', 'failed')",
            name="ck_payments_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    # card / upi → Hyperswitch layer; cod → cash at the door;
    # test → demo-accounts-only instant success (server-gated).
    method: Mapped[str] = mapped_column(String(20), default="card", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="initiated", nullable=False)
    provider_ref: Mapped[str | None] = mapped_column(String(120))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # --- Provider layer (additive, nullable) ---
    # 'hyperswitch' | 'hyperswitch_test' | 'cod' | 'test'
    provider: Mapped[str | None] = mapped_column(String(30))
    # The payment_id we generated and sent to the provider.
    provider_payment_id: Mapped[str | None] = mapped_column(String(120))
    # The provider's own status vocabulary, verbatim (e.g. Hyperswitch
    # 'succeeded' / 'requires_customer_action'); `status` above is our
    # normalised mapping of it.
    provider_status: Mapped[str | None] = mapped_column(String(40))
    # Append-only [{status, provider_status, at, source, event_id?}]
    status_history: Mapped[list | None] = mapped_column(JSON)
    # Display-safe instrument label ONLY — "Card •••• 4242", "UPI a@ok".
    # Full card numbers / VPAs are never persisted.
    instrument_label: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(String(255))

    order: Mapped["Order"] = relationship(back_populates="payments")


class Commission(TimestampMixin, Base):
    __tablename__ = "commissions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    sub_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendor_sub_orders.id"), unique=True, nullable=False
    )
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendors.id"), nullable=False
    )
    rate_applied: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payout_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    settled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the sub-order is cancelled: the ledger row is zeroed
    # (amounts kept reconcilable) and, if it had already been settled,
    # the reversal is a clawback the admin sees in the audit log.
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sub_order: Mapped["VendorSubOrder"] = relationship(back_populates="commission")
    vendor: Mapped["Vendor"] = relationship()


class Refund(TimestampMixin, Base):
    """One row per refund issued against an order (real-world gap #4).

    Refunds are created by the cancellation flow (or an admin action)
    and executed through the payment-provider layer against the
    order's successful payment. A partial cancellation of a
    multi-vendor order refunds only that sub-order's subtotal; the
    delivery fee is refunded only when the whole order cancels.

    Statuses: 'succeeded' (provider confirmed — counts toward
    orders.refunded_amount), 'processing' (provider accepted, not yet
    confirmed — does NOT count yet), 'failed' (provider refused),
    'pending_manual' (COD: no online payment exists, so the refund is
    a cash/UPI payout the business must make by hand — the row is the
    worklist entry).
    """

    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint(
            "status IN ('succeeded', 'processing', 'failed', 'pending_manual')",
            name="ck_refunds_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id"))
    # The sub-order whose cancellation caused this refund; null for an
    # order-level refund (e.g. the delivery-fee part of a full cancel
    # is recorded on the last sub-order's refund via `breakdown`).
    sub_order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vendor_sub_orders.id")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="processing", nullable=False)
    # 'hyperswitch' | 'hyperswitch_test' | 'test' | 'cod'
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    provider_refund_id: Mapped[str | None] = mapped_column(String(120))
    reason: Mapped[str | None] = mapped_column(String(255))
    # {"items": "33.00", "delivery_fee": "25.00"} — what the amount is
    # made of, so a full-order refund reconciles line by line.
    breakdown: Mapped[dict | None] = mapped_column(JSON)

    order: Mapped["Order"] = relationship(back_populates="refunds")
    payment: Mapped["Payment | None"] = relationship()
