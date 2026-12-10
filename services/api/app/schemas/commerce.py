"""Cart, checkout and order schemas (Task 2 customer flow).

Prices in cart responses are read live from `product_prices` (own
platform). Prices in order responses are the frozen `order_items`
unit_price — the two are deliberately different (see models/orders.py).
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

# DeliveryTrackingOut is embedded in the order serializers below.
from .delivery import DeliveryTrackingOut  # noqa: F401

# --- Cart -----------------------------------------------------------------


class CartItemAdd(BaseModel):
    product_id: uuid.UUID
    qty: int = Field(ge=1, le=999)


class CartItemUpdate(BaseModel):
    qty: int = Field(ge=1, le=999)


class CartItemOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    name: str
    brand: str | None
    image_url: str | None
    quantity_label: str
    vendor_id: uuid.UUID | None
    vendor_store: str | None
    unit_price: Decimal
    qty: int
    line_total: Decimal
    stock_available: int | None


class CartOut(BaseModel):
    items: list[CartItemOut]
    # Items total (live prices). The delivery fee is quoted alongside
    # so the cart page can show the full payable figure before
    # checkout: payable_total == total + delivery_fee.
    total: Decimal
    delivery_fee: Decimal = Decimal("0")
    payable_total: Decimal = Decimal("0")


# --- Checkout / orders -----------------------------------------------------


class AddressIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    # Digits with optional leading + and spaces/dashes — letters are
    # not a phone number (final deep-dive C-3).
    phone: str = Field(min_length=7, max_length=20, pattern=r"^[+\d][\d\s-]{6,19}$")
    line1: str = Field(min_length=1, max_length=255)
    city: str = Field(min_length=1, max_length=80)
    # Indian PIN code: exactly 6 digits — the same strictness the
    # vendor store pincode already had (final deep-dive C-2).
    pincode: str = Field(pattern=r"^[0-9]{6}$")


class CheckoutIn(BaseModel):
    # Either a one-off address, or `address_id` pointing at one of
    # the customer's saved addresses (address book). Exactly one is
    # used; address_id wins when both are sent.
    address: AddressIn | None = None
    address_id: uuid.UUID | None = None
    # card / upi → the Hyperswitch payment layer (real Hyperswitch when
    # a key is configured, the built-in test provider otherwise);
    # cod → cash at the door; test → instant success, DEMO ACCOUNTS
    # ONLY (server-side gate — see app/payments/service.py).
    payment_method: Literal["card", "upi", "cod", "test"] = "card"


class AddressBookIn(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=20, pattern=r"^[+\d][\d\s-]{6,19}$")
    line1: str = Field(min_length=1, max_length=255)
    city: str = Field(min_length=1, max_length=80)
    pincode: str = Field(pattern=r"^[0-9]{6}$")
    is_default: bool = False


class AddressBookUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=40)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(
        default=None, min_length=7, max_length=20, pattern=r"^[+\d][\d\s-]{6,19}$"
    )
    line1: str | None = Field(default=None, min_length=1, max_length=255)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    pincode: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    is_default: bool | None = None


class AddressBookOut(BaseModel):
    id: uuid.UUID
    label: str
    name: str
    phone: str
    line1: str
    city: str
    pincode: str
    is_default: bool


class PayIn(BaseModel):
    """The instrument for POST /orders/{id}/pay. Exactly one field is
    used, depending on the order's payment method. The full card number
    is forwarded to the provider and NEVER stored — only a last-4
    label is kept (see app/payments/service.py)."""

    card_number: str | None = Field(default=None, max_length=32)
    upi_id: str | None = Field(default=None, max_length=64)


class CancelIn(BaseModel):
    """Optional body for the cancel endpoints."""

    reason: str | None = Field(default=None, max_length=255)


class ReorderLineOut(BaseModel):
    product_id: uuid.UUID
    name: str
    qty: int


class ReorderSkippedOut(BaseModel):
    name: str
    reason: str


class ReorderOut(BaseModel):
    """POST /orders/{id}/reorder result: what landed in the cart and
    what could not be re-added (discontinued / out of stock), so the
    UI can say exactly what happened."""

    cart: CartOut
    added: list[ReorderLineOut]
    skipped: list[ReorderSkippedOut]


class OrderItemOut(BaseModel):
    product_id: uuid.UUID
    name: str
    quantity_label: str
    qty: int
    unit_price: Decimal  # frozen at purchase time
    line_total: Decimal


class SubOrderOut(BaseModel):
    id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_store: str
    subtotal: Decimal
    commission_rate: Decimal
    commission_amount: Decimal
    vendor_payout: Decimal
    status: str
    items: list[OrderItemOut]
    delivery: "DeliveryTrackingOut | None" = None


class PaymentOut(BaseModel):
    id: uuid.UUID
    method: str
    amount: Decimal
    status: str  # initiated / processing / success / failed
    provider_ref: str | None
    paid_at: datetime | None
    # Provider layer (Hyperswitch / local test provider / cod / test).
    provider: str | None = None
    provider_payment_id: str | None = None
    provider_status: str | None = None
    # True when no real money moved (local test provider, or the
    # demo-only 'test' method). The UI must label this honestly.
    test_mode: bool = False
    instrument_label: str | None = None
    error_message: str | None = None


class PaymentStatusOut(BaseModel):
    """GET /orders/{id}/payment — the order's latest payment attempt."""

    order_id: uuid.UUID
    order_payment_status: str
    payment: PaymentOut | None


class RefundOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    payment_id: uuid.UUID | None
    sub_order_id: uuid.UUID | None
    amount: Decimal
    status: str  # succeeded | processing | failed | pending_manual
    provider: str
    provider_refund_id: str | None
    reason: str | None
    breakdown: dict | None  # {"items": "…", "delivery_fee": "…"}
    created_at: datetime


class OrderOut(BaseModel):
    id: uuid.UUID
    status: str
    payment_status: str
    total_amount: Decimal
    # total_amount == sum(sub-order subtotals) + delivery_fee.
    delivery_fee: Decimal = Decimal("0")
    refunded_amount: Decimal = Decimal("0")
    address_snapshot: dict | None
    placed_at: datetime
    # The order-level delivery promise: the latest sub-order ETA.
    estimated_delivery_at: datetime | None = None
    sub_orders: list[SubOrderOut]
    payments: list[PaymentOut]
    refunds: list[RefundOut] = []


# --- Customer-facing order view --------------------------------------------
# Same order, WITHOUT the platform economics: commission rate/amount and
# vendor payout are business-confidential (red-team finding F-02) and are
# only exposed on the vendor/admin serializers, never to the customer who
# placed the order.


class CustomerSubOrderOut(BaseModel):
    id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_store: str
    subtotal: Decimal
    status: str
    items: list[OrderItemOut]
    delivery: "DeliveryTrackingOut | None" = None


class CustomerOrderOut(BaseModel):
    id: uuid.UUID
    status: str
    payment_status: str
    total_amount: Decimal
    delivery_fee: Decimal = Decimal("0")
    refunded_amount: Decimal = Decimal("0")
    address_snapshot: dict | None
    placed_at: datetime
    estimated_delivery_at: datetime | None = None
    sub_orders: list[CustomerSubOrderOut]
    payments: list[PaymentOut]
    refunds: list[RefundOut] = []
