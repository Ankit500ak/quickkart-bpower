"""Users and vendor profiles.

One `users` table with a `role` column is the whole RBAC model:
customer / vendor / admin / delivery. A vendor is a user with
role='vendor' plus one row in `vendors` carrying store details and
approval status. A delivery partner is a user with role='delivery'
(no extra profile row — their state lives on the deliveries they
run, see app/models/delivery.py).
"""

import uuid
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base
from .common import TimestampMixin, new_uuid

ROLES = ("customer", "vendor", "admin", "delivery")
VENDOR_STATUSES = ("pending", "approved", "rejected")


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('customer', 'vendor', 'admin', 'delivery')",
            name="ck_users_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="customer")
    phone: Mapped[str | None] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    vendor: Mapped["Vendor | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    checkout_details: Mapped["UserCheckoutDetails | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class UserCheckoutDetails(TimestampMixin, Base):
    """The delivery details from the user's most recent checkout,
    saved so the checkout form can be prefilled next time instead of
    filled from scratch. One row per user, upserted at every order
    placement. A separate table (not columns on `users`) so the
    create-all bootstrap adds it cleanly to databases that already
    exist — no migration needed on SQLite or Postgres."""

    __tablename__ = "user_checkout_details"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    line1: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    pincode: Mapped[str] = mapped_column(String(10), nullable=False)

    user: Mapped["User"] = relationship(back_populates="checkout_details")


class Vendor(TimestampMixin, Base):
    __tablename__ = "vendors"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="ck_vendors_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), unique=True, nullable=False
    )
    store_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    # Per-vendor commission percentage; drives order-split settlement math.
    commission_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10.00"), nullable=False
    )
    # Label for settlement reference only — no real bank data is stored.
    bank_ref: Mapped[str | None] = mapped_column(String(120))
    # Store / pickup address (real-world gap #7): where the delivery
    # partner collects orders. Also the origin for the per-order ETA
    # estimate. All nullable — pre-existing vendors have none until
    # they fill in their profile.
    address_line: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(80))
    pincode: Mapped[str | None] = mapped_column(String(10))
    # Statutory identifiers (gap #8): optional, format-validated at
    # the API boundary. GSTIN is the 15-char Indian tax id; FSSAI is
    # the 14-digit food-safety licence every food seller must display.
    gstin: Mapped[str | None] = mapped_column(String(15))
    fssai_licence: Mapped[str | None] = mapped_column(String(14))

    user: Mapped["User"] = relationship(back_populates="vendor")
