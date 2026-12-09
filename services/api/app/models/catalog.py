"""Catalog: categories, platforms, products, inventory, product_prices.

`products` is the single canonical catalog shared by the price-comparison
module and the marketplace (see docs/ARCHITECTURE.md). A product with
vendor_id = NULL is a comparison-only item; with a vendor it is also sold
in the marketplace.

`product_prices` holds ONE current row per (product, platform): price is a
fact about a product on a platform at a time, not a property of the
product. `fetched_at` is the "last updated" shown in the UI.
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
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base
from .common import TimestampMixin, new_uuid, utcnow

PRICE_SOURCES = ("seed", "scraper", "vendor", "live")


class Category(TimestampMixin, Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    # Storefront rail order (the public /categories listing sorts by this,
    # then name) — set from the seed list order; admin-created categories
    # default to 0 and tie-break alphabetically.
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"))

    parent: Mapped["Category | None"] = relationship(remote_side="Category.id")


class Platform(TimestampMixin, Base):
    __tablename__ = "platforms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(255))
    # External platforms (Blinkit, Zepto) feed the comparison; the own
    # marketplace (QuickKart) is a platform too, so its prices join the
    # same comparison table.
    is_external: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Product(TimestampMixin, Base):
    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    vendor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("vendors.id"))
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"))
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    # Structured pack size = the product-matching fingerprint
    # (500 ml must never match 1 L).
    quantity_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    quantity_unit: Mapped[str | None] = mapped_column(String(10))  # ml / g / kg / pc
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    vendor: Mapped["Vendor | None"] = relationship()
    category: Mapped["Category | None"] = relationship()
    inventory: Mapped["Inventory | None"] = relationship(
        back_populates="product", uselist=False, cascade="all, delete-orphan"
    )
    prices: Mapped[list["ProductPrice"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )

    @property
    def quantity_label(self) -> str:
        if self.quantity_value is None:
            return ""
        value = self.quantity_value
        text = f"{value:.0f}" if value == value.to_integral_value() else f"{value}"
        return f"{text} {self.quantity_unit or ''}".strip()


class Inventory(TimestampMixin, Base):
    __tablename__ = "inventory"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id"), unique=True, nullable=False
    )
    stock_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    low_stock_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    product: Mapped["Product"] = relationship(back_populates="inventory")


class ProductPrice(TimestampMixin, Base):
    __tablename__ = "product_prices"
    __table_args__ = (
        UniqueConstraint("product_id", "platform_id", name="uq_price_product_platform"),
        CheckConstraint(
            "source IN ('seed', 'scraper', 'vendor', 'live')",
            name="ck_prices_source",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    platform_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("platforms.id"), nullable=False
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    mrp: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # The brief's Task 1 context: "delivery times are a crucial part of
    # the 'price' in quick commerce" — so the platform's typical delivery
    # promise (minutes) is a per-row fact shown next to the price. NULL
    # when the source payload did not carry one.
    delivery_eta_minutes: Mapped[int | None] = mapped_column(Integer)
    # Per-listing facts from the source payload (a price is a fact about a
    # product *on a platform*, so the listing's image and its verifiable
    # source URL live on this row, not on the canonical product).
    image_url: Mapped[str | None] = mapped_column(String(1000))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    source: Mapped[str] = mapped_column(String(20), default="seed", nullable=False)
    # When this price was fetched/loaded — the UI's "last updated".
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    product: Mapped["Product"] = relationship(back_populates="prices")
    platform: Mapped["Platform"] = relationship()
    history: Mapped[list["ProductPriceHistory"]] = relationship(
        back_populates="price_row", cascade="all, delete-orphan"
    )

    @property
    def discount_pct(self) -> Decimal | None:
        """Computed in the app layer (not a DB generated column) so the
        same models run unchanged on Postgres and the SQLite fallback."""
        if self.mrp is None or self.mrp <= 0 or self.price is None:
            return None
        return ((self.mrp - self.price) / self.mrp * Decimal("100")).quantize(
            Decimal("0.01")
        )


class ProductPriceHistory(TimestampMixin, Base):
    """Append-only price history: every time a product_prices row is
    created or its price/mrp actually changes, the NEW values are
    snapshotted here (see services/pricing.record_price_history).
    `product_prices` stays the single current row the storefront
    reads; this table is the audit trail the old code threw away by
    overwriting in place."""

    __tablename__ = "product_price_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    platform_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("platforms.id"), nullable=False
    )
    price_row_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("product_prices.id")
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    mrp: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    # The vendor/admin user who made the change, when a user made it
    # (null for seed/scraper writes).
    changed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id")
    )

    price_row: Mapped["ProductPrice | None"] = relationship(back_populates="history")
    product: Mapped["Product"] = relationship()
    platform: Mapped["Platform"] = relationship()
