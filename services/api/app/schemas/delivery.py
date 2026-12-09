"""Delivery partner schemas (real-world gap #1) + the tracking view
embedded in the order serializers (gap #10's stored ETA)."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class DeliveryTrackingOut(BaseModel):
    """The customer's per-sub-order tracking summary: where the
    parcel is, who is bringing it, and the placement-time promise."""

    status: str  # awaiting_assignment / assigned / picked_up /
    # out_for_delivery / delivered / cancelled
    partner_name: str | None
    eta_minutes: int
    estimated_delivery_at: datetime


class DeliveryItemOut(BaseModel):
    name: str
    quantity_label: str
    qty: int


class DeliveryOut(BaseModel):
    """The full delivery record — partner and admin views."""

    id: uuid.UUID
    sub_order_id: uuid.UUID
    order_id: uuid.UUID
    vendor_store: str
    partner_id: uuid.UUID | None
    partner_name: str | None
    status: str
    eta_minutes: int
    estimated_delivery_at: datetime
    assigned_at: datetime | None
    picked_up_at: datetime | None
    out_for_delivery_at: datetime | None
    delivered_at: datetime | None
    cod_amount: Decimal
    cod_collected: bool
    cod_remitted_at: datetime | None
    customer_name: str
    customer_city: str | None
    address_snapshot: dict | None
    items: list[DeliveryItemOut]


class AssignDeliveryIn(BaseModel):
    partner_user_id: uuid.UUID


class DeliverIn(BaseModel):
    # For COD deliveries the partner confirms the cash was collected;
    # the API refuses to complete a COD delivery without it.
    cod_collected: bool = False


class DeliveryPartnerOut(BaseModel):
    id: uuid.UUID  # the partner's user id
    name: str
    email: str
    phone: str | None
    active_deliveries: int
    cod_pending: Decimal  # collected, not yet remitted


class CodSummaryRow(BaseModel):
    partner_id: uuid.UUID
    partner_name: str
    deliveries: int  # delivered COD deliveries awaiting remittance
    cod_pending: Decimal
