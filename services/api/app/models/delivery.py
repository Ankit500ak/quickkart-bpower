"""Delivery partners and the last mile (real-world gap #1).

One `deliveries` row per vendor sub-order, created at checkout. A
delivery starts `awaiting_assignment`; an admin assigns a partner
(or a partner self-assigns from the unassigned pool), then the
partner drives it through picked_up → out_for_delivery → delivered.
Those transitions also move the sub-order (picked_up ⇒ shipped,
delivered ⇒ delivered) so the vendor panel, the customer tracking
view and the admin views all read one consistent state.

The per-order ETA (gap #10) is computed at placement from the
vendor's store address vs the delivery address (see
app/services/delivery.py) and stored here — the customer promise is
`estimated_delivery_at`, not the static per-price-row minutes the
comparison table shows.

COD: for a cash-on-delivery order the FULL order amount is attached
to the first delivery (`cod_amount`); that partner collects it and
marks `cod_collected` at the door. The admin COD summary lists what
each partner has collected but not yet remitted
(`cod_remitted_at IS NULL`).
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
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base
from .common import TimestampMixin, new_uuid

DELIVERY_STATUSES = (
    "awaiting_assignment",
    "assigned",
    "picked_up",
    "out_for_delivery",
    "delivered",
    "cancelled",
)


class Delivery(TimestampMixin, Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('awaiting_assignment', 'assigned', 'picked_up', "
            "'out_for_delivery', 'delivered', 'cancelled')",
            name="ck_deliveries_status",
        ),
        UniqueConstraint("sub_order_id", name="uq_deliveries_sub_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    sub_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendor_sub_orders.id"), nullable=False
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id"), nullable=False, index=True
    )
    # The assigned delivery partner (a users row with role='delivery');
    # null while the delivery waits in the unassigned pool.
    partner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default="awaiting_assignment", nullable=False
    )
    # Per-order ETA (gap #10), computed at placement.
    eta_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_delivery_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    out_for_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # COD cash handling (see module docstring).
    cod_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    cod_collected: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    cod_remitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sub_order: Mapped["VendorSubOrder"] = relationship(back_populates="delivery")
    order: Mapped["Order"] = relationship()
    partner: Mapped["User | None"] = relationship()
